from pathlib import Path

import cv2
import numpy as np

from snap_vanish.camera import Image
from snap_vanish.segment import Mask

DEFAULT_BACKGROUND_BGR = (48, 48, 48)
MASK_FEATHER_KERNEL = 7


def load_background(path: Path | None, width: int, height: int) -> Image:
    """`path` scaled to cover width x height and center-cropped; solid gray when `path` is None."""
    if path is None:
        return np.full((height, width, 3), DEFAULT_BACKGROUND_BGR, dtype=np.uint8)
    picture = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if picture is None:
        raise ValueError(f"could not read background picture {path}")
    source_height, source_width = picture.shape[:2]
    scale = max(width / source_width, height / source_height)
    scaled_width = max(width, round(source_width * scale))
    scaled_height = max(height, round(source_height * scale))
    scaled = cv2.resize(picture, (scaled_width, scaled_height), interpolation=cv2.INTER_AREA)
    left = (scaled_width - width) // 2
    top = (scaled_height - height) // 2
    return np.ascontiguousarray(scaled[top : top + height, left : left + width], dtype=np.uint8)


def feather_mask(mask: Mask) -> Mask:
    kernel = (MASK_FEATHER_KERNEL, MASK_FEATHER_KERNEL)
    return np.asarray(cv2.GaussianBlur(mask, kernel, 0), dtype=np.float32)


def composite(frame: Image, mask: Mask, background: Image) -> Image:
    """Person from `frame` where `mask` is 1 over `background` where it is 0, blended between."""
    weight = mask[..., np.newaxis]
    blended = frame.astype(np.float32) * weight + background.astype(np.float32) * (1 - weight)
    return np.rint(blended).astype(np.uint8)
