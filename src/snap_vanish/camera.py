import logging
import time
from typing import Protocol

import cv2
import numpy as np
from numpy.typing import NDArray

from snap_vanish.errors import SetupError

logger = logging.getLogger(__name__)

DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
FULL_HD_WIDTH = 1920
FULL_HD_HEIGHT = 1080
REQUESTED_FPS = 60

Image = NDArray[np.uint8]


class FrameSource(Protocol):
    def read(self) -> tuple[bool, object]: ...


CAMERA_PERMISSION_HINT = (
    "Check that no other app holds the camera and that your terminal has camera access in "
    "System Settings > Privacy & Security > Camera. If macOS just asked for camera access, "
    "allow it and run the command again."
)
MAX_CONSECUTIVE_READ_FAILURES = 10
READ_RETRY_DELAY_SECONDS = 0.05


def open_camera(
    index: int,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    fps: int = REQUESTED_FPS,
) -> cv2.VideoCapture:
    """Open camera `index` via AVFoundation; SetupError if it yields no frame."""
    capture = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION)
    if not capture.isOpened():
        raise SetupError(f"Could not open camera {index}. {CAMERA_PERMISSION_HINT}")

    capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    capture.set(cv2.CAP_PROP_FPS, fps)

    is_read_ok, _ = capture.read()
    if not is_read_ok:
        capture.release()
        raise SetupError(f"Camera {index} opened but returned no frame. {CAMERA_PERMISSION_HINT}")

    logger.info(
        "camera %d granted %dx%d at %.1f fps (asked %dx%d at %d)",
        index,
        int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
        int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        capture.get(cv2.CAP_PROP_FPS),
        width,
        height,
        fps,
    )
    return capture


def read_frame(capture: FrameSource) -> Image | None:
    """Next BGR frame, or None after MAX_CONSECUTIVE_READ_FAILURES failed reads in a row."""
    for attempt in range(MAX_CONSECUTIVE_READ_FAILURES):
        if attempt:
            time.sleep(READ_RETRY_DELAY_SECONDS)
        is_read_ok, frame = capture.read()
        if is_read_ok:
            return np.asarray(frame, dtype=np.uint8)
    return None
