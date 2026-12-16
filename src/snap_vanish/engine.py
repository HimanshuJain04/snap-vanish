import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Protocol

import numpy as np

from snap_vanish.app import (
    HandSource,
    LiveState,
    MaskSource,
    Pipeline,
    close_virtual_camera,
    load_profile_background,
    render_frames,
    switch_profile,
)
from snap_vanish.camera import FULL_HD_HEIGHT, FULL_HD_WIDTH, Image, open_camera, read_frame
from snap_vanish.compositing import cover_resize
from snap_vanish.errors import SetupError
from snap_vanish.link_state import LinkState
from snap_vanish.settings import PROFILE_NAMES, Settings
from snap_vanish.timeline import EffectState, EffectTimeline
from snap_vanish.virtual_camera import VirtualCamera, open_virtual_camera

logger = logging.getLogger(__name__)

CAMERA_RETRY_SECONDS = 2.0
IDLE_WAIT_SECONDS = 0.1
LOST_CAMERA_BRIGHTNESS = 0.4
CAMERA_OK_DETAIL = "Camera is working"
CAMERA_LOST_DETAIL = "The camera stopped sending pictures. Check the cable or quit apps using it"
SENDING_OFF_DETAIL = "Turn on to appear in meetings"
SENDING_ON_DETAIL = "Sending to OBS Virtual Camera"
VIRTUAL_CAMERA_LOST_DETAIL = (
    "The virtual camera stopped taking frames ({reason}). Quit OBS if it is open, then turn "
    "Send to meetings on again"
)
ENGINE_STOPPED_DETAIL = "Something went wrong in the video engine. Quit and reopen snap-vanish"
UNKNOWN_REASON = "no reason given"


class Capture(Protocol):
    def read(self) -> tuple[bool, object]: ...

    def release(self) -> None: ...


@dataclass(frozen=True)
class EngineStatus:
    """`error` is empty while the engine runs and non-empty once an error has stopped it."""

    camera: LinkState
    camera_detail: str
    camera_fps: float
    sending: LinkState
    sending_detail: str
    effect_state: EffectState
    profile: str
    is_hand_visible: bool
    snap_count: int
    error: str = ""


@dataclass(frozen=True)
class EngineFrame:
    """`preview` is mirrored like a selfie view and carries no overlay."""

    preview: Image
    status: EngineStatus


def first_line(error: Exception) -> str:
    lines = str(error).splitlines()
    return lines[0] if lines and lines[0] else UNKNOWN_REASON


