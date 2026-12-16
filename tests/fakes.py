import numpy as np
from hand_poses import OPEN, make_hand

from snap_vanish.camera import Image
from snap_vanish.hands import Hand
from snap_vanish.segment import Mask

WIDTH = 1280
HEIGHT = 720


class StillTracker:
    def track(self, frame_bgr: Image, timestamp_ms: int) -> list[Hand]:
        return [make_hand(OPEN)]


class LeftHalfSegmenter:
    def mask(self, frame_bgr: Image, timestamp_ms: int) -> Mask:
        mask = np.zeros(frame_bgr.shape[:2], dtype=np.float32)
        mask[:, : frame_bgr.shape[1] // 2] = 1.0
        return mask


def camera_image() -> Image:
    image = np.full((HEIGHT, WIDTH, 3), 200, dtype=np.uint8)
    image[:, : WIDTH // 4] = (10, 20, 30)
    return image
