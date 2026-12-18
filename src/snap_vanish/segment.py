from types import TracebackType
from typing import Any, Self

import cv2
import mediapipe as mp
import numpy as np
from numpy.typing import NDArray

from snap_vanish.camera import Image
from snap_vanish.models import SELFIE_MULTICLASS_SEGMENTER, ensure_model

Mask = NDArray[np.float32]

BACKGROUND_CATEGORY = 0
MASK_SMOOTHING = 0.5


def smooth(previous: Mask | None, current: Mask, weight: float = MASK_SMOOTHING) -> Mask:
    """`weight` of `current`, the rest of `previous`; `current` on the first or a resized frame."""
    if previous is None or previous.shape != current.shape:
        return current
    return np.asarray(weight * current + (1.0 - weight) * previous, dtype=np.float32)


def create_segmenter(delegate: Any) -> Any:
    vision = mp.tasks.vision
    options = vision.ImageSegmenterOptions(
        base_options=mp.tasks.BaseOptions(
            model_asset_path=str(ensure_model(SELFIE_MULTICLASS_SEGMENTER)), delegate=delegate
        ),
        running_mode=vision.RunningMode.VIDEO,
        output_confidence_masks=True,
        output_category_mask=False,
    )
    return vision.ImageSegmenter.create_from_options(options)


class PersonSegmenter:
    """MediaPipe multiclass selfie segmenter in VIDEO mode on the CPU.

    Timestamps passed to `mask` must increase.
    """

    def __init__(self) -> None:
        self._segmenter: Any = create_segmenter(mp.tasks.BaseOptions.Delegate.CPU)
        self._smoothed: Mask | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._segmenter.close()

    def mask(self, frame_bgr: Image, timestamp_ms: int) -> Mask:
        """Person probability per pixel (1 minus background), shape (height, width), in [0, 1]."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._segmenter.segment_for_video(image, timestamp_ms)
        background = np.squeeze(result.confidence_masks[BACKGROUND_CATEGORY].numpy_view())
        person = np.asarray(1.0 - background, dtype=np.float32)
        self._smoothed = smooth(self._smoothed, person)
        return self._smoothed
