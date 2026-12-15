import logging
from types import TracebackType
from typing import Any, Self

import cv2
import mediapipe as mp
import numpy as np
from numpy.typing import NDArray

from snap_vanish.camera import Image
from snap_vanish.models import SELFIE_MULTICLASS_SEGMENTER, ensure_model

logger = logging.getLogger(__name__)

Mask = NDArray[np.float32]

BACKGROUND_CATEGORY = 0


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
    """MediaPipe multiclass selfie segmenter in VIDEO mode, on the GPU when available.

    Timestamps passed to `mask` must increase.
    """

    def __init__(self) -> None:
        delegate = mp.tasks.BaseOptions.Delegate
        try:
            self._segmenter: Any = create_segmenter(delegate.GPU)
        except RuntimeError as error:
            logger.warning("GPU segmentation unavailable (%s); using the slower CPU", error)
            self._segmenter = create_segmenter(delegate.CPU)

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
        return np.asarray(1.0 - background, dtype=np.float32)
