import argparse
import contextlib
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from snap_vanish.camera import (
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    REQUESTED_FPS,
    Image,
    open_camera,
    read_frame,
)
from snap_vanish.compositing import composite, cover_resize, load_background, refine_mask
from snap_vanish.errors import SetupError
from snap_vanish.hands import Frame, HandTracker
from snap_vanish.segment import PersonSegmenter
from snap_vanish.session import (
    DEFAULT_CAMERA_INDEX,
    EXIT_CAMERA_LOST,
    EXIT_OK,
    EXIT_SETUP_FAILED,
    KEY_MASK,
    QUIT_KEYS,
    SessionClock,
    SnapCounter,
    render_preview,
)
from snap_vanish.snap import SnapDetector
from snap_vanish.virtual_camera import VirtualCamera, open_virtual_camera

logger = logging.getLogger(__name__)

WINDOW_TITLE = "snap-vanish"
HELP_TEXT = "d hides this, q quits"
OVERLAY_KEY = ord("d")


@dataclass
class Pipeline:
    tracker: HandTracker
    segmenter: PersonSegmenter
    background: Image
    virtual_camera: VirtualCamera | None


def parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="snap-vanish",
        description="Cut yourself out over a background picture and send it to OBS Virtual Camera.",
    )
    parser.add_argument(
        "--camera", type=int, default=DEFAULT_CAMERA_INDEX, help="camera index (default 0)"
    )
    parser.add_argument("--background", type=Path, help="background picture (default: plain gray)")
    parser.add_argument(
        "--no-virtual-camera",
        dest="is_virtual_camera_enabled",
        action="store_false",
        help="show the preview window only, without OBS",
    )
    return parser.parse_args(argv)


def render_output(image: Image, timestamp_ms: int, pipeline: Pipeline) -> Image:
    mask = refine_mask(pipeline.segmenter.mask(image, timestamp_ms))
    return composite(image, mask, pipeline.background)


def run_loop(capture: cv2.VideoCapture, pipeline: Pipeline) -> int:
    detector = SnapDetector()
    clock = SessionClock()
    snaps = SnapCounter()
    is_overlay_visible = True
    while True:
        captured = read_frame(capture)
        if captured is None:
            logger.error("camera stopped returning frames")
            return EXIT_CAMERA_LOST
        image = cover_resize(captured, DEFAULT_WIDTH, DEFAULT_HEIGHT)
        timestamp_ms = clock.tick()
        frame = Frame(timestamp_ms=timestamp_ms, hands=pipeline.tracker.track(image, timestamp_ms))
        if detector.update(frame):
            snaps.record(timestamp_ms)

        output = render_output(image, timestamp_ms, pipeline)
        if pipeline.virtual_camera:
            pipeline.virtual_camera.send(output)

        preview = (
            render_preview(output.copy(), frame, detector, clock, snaps, HELP_TEXT)
            if is_overlay_visible
            else np.asarray(cv2.flip(output, 1), dtype=np.uint8)
        )
        cv2.imshow(WINDOW_TITLE, preview)

        key = cv2.waitKey(1) & KEY_MASK
        if key in QUIT_KEYS:
            return EXIT_OK
        if key == OVERLAY_KEY:
            is_overlay_visible = not is_overlay_visible


def open_output(
    stack: contextlib.ExitStack[bool | None], arguments: argparse.Namespace, fps: float
) -> VirtualCamera | None:
    if not arguments.is_virtual_camera_enabled:
        return None
    virtual_camera = open_virtual_camera(DEFAULT_WIDTH, DEFAULT_HEIGHT, fps)
    stack.callback(virtual_camera.close)
    return virtual_camera


def run(arguments: argparse.Namespace) -> int:
    background = load_background(arguments.background, DEFAULT_WIDTH, DEFAULT_HEIGHT)
    with contextlib.ExitStack() as stack:
        tracker = stack.enter_context(HandTracker())
        segmenter = stack.enter_context(PersonSegmenter())
        capture = open_camera(arguments.camera)
        stack.callback(capture.release)
        stack.callback(cv2.destroyAllWindows)
        granted_fps = capture.get(cv2.CAP_PROP_FPS)
        output_fps = granted_fps if granted_fps > 0 else REQUESTED_FPS
        pipeline = Pipeline(
            tracker=tracker,
            segmenter=segmenter,
            background=background,
            virtual_camera=open_output(stack, arguments, output_fps),
        )
        return run_loop(capture, pipeline)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    arguments = parse_arguments(argv)
    try:
        return run(arguments)
    except SetupError as error:
        logger.error("%s", error)
        return EXIT_SETUP_FAILED


if __name__ == "__main__":
    sys.exit(main())
