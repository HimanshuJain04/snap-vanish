import argparse
import contextlib
import logging
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import cv2

from snap_vanish.camera import Image, open_camera, read_frame
from snap_vanish.compositing import composite, cover_resize, load_background, refine_mask
from snap_vanish.dust import Dust
from snap_vanish.errors import SetupError
from snap_vanish.hands import Frame, Hand, HandTracker
from snap_vanish.segment import Mask, PersonSegmenter
from snap_vanish.session import (
    EXIT_CAMERA_LOST,
    EXIT_OK,
    EXIT_SETUP_FAILED,
    EXIT_VIRTUAL_CAMERA_LOST,
    KEY_MASK,
    QUIT_KEYS,
    SessionClock,
    SnapCounter,
    mirror,
    render_preview,
)
from snap_vanish.settings import (
    LAST_PROFILE_PATH,
    PROFILE_NAMES,
    Settings,
    choose_profile,
    load_settings,
    save_last_profile,
)
from snap_vanish.snap import SnapDetector
from snap_vanish.timeline import EffectState, EffectTimeline, EffectTimings
from snap_vanish.virtual_camera import VirtualCamera, open_virtual_camera

logger = logging.getLogger(__name__)

WINDOW_TITLE = "snap-vanish"
HELP_TEXT = "1-4 profile, space vanishes, d hides this, q quits"
OVERLAY_KEY = ord("d")
VANISH_KEY = ord(" ")
PROFILE_KEYS = {ord(str(number)): name for number, name in enumerate(PROFILE_NAMES, start=1)}


class HandSource(Protocol):
    def track(self, frame_bgr: Image, timestamp_ms: int) -> list[Hand]: ...


class MaskSource(Protocol):
    def mask(self, frame_bgr: Image, timestamp_ms: int) -> Mask: ...


@dataclass
class Pipeline:
    tracker: HandSource
    segmenter: MaskSource
    background: Image
    virtual_camera: VirtualCamera | None


@dataclass
class LiveState:
    detector: SnapDetector = field(default_factory=SnapDetector)
    clock: SessionClock = field(default_factory=SessionClock)
    snaps: SnapCounter = field(default_factory=SnapCounter)
    timeline: EffectTimeline = field(default_factory=lambda: EffectTimeline(EffectTimings()))
    dust: Dust | None = None
    is_overlay_visible: bool = True
    is_vanish_requested: bool = False
    profile: str = PROFILE_NAMES[0]
    hand_count: int = 0


def parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="snap-vanish",
        description="Cut yourself out over a background picture and send it to OBS Virtual Camera.",
    )
    parser.add_argument("--camera", type=int, help="camera index (default: config.toml, else 0)")
    parser.add_argument(
        "--profile",
        choices=PROFILE_NAMES,
        help="meeting app profile (default: the last one used, else config.toml)",
    )
    parser.add_argument(
        "--background",
        type=Path,
        help="background picture for this run (default: the profile's picture)",
    )
    parser.add_argument(
        "--no-virtual-camera",
        dest="is_virtual_camera_enabled",
        action="store_false",
        help="show the preview window only, without OBS",
    )
    return parser.parse_args(argv)


def render_frames(
    image: Image, timestamp_ms: int, pipeline: Pipeline, state: LiveState
) -> tuple[Image, Image]:
    """(virtual camera frame: unmirrored, no overlay; preview frame: mirrored, overlay if on)."""
    frame = Frame(timestamp_ms=timestamp_ms, hands=pipeline.tracker.track(image, timestamp_ms))
    state.hand_count = len(frame.hands)
    is_snap = state.detector.update(frame)
    if is_snap:
        state.snaps.record(timestamp_ms)
    is_triggered = is_snap or state.is_vanish_requested
    state.is_vanish_requested = False
    output = render_effect(image, timestamp_ms, is_triggered, pipeline, state)
    if not state.is_overlay_visible:
        return output, mirror(output)
    effect_state = state.timeline.at(timestamp_ms).state
    preview = render_preview(
        output.copy(),
        frame,
        state.detector,
        state.clock,
        state.snaps,
        f"{effect_state.value}  {state.profile}  {HELP_TEXT}",
        are_hands_visible=effect_state is EffectState.LIVE,
    )
    return output, preview


def render_effect(
    image: Image, timestamp_ms: int, is_triggered: bool, pipeline: Pipeline, state: LiveState
) -> Image:
    """The virtual camera frame for the effect state at `timestamp_ms`."""
    moment = state.timeline.at(timestamp_ms)
    background = pipeline.background
    if moment.state is EffectState.LIVE:
        mask = refine_mask(pipeline.segmenter.mask(image, timestamp_ms), image)
        if is_triggered and state.timeline.on_snap(timestamp_ms):
            state.dust = Dust.from_cutout(image, mask, state.timeline.timings.dissolve_ms)
            return state.dust.render(background, 0)
        return composite(image, mask, background)
    if moment.state is EffectState.DISSOLVING and state.dust is not None:
        return state.dust.render(background, moment.elapsed_ms)
    if moment.state is EffectState.RETURNING:
        mask = refine_mask(pipeline.segmenter.mask(image, timestamp_ms), image)
        return composite(image, mask * moment.progress, background)
    return background.copy()


