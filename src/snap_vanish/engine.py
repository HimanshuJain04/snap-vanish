import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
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
from snap_vanish.camera import Image, open_camera, read_frame
from snap_vanish.compositing import cover_resize
from snap_vanish.errors import SetupError
from snap_vanish.link_state import LinkState
from snap_vanish.settings import Settings
from snap_vanish.timeline import EffectState, EffectTimeline, EffectTimings
from snap_vanish.virtual_camera import VirtualCamera, open_virtual_camera

logger = logging.getLogger(__name__)

CAMERA_RETRY_SECONDS = 2.0
IDLE_WAIT_SECONDS = 0.1
LOST_CAMERA_BRIGHTNESS = 0.4
SENDING_OFF_DETAIL = "Sending to meetings is off"
SENDING_ON_DETAIL = "Sending to OBS Virtual Camera"
VIRTUAL_CAMERA_LOST_DETAIL = "OBS took the virtual camera. Quit OBS and switch Send on again"


class Capture(Protocol):
    def read(self) -> tuple[bool, object]: ...

    def release(self) -> None: ...


@dataclass(frozen=True)
class EngineStatus:
    camera: LinkState
    camera_fps: float
    sending: LinkState
    sending_detail: str
    effect_state: EffectState
    profile: str
    is_hand_visible: bool
    snap_count: int


@dataclass(frozen=True)
class EngineFrame:
    """`preview` is mirrored like a selfie view and carries no overlay."""

    preview: Image
    status: EngineStatus


class Engine:
    """The vanish effect, one frame per `step`. Command methods are safe from any thread."""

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
        self._sending = LinkState.WARNING
        self._sending_detail = SENDING_OFF_DETAIL
        self._preview = np.zeros((settings.height, settings.width, 3), dtype=np.uint8)

    @property
    def timings(self) -> EffectTimings:
        return self._state.timeline.timings

    def vanish(self) -> None:
        self._commands.put(self._request_vanish)

    def switch_profile(self, name: str) -> None:
        self._commands.put(
            lambda: switch_profile(name, self._pipeline, self._state, self._settings)
        )

    def apply_settings(self, settings: Settings) -> None:
        self._commands.put(lambda: self._apply_settings(settings))

    def set_sending(self, is_sending: bool) -> None:
        self._commands.put(self._start_sending if is_sending else self._stop_sending)

    def step(self) -> EngineFrame:
        """Apply queued commands, then read, render and send one frame."""
        self._run_commands()
        image = self._read_image()
        if image is None:
            dimmed = np.asarray(self._preview * LOST_CAMERA_BRIGHTNESS, dtype=np.uint8)
            return EngineFrame(dimmed, self._status(LinkState.MISSING))
        output, self._preview = render_frames(
            image, self._state.clock.tick(), self._pipeline, self._state
        )
        self._send(output)
        return EngineFrame(self._preview, self._status(LinkState.OK))

    def run(self, stop: threading.Event, on_frame: Callable[[EngineFrame], None]) -> None:
        """Step until `stop` is set, handing each frame to `on_frame`; always closes at the end."""
        try:
            while not stop.is_set():
                frame = self.step()
                on_frame(frame)
                if frame.status.camera is not LinkState.OK:
                    stop.wait(IDLE_WAIT_SECONDS)
        finally:
            self.close()

    def close(self) -> None:
        self._release_capture()
        self._close_output()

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
        self._settings = settings
        self._pipeline.background = load_profile_background(self._state.profile, settings)
        if settings.timings != previous.timings:
            self._state.timeline = EffectTimeline(settings.timings)
        is_new_size = (settings.width, settings.height) != (previous.width, previous.height)
        if is_new_size or settings.camera_index != previous.camera_index:
            self._release_capture()
            self._next_camera_attempt = float("-inf")
        if is_new_size and self._pipeline.virtual_camera is not None:
            self._close_output()
            self._start_sending()

    def _read_image(self) -> Image | None:
        capture = self._capture or self._try_open_capture()
        if capture is None:
            return None
        captured = read_frame(capture)
        if captured is None:
            logger.error(
                "camera stopped returning frames; retrying every %.0f s", CAMERA_RETRY_SECONDS
            )
            self._release_capture()
            self._next_camera_attempt = self._now() + CAMERA_RETRY_SECONDS
            return None
        return cover_resize(captured, self._settings.width, self._settings.height)

    def _try_open_capture(self) -> Capture | None:
        if self._now() < self._next_camera_attempt:
            return None
        self._next_camera_attempt = self._now() + CAMERA_RETRY_SECONDS
        settings = self._settings
        try:
            self._capture = self._open_capture(
                settings.camera_index, settings.width, settings.height
            )
        except SetupError as error:
            logger.warning("%s", error)
        return self._capture

    def _release_capture(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None

    def _start_sending(self) -> None:
        if self._pipeline.virtual_camera is not None:
            return
        try:
            self._pipeline.virtual_camera = self._open_output(
                self._settings.width, self._settings.height
            )
        except SetupError as error:
            self._sending = LinkState.MISSING
            self._sending_detail = str(error).splitlines()[0]
            logger.warning("%s", error)
            return
        self._sending = LinkState.OK
        self._sending_detail = SENDING_ON_DETAIL

    def _stop_sending(self) -> None:
        self._close_output()
        self._sending = LinkState.WARNING
        self._sending_detail = SENDING_OFF_DETAIL

    def _close_output(self) -> None:
        if self._pipeline.virtual_camera is not None:
            close_virtual_camera(self._pipeline.virtual_camera)
            self._pipeline.virtual_camera = None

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
            self._sending_detail = VIRTUAL_CAMERA_LOST_DETAIL

    def _status(self, camera: LinkState) -> EngineStatus:
        state = self._state
        return EngineStatus(
            camera=camera,
            camera_fps=state.clock.fps if camera is LinkState.OK else 0.0,
            sending=self._sending,
            sending_detail=self._sending_detail,
            effect_state=state.timeline.at(state.clock.previous_ms).state,
            profile=state.profile,
            is_hand_visible=camera is LinkState.OK and state.hand_count > 0,
            snap_count=state.snaps.count,
        )