class Engine:
    """The vanish effect, one frame per step; commands are thread-safe, step/run/close are not."""

    def __init__(
        self,
        settings: Settings,
        profile: str,
        tracker: HandSource,
        segmenter: MaskSource,
        open_capture: Callable[[int, int, int], Capture] = open_camera,
        open_output: Callable[[int, int], VirtualCamera] = open_virtual_camera,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._settings = settings
        self._open_capture = open_capture
        self._open_output = open_output
        self._now = now
        self._commands: queue.SimpleQueue[Callable[[], None]] = queue.SimpleQueue()
        self._pipeline = Pipeline(
            tracker=tracker,
            segmenter=segmenter,
            background=load_profile_background(profile, settings),
            virtual_camera=None,
        )
        self._state = LiveState(
            timeline=EffectTimeline(settings.timings), is_overlay_visible=False, profile=profile
        )
        self._capture: Capture | None = None
        self._next_camera_attempt = float("-inf")
        self._camera_detail = CAMERA_OK_DETAIL
        self._sending = LinkState.OFF
        self._sending_detail = SENDING_OFF_DETAIL
        self._preview = self._blank_preview()

    def vanish(self) -> None:
        self._commands.put(self._request_vanish)

    def switch_profile(self, name: str) -> None:
        """ValueError on the calling thread when `name` is not one of PROFILE_NAMES."""
        if name not in PROFILE_NAMES:
            raise ValueError(
                f"unknown profile {name!r}; expected one of {', '.join(PROFILE_NAMES)}"
            )
        self._commands.put(
            lambda: switch_profile(name, self._pipeline, self._state, self._settings)
        )

    def apply_settings(self, settings: Settings) -> None:
        self._commands.put(lambda: self._apply_settings(settings))

    def set_sending(self, is_sending: bool) -> None:
        self._commands.put(self._start_sending if is_sending else self._stop_sending)

    def step(self) -> EngineFrame:
        """One frame; camera and OBS faults show in status, model errors raise and stop `run`."""
        self._run_commands()
        image = self._read_image()
        if image is None:
            self._send(self._pipeline.background)
            dimmed = np.asarray(self._preview * LOST_CAMERA_BRIGHTNESS, dtype=np.uint8)
            return EngineFrame(dimmed, self._status(LinkState.MISSING))
        output, self._preview = render_frames(
            image, self._state.clock.tick(), self._pipeline, self._state
        )
        self._send(output)
        return EngineFrame(self._preview, self._status(LinkState.OK))

    def run(self, stop: threading.Event, on_frame: Callable[[EngineFrame], None]) -> None:
        """Step until `stop` is set; an unexpected error ends with one frame carrying `error`."""
        try:
            self._loop(stop, on_frame)
        except Exception:
            logger.exception("the engine stopped after an unexpected error")
            on_frame(self._stopped_frame())
        finally:
            self.close()

    def close(self) -> None:
        capture, self._capture = self._capture, None
        try:
            if capture is not None:
                capture.release()
        finally:
            self._close_output()

    def _loop(self, stop: threading.Event, on_frame: Callable[[EngineFrame], None]) -> None:
        while not stop.is_set():
            frame = self.step()
            on_frame(frame)
            if frame.status.camera is not LinkState.OK:
                stop.wait(IDLE_WAIT_SECONDS)

    def _run_commands(self) -> None:
        while True:
            try:
                command = self._commands.get_nowait()
            except queue.Empty:
                return
            command()

    def _request_vanish(self) -> None:
        self._state.is_vanish_requested = True

    def _apply_settings(self, settings: Settings) -> None:
        previous = self._settings
        profile = self._state.profile
        is_new_size = (settings.width, settings.height) != (previous.width, previous.height)
        is_new_background = settings.backgrounds.get(profile) != previous.backgrounds.get(profile)
        if is_new_size or is_new_background:
            self._pipeline.background = load_profile_background(profile, settings)
        self._settings = settings
        self._state.timeline.timings = settings.timings
        if is_new_size:
            self._restart_at_new_size()
        if settings.camera_index != previous.camera_index:
            self._release_capture()
            self._next_camera_attempt = float("-inf")

    def _restart_at_new_size(self) -> None:
        self._state.dust = None
        self._state.timeline = EffectTimeline(self._settings.timings)
        self._preview = self._blank_preview()
        if self._pipeline.virtual_camera is not None:
            self._close_output()
            self._start_sending()

    def _blank_preview(self) -> Image:
        return np.zeros((self._settings.height, self._settings.width, 3), dtype=np.uint8)

    def _read_image(self) -> Image | None:
        capture = self._capture or self._try_open_capture()
        if capture is None:
            return None
        captured = read_frame(capture)
        if captured is None:
            self._report_camera_problem(CAMERA_LOST_DETAIL)
            self._release_capture()
            self._next_camera_attempt = self._now() + CAMERA_RETRY_SECONDS
            return None
        self._camera_detail = CAMERA_OK_DETAIL
        return cover_resize(captured, self._settings.width, self._settings.height)

    def _try_open_capture(self) -> Capture | None:
        if self._now() < self._next_camera_attempt:
            return None
        self._next_camera_attempt = self._now() + CAMERA_RETRY_SECONDS
        settings = self._settings
        width = max(settings.width, FULL_HD_WIDTH)
        height = max(settings.height, FULL_HD_HEIGHT)
        try:
            self._capture = self._open_capture(settings.camera_index, width, height)
        except SetupError as error:
            self._report_camera_problem(first_line(error))
        return self._capture

    def _report_camera_problem(self, detail: str) -> None:
        if detail != self._camera_detail:
            logger.warning("camera: %s; retrying every %.0f s", detail, CAMERA_RETRY_SECONDS)
        self._camera_detail = detail

    def _release_capture(self) -> None:
        capture, self._capture = self._capture, None
        if capture is not None:
            capture.release()

    def _start_sending(self) -> None:
        if self._pipeline.virtual_camera is not None:
            return
        try:
            self._pipeline.virtual_camera = self._open_output(
                self._settings.width, self._settings.height
            )
        except SetupError as error:
            self._sending = LinkState.MISSING
            self._sending_detail = first_line(error)
            logger.warning("%s", error)
            return
        self._sending = LinkState.OK
        self._sending_detail = SENDING_ON_DETAIL

    def _stop_sending(self) -> None:
        self._close_output()
        self._sending = LinkState.OFF
        self._sending_detail = SENDING_OFF_DETAIL

    def _close_output(self) -> None:
        virtual_camera, self._pipeline.virtual_camera = self._pipeline.virtual_camera, None
        if virtual_camera is not None:
            close_virtual_camera(virtual_camera)

    def _send(self, output: Image) -> None:
        virtual_camera = self._pipeline.virtual_camera
        if virtual_camera is None:
            return
        try:
            virtual_camera.send(output)
        except RuntimeError as error:
            logger.error("OBS Virtual Camera stopped taking frames: %s", error)
            self._close_output()
            self._sending = LinkState.MISSING
            self._sending_detail = VIRTUAL_CAMERA_LOST_DETAIL.format(reason=first_line(error))

    def _status(self, camera: LinkState) -> EngineStatus:
        state = self._state
        is_camera_ok = camera is LinkState.OK
        return EngineStatus(
            camera=camera,
            camera_detail=self._camera_detail,
            camera_fps=state.clock.fps if is_camera_ok else 0.0,
            sending=self._sending,
            sending_detail=self._sending_detail,
            effect_state=state.timeline.at(state.clock.previous_ms).state,
            profile=state.profile,
            is_hand_visible=is_camera_ok and state.hand_count > 0,
            snap_count=state.snaps.count,
        )

    def _stopped_frame(self) -> EngineFrame:
        stopped = replace(
            self._status(LinkState.MISSING),
            camera_detail=ENGINE_STOPPED_DETAIL,
            sending=LinkState.MISSING,
            sending_detail=ENGINE_STOPPED_DETAIL,
            error=ENGINE_STOPPED_DETAIL,
        )
        dimmed = np.asarray(self._preview * LOST_CAMERA_BRIGHTNESS, dtype=np.uint8)
        return EngineFrame(dimmed, stopped)
