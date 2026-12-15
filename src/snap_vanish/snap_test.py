import argparse
import contextlib
import logging
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from snap_vanish.camera import open_camera, read_frame
from snap_vanish.hands import Frame, HandTracker
from snap_vanish.overlay import draw_hands, draw_snap_flash, draw_status
from snap_vanish.recording import RecordingHeader, RecordingWriter, read_recording
from snap_vanish.snap import SnapDetector, count_snaps, measure

logger = logging.getLogger(__name__)

WINDOW_TITLE = "snap-vanish snap test"
SNAP_FLASH_MS = 700
FPS_SMOOTHING = 0.1
QUIT_KEYS = {ord("q"), 27}
RESET_KEY = ord("r")


def parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="snap-test",
        description="Show hand landmarks and flash SNAP when a finger snap is detected.",
    )
    parser.add_argument("--camera", type=int, default=0, help="camera index (default 0)")
    parser.add_argument("--record", type=Path, help="write every frame's landmarks to this file")
    parser.add_argument("--label", help="label stored in the recording (default: file name)")
    parser.add_argument("--expect", type=int, help="how many snaps you will do while recording")
    parser.add_argument(
        "--replay",
        type=Path,
        nargs="+",
        help="no camera: run the detector over recordings and compare with their expected count",
    )
    arguments = parser.parse_args(argv)
    if arguments.record and arguments.expect is None:
        parser.error("--record needs --expect (use 0 for a non-snap gesture recording)")
    return arguments


def replay(paths: list[Path]) -> int:
    mismatches = 0
    for path in paths:
        header, frames = read_recording(path)
        snaps = count_snaps(frames)
        is_match = len(snaps) == header.expected_snaps
        mismatches += 0 if is_match else 1
        logger.info(
            "%s: %s, expected %d, detected %d at %s ms",
            "ok" if is_match else "MISMATCH",
            path,
            header.expected_snaps,
            len(snaps),
            snaps,
        )
    return 1 if mismatches else 0


def monotonic_ms() -> int:
    return time.monotonic_ns() // 1_000_000


def run_live(arguments: argparse.Namespace) -> int:
    capture = open_camera(arguments.camera)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    detector = SnapDetector()
    snap_count = 0
    last_snap_ms: int | None = None
    previous_ms = -1
    fps = 0.0

    with contextlib.ExitStack() as stack:
        tracker = stack.enter_context(HandTracker())
        writer = None
        if arguments.record:
            header = RecordingHeader(
                label=arguments.label or arguments.record.stem,
                expected_snaps=arguments.expect,
                width=width,
                height=height,
                fps=capture.get(cv2.CAP_PROP_FPS),
            )
            writer = stack.enter_context(RecordingWriter(arguments.record, header))
            logger.info("recording to %s", arguments.record)

        while True:
            image = read_frame(capture)
            if image is None:
                logger.error("camera stopped returning frames")
                break
            timestamp_ms = max(monotonic_ms(), previous_ms + 1)
            if previous_ms >= 0:
                instant_fps = 1000 / (timestamp_ms - previous_ms)
                fps = instant_fps if fps == 0 else fps + FPS_SMOOTHING * (instant_fps - fps)
            previous_ms = timestamp_ms

            frame = Frame(timestamp_ms=timestamp_ms, hands=tracker.track(image, timestamp_ms))
            if writer:
                writer.write(frame)
            if detector.update(frame):
                snap_count += 1
                last_snap_ms = timestamp_ms
                logger.info("snap %d at %d ms", snap_count, timestamp_ms)

            draw_hands(image, frame.hands)
            preview = np.asarray(cv2.flip(image, 1), dtype=np.uint8)
            phases = detector.phase_by_side
            draw_status(
                preview,
                [f"fps {fps:.0f}", f"snaps {snap_count}  (r resets, q quits)"]
                + [
                    f"{hand.side}: {phases.get(hand.side, 'idle')}  gap {measure(hand).gap:.2f}"
                    for hand in frame.hands
                ],
            )
            if last_snap_ms is not None and timestamp_ms - last_snap_ms < SNAP_FLASH_MS:
                draw_snap_flash(preview)
            cv2.imshow(WINDOW_TITLE, preview)

            key = cv2.waitKey(1) & 0xFF
            if key in QUIT_KEYS:
                break
            if key == RESET_KEY:
                snap_count = 0

    capture.release()
    cv2.destroyAllWindows()
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    arguments = parse_arguments(argv)
    if arguments.replay:
        return replay(arguments.replay)
    return run_live(arguments)


if __name__ == "__main__":
    sys.exit(main())