def send_to_virtual_camera(pipeline: Pipeline, output: Image) -> int | None:
    """None when sent (or no virtual camera); EXIT_VIRTUAL_CAMERA_LOST when OBS refuses it."""
    if pipeline.virtual_camera is None:
        return None
    try:
        pipeline.virtual_camera.send(output)
    except RuntimeError as error:
        logger.error(
            "OBS Virtual Camera stopped taking frames: %s. Quit OBS if it is running and start "
            "snap-vanish again.",
            error,
        )
        return EXIT_VIRTUAL_CAMERA_LOST
    return None


def load_profile_background(name: str, settings: Settings) -> Image:
    """`name`'s picture, or the default background with a warning if that picture is unusable."""
    try:
        return load_background(settings.backgrounds.get(name), settings.width, settings.height)
    except SetupError as error:
        logger.warning(
            "profile %s: %s. Fix profiles.%s in config.toml; using the default background.",
            name,
            error,
            name,
        )
        return load_background(None, settings.width, settings.height)


def switch_profile(name: str, pipeline: Pipeline, state: LiveState, settings: Settings) -> None:
    pipeline.background = load_profile_background(name, settings)
    state.profile = name
    save_last_profile(LAST_PROFILE_PATH, name)
    logger.info("profile %s", name)


def run_loop(
    capture: cv2.VideoCapture, pipeline: Pipeline, settings: Settings, profile: str
) -> int:
    state = LiveState(timeline=EffectTimeline(settings.timings), profile=profile)
    while True:
        captured = read_frame(capture)
        if captured is None:
            logger.error(
                "camera stopped returning frames, so the virtual camera feed stopped too. "
                "Check the cable and whether another app took the camera."
            )
            return EXIT_CAMERA_LOST
        image = cover_resize(captured, settings.width, settings.height)
        output, preview = render_frames(image, state.clock.tick(), pipeline, state)
        exit_code = send_to_virtual_camera(pipeline, output)
        if exit_code is not None:
            return exit_code
        cv2.imshow(WINDOW_TITLE, preview)

        key = cv2.waitKey(1) & KEY_MASK
        if key in QUIT_KEYS:
            return EXIT_OK
        if key == OVERLAY_KEY:
            state.is_overlay_visible = not state.is_overlay_visible
        if key == VANISH_KEY:
            state.is_vanish_requested = True
        if key in PROFILE_KEYS:
            switch_profile(PROFILE_KEYS[key], pipeline, state, settings)


def close_virtual_camera(virtual_camera: VirtualCamera) -> None:
    try:
        virtual_camera.close()
    except RuntimeError as error:
        logger.warning("could not close OBS Virtual Camera cleanly: %s", error)


def open_output(
    stack: contextlib.ExitStack[bool | None], arguments: argparse.Namespace, settings: Settings
) -> VirtualCamera | None:
    if not arguments.is_virtual_camera_enabled:
        return None
    virtual_camera = open_virtual_camera(settings.width, settings.height)
    stack.callback(close_virtual_camera, virtual_camera)
    return virtual_camera


def run(arguments: argparse.Namespace) -> int:
    settings = load_settings()
    profile = choose_profile(arguments.profile, settings, LAST_PROFILE_PATH)
    background = (
        load_background(arguments.background, settings.width, settings.height)
        if arguments.background
        else load_profile_background(profile, settings)
    )
    save_last_profile(LAST_PROFILE_PATH, profile)
    logger.info("profile %s", profile)
    camera_index = settings.camera_index if arguments.camera is None else arguments.camera
    with contextlib.ExitStack() as stack:
        tracker = stack.enter_context(HandTracker())
        segmenter = stack.enter_context(PersonSegmenter())
        capture = open_camera(camera_index, settings.width, settings.height)
        stack.callback(capture.release)
        stack.callback(cv2.destroyAllWindows)
        pipeline = Pipeline(
            tracker=tracker,
            segmenter=segmenter,
            background=background,
            virtual_camera=open_output(stack, arguments, settings),
        )
        return run_loop(capture, pipeline, settings, profile)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    arguments = parse_arguments(argv)
    try:
        return run(arguments)
    except SetupError as error:
        logger.error("%s", error)
        return EXIT_SETUP_FAILED
    except KeyboardInterrupt:
        logger.info("stopped")
        return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
