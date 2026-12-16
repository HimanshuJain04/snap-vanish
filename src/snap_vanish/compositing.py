from pathlib import Path

import cv2
import numpy as np

from snap_vanish.camera import Image
from snap_vanish.errors import SetupError
from snap_vanish.paths import DATA_DIRECTORY
from snap_vanish.segment import Mask

BUNDLED_BACKGROUND_PATH = Path(__file__).resolve().parent / "assets" / "clouds.png"
BACKGROUNDS_DIRECTORY = DATA_DIRECTORY / "backgrounds"
LOCAL_BACKGROUND_PATH = BACKGROUNDS_DIRECTORY / "default.png"
MASK_BACKGROUND_BELOW = 0.3
MASK_PERSON_ABOVE = 0.7
GUIDE_DOWNSCALE = 2
GUIDE_RADIUS = 4
GUIDE_EDGE_CONTRAST = 0.01 * 255


def cover_resize(image: Image, width: int, height: int) -> Image:
    """Scale `image` to cover width x height without stretching, then center-crop to it."""
    source_height, source_width = image.shape[:2]
    if (source_width, source_height) == (width, height):
        return image
    scale = max(width / source_width, height / source_height)
    scaled_width = max(width, round(source_width * scale))
    scaled_height = max(height, round(source_height * scale))
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    scaled = cv2.resize(image, (scaled_width, scaled_height), interpolation=interpolation)
    left = (scaled_width - width) // 2
    top = (scaled_height - height) // 2
    return np.ascontiguousarray(scaled[top : top + height, left : left + width], dtype=np.uint8)


def default_background_path(local_path: Path = LOCAL_BACKGROUND_PATH) -> Path:
    """`local_path` when that file exists (it is git-ignored), else the bundled clouds picture."""
    return local_path if local_path.is_file() else BUNDLED_BACKGROUND_PATH


def load_background(path: Path | None, width: int, height: int) -> Image:
    """`path` (or the default background) cover-resized to width x height; SetupError if bad."""
    if path is None:
        path = default_background_path()
    if not path.is_file():
        raise SetupError(f"no file at {path}")
    picture = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if picture is None:
        raise SetupError(
            f"could not read or decode {path}; use a JPEG or PNG picture (HEIC does not work)"
        )
    return cover_resize(np.asarray(picture, dtype=np.uint8), width, height)


def snap_to_frame_edges(mask: Mask, frame: Image) -> Mask:
    """Guided filter at reduced size, so mask edges follow the edges visible in `frame`."""
    height, width = mask.shape
    small_size = (max(1, width // GUIDE_DOWNSCALE), max(1, height // GUIDE_DOWNSCALE))
    small_frame = cv2.resize(frame, small_size, interpolation=cv2.INTER_AREA)
    small_mask = cv2.resize(mask, small_size, interpolation=cv2.INTER_AREA)
    guided = cv2.ximgproc.guidedFilter(
        guide=small_frame, src=small_mask, radius=GUIDE_RADIUS, eps=GUIDE_EDGE_CONTRAST**2
    )
    return np.asarray(cv2.resize(guided, (width, height), interpolation=cv2.INTER_LINEAR))


def refine_mask(mask: Mask, frame: Image) -> Mask:
    """Edges snapped to `frame`, then smoothstep from MASK_BACKGROUND_BELOW to MASK_PERSON_ABOVE."""
    span = MASK_PERSON_ABOVE - MASK_BACKGROUND_BELOW
    ramp = np.clip((snap_to_frame_edges(mask, frame) - MASK_BACKGROUND_BELOW) / span, 0.0, 1.0)
    return np.asarray(ramp * ramp * (3.0 - 2.0 * ramp), dtype=np.float32)


def composite(frame: Image, mask: Mask, background: Image) -> Image:
    """Person from `frame` where `mask` is 1 over `background` where it is 0, blended between."""
    return np.asarray(cv2.blendLinear(frame, background, mask, 1.0 - mask), dtype=np.uint8)
