import logging
import time
from dataclasses import dataclass

import cv2
import numpy as np

from snap_vanish.camera import Image
from snap_vanish.hands import Frame
from snap_vanish.overlay import draw_hands, draw_snap_flash, draw_status
from snap_vanish.snap import MILLISECONDS_PER_SECOND, SnapDetector, measure

logger = logging.getLogger(__name__)

SNAP_FLASH_MS = 700
FPS_SMOOTHING = 0.1
ESCAPE_KEY = 27
QUIT_KEYS = {ord("q"), ESCAPE_KEY}
KEY_MASK = 0xFF
NANOSECONDS_PER_MILLISECOND = 1_000_000
DEFAULT_CAMERA_INDEX = 0

EXIT_OK = 0
EXIT_CAMERA_LOST = 2
EXIT_SETUP_FAILED = 3
EXIT_VIRTUAL_CAMERA_LOST = 4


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


def mirror(image: Image) -> Image:
    return np.asarray(cv2.flip(image, 1), dtype=np.uint8)


def render_preview(
    image: Image,
    frame: Frame,
    detector: SnapDetector,
    clock: SessionClock,
    snaps: SnapCounter,
    help_text: str,
    are_hands_visible: bool = True,
) -> Image:
    """Draws landmarks (if visible) on `image` in place; returns a mirrored copy with status."""
    if are_hands_visible:
        draw_hands(image, frame.hands)
    preview = mirror(image)
    hand_lines = [
        f"{hand.side}: {phase}  gap {measure(hand).gap:.2f}"
        for hand, phase in zip(frame.hands, detector.phase_by_hand, strict=True)
    ]
    draw_status(
        preview, [f"fps {clock.fps:.0f}", f"snaps {snaps.count}  ({help_text})", *hand_lines]
    )
    if snaps.is_flashing(frame.timestamp_ms):
        draw_snap_flash(preview)
    return preview
