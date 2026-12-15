import argparse
import contextlib
import logging
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from snap_vanish.camera import Image, open_camera, read_frame
from snap_vanish.errors import SetupError
from snap_vanish.hands import Frame, HandTracker
from snap_vanish.overlay import draw_hands, draw_snap_flash, draw_status
from snap_vanish.recording import (
    RecordingFormatError,
    RecordingHeader,
    RecordingWriter,
    read_recording,
)
from snap_vanish.snap import MILLISECONDS_PER_SECOND, SnapDetector, count_snaps, measure

logger = logging.getLogger(__name__)

WINDOW_TITLE = "snap-vanish snap test"
SNAP_FLASH_MS = 700
FPS_SMOOTHING = 0.1
ESCAPE_KEY = 27
QUIT_KEYS = {ord("q"), ESCAPE_KEY}
RESET_KEY = ord("r")
KEY_MASK = 0xFF
NANOSECONDS_PER_MILLISECOND = 1_000_000
DEFAULT_CAMERA_INDEX = 0

EXIT_OK = 0
EXIT_REPLAY_MISMATCH = 1
EXIT_CAMERA_LOST = 2
EXIT_SETUP_FAILED = 3


def parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="snap-test",
        description="Show hand landmarks and flash SNAP when a finger snap is detected.",
    )
    parser.add_argument("--camera", type=int, help=f"camera index (default {DEFAULT_CAMERA_INDEX})")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", type=Path, help="write every frame's landmarks to this file")
    mode.add_argument(
        "--replay",
        type=Path,
        nargs="+",
        help="no camera: run the detector over recordings and compare with their expected count",
    )
    parser.add_argument("--label", help="label stored in the recording (default: file name)")
    parser.add_argument("--expect", type=int, help="how many snaps you will do while recording")
    arguments = parser.parse_args(argv)

    if arguments.replay and arguments.camera is not None:
        parser.error("--camera does not apply to --replay")
    if arguments.record is None and (arguments.label or arguments.expect is not None):
        parser.error("--label and --expect only apply with --record")
    if arguments.record is not None:
        if arguments.expect is None or arguments.expect < 0:
            parser.error("--record needs --expect N with N >= 0 (0 for a non-snap gesture)")
        if arguments.record.exists():
            parser.error(f"{arguments.record} already exists; pick a new name or delete it first")
    return arguments


def replay_one(path: Path) -> bool:
    try:
        header, frames = read_recording(path)
    except (RecordingFormatError, OSError) as error:
        logger.error("UNREADABLE: %s", error)
        return False
    snaps = count_snaps(frames)
    is_match = len(snaps) == header.expected_snaps
    logger.info(
        "%s: %s, expected %d, detected %d at %s ms",
        "ok" if is_match else "MISMATCH",
        path,
        header.expected_snaps,
        len(snaps),
        snaps,
    )
    return is_match


def replay(paths: list[Path]) -> int:
    results = [replay_one(path) for path in paths]
    return EXIT_OK if all(results) else EXIT_REPLAY_MISMATCH


@dataclass
class SessionClock:
    previous_ms: int = -1
    fps: float = 0.0

    def tick(self) -> int:
        """Strictly increasing millisecond timestamp for this frame; also updates `fps`."""
        timestamp_ms = max(time.monotonic_ns() // NANOSECONDS_PER_MILLISECOND, self.previous_ms + 1)
        if self.previous_ms >= 0:
            instant_fps = MILLISECONDS_PER_SECOND / (timestamp_ms - self.previous_ms)
            is_first_sample = self.fps == 0
            self.fps = (
                instant_fps
                if is_first_sample
                else self.fps + FPS_SMOOTHING * (instant_fps - self.fps)
            )
        self.previous_ms = timestamp_ms
        return timestamp_ms


@dataclass
class SnapCounter:
    count: int = 0
    last_snap_ms: int | None = None

    def record(self, timestamp_ms: int) -> None:
        self.count += 1
        self.last_snap_ms = timestamp_ms
        logger.info("snap %d at %d ms", self.count, timestamp_ms)

    def is_flashing(self, timestamp_ms: int) -> bool:
        return self.last_snap_ms is not None and timestamp_ms - self.last_snap_ms < SNAP_FLASH_MS


def render_preview(
    image: Image, frame: Frame, detector: SnapDetector, clock: SessionClock, snaps: SnapCounter
) -> Image:
    draw_hands(image, frame.hands)
    preview = np.asarray(cv2.flip(image, 1), dtype=np.uint8)
    hand_lines = [
        f"{hand.side}: {phase}  gap {measure(hand).gap:.2f}"
        for hand, phase in zip(frame.hands, detector.phase_by_hand, strict=True)
    ]
    draw_status(
        preview, [f"fps {clock.fps:.0f}", f"snaps {snaps.count}  (r resets, q quits)", *hand_lines]
    )
    if snaps.is_flashing(frame.timestamp_ms):
        draw_snap_flash(preview)
    return preview


def run_loop(
    capture: cv2.VideoCapture, tracker: HandTracker, writer: RecordingWriter | None
) -> int:
    detector = SnapDetector()
    clock = SessionClock()
    snaps = SnapCounter()
    while True:
        image = read_frame(capture)
        if image is None:
            logger.error("camera stopped returning frames")
            return EXIT_CAMERA_LOST
        timestamp_ms = clock.tick()
        frame = Frame(timestamp_ms=timestamp_ms, hands=tracker.track(image, timestamp_ms))
        if writer:
            writer.write(frame)
        if detector.update(frame):
            snaps.record(timestamp_ms)
        cv2.imshow(WINDOW_TITLE, render_preview(image, frame, detector, clock, snaps))

        key = cv2.waitKey(1) & KEY_MASK
        if key in QUIT_KEYS:
            if writer:
                writer.mark_complete()
            return EXIT_OK
        if key == RESET_KEY:
            snaps = SnapCounter()


def open_writer(
    stack: contextlib.ExitStack[bool | None],
    arguments: argparse.Namespace,
    capture: cv2.VideoCapture,
) -> RecordingWriter | None:
    if arguments.record is None:
        return None
    header = RecordingHeader(
        label=arguments.label or arguments.record.stem,
        expected_snaps=arguments.expect,
        width=int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
        height=int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        fps=capture.get(cv2.CAP_PROP_FPS),
    )
    logger.info("recording to %s; quit with q to keep it", arguments.record)
    return stack.enter_context(RecordingWriter(arguments.record, header))


def run_live(arguments: argparse.Namespace) -> int:
    with contextlib.ExitStack() as stack:
        tracker = stack.enter_context(HandTracker())
        capture = open_camera(
            DEFAULT_CAMERA_INDEX if arguments.camera is None else arguments.camera
        )
        stack.callback(capture.release)
        stack.callback(cv2.destroyAllWindows)
        writer = open_writer(stack, arguments, capture)
        return run_loop(capture, tracker, writer)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    arguments = parse_arguments(argv)
    if arguments.replay:
        return replay(arguments.replay)
    try:
        return run_live(arguments)
    except SetupError as error:
        logger.error("%s", error)
        return EXIT_SETUP_FAILED


if __name__ == "__main__":
    sys.exit(main())
