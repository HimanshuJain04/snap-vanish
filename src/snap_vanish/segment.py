from types import TracebackType
from typing import Any, Self

import cv2
import mediapipe as mp
import numpy as np
from numpy.typing import NDArray

from snap_vanish.camera import Image
from snap_vanish.models import SELFIE_SEGMENTER, ensure_model

Mask = NDArray[np.float32]


class PersonSegmenter:
    """MediaPipe selfie segmenter in VIDEO mode. Timestamps passed to `mask` must increase."""

    def __init__(self) -> None:
        vision = mp.tasks.vision
        options = vision.ImageSegmenterOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(ensure_model(SELFIE_SEGMENTER))),
            running_mode=vision.RunningMode.VIDEO,
            output_confidence_masks=True,
            output_category_mask=False,
        )
        self._segmenter: Any = vision.ImageSegmenter.create_from_options(options)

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
        """Person probability per pixel, shape (height, width), values in [0, 1]."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._segmenter.segment_for_video(image, timestamp_ms)
        return np.array(result.confidence_masks[0].numpy_view()[..., 0], dtype=np.float32)
