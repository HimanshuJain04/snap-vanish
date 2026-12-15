from dataclasses import dataclass, field
from types import TracebackType
from typing import Any, Self

import cv2
import mediapipe as mp
import numpy as np
from numpy.typing import NDArray

from snap_vanish.camera import Image
from snap_vanish.models import HAND_LANDMARKER, ensure_model

LANDMARK_COUNT = 21

Points = NDArray[np.float64]


@dataclass(frozen=True, eq=False)
class Hand:
    """One detected hand. `points` is (21, 2) in pixel units, MediaPipe landmark order."""

    side: str
    points: Points


@dataclass(frozen=True)
class Frame:
    timestamp_ms: int
    hands: list[Hand] = field(default_factory=list)


class HandTracker:
    """MediaPipe Hand Landmarker in VIDEO mode. Timestamps passed to `track` must increase."""

    def __init__(self, max_hands: int = 2) -> None:
        vision = mp.tasks.vision
        options = vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(ensure_model(HAND_LANDMARKER))),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max_hands,
        )
        self._landmarker: Any = vision.HandLandmarker.create_from_options(options)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._landmarker.close()

    def track(self, frame_bgr: Image, timestamp_ms: int) -> list[Hand]:
        height, width = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(image, timestamp_ms)
        return [
            Hand(
                side=handedness[0].category_name,
                points=np.array(
                    [[landmark.x * width, landmark.y * height] for landmark in landmarks],
                    dtype=np.float64,
                ),
            )
            for landmarks, handedness in zip(result.hand_landmarks, result.handedness, strict=True)
        ]
