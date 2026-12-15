import logging

import cv2
import numpy as np
from numpy.typing import NDArray

logger = logging.getLogger(__name__)

DEFAULT_WIDTH = 1280
DEFAULT_HEIGHT = 720
REQUESTED_FPS = 60

Image = NDArray[np.uint8]

CAMERA_PERMISSION_HINT = (
    "Check that no other app holds the camera and that your terminal has camera access in "
    "System Settings > Privacy & Security > Camera. If macOS just asked for camera access, "
    "allow it and run the command again."
)
MAX_CONSECUTIVE_READ_FAILURES = 5


def open_camera(
    index: int,
    width: int = DEFAULT_WIDTH,
    height: int = DEFAULT_HEIGHT,
    fps: int = REQUESTED_FPS,
) -> cv2.VideoCapture:
    """Open camera `index` via AVFoundation; RuntimeError if it yields no frame."""
    capture = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION)
    if not capture.isOpened():
        raise RuntimeError(f"Could not open camera {index}. {CAMERA_PERMISSION_HINT}")

    capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    capture.set(cv2.CAP_PROP_FPS, fps)

    is_read_ok, _ = capture.read()
    if not is_read_ok:
        capture.release()
        raise RuntimeError(f"Camera {index} opened but returned no frame. {CAMERA_PERMISSION_HINT}")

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


def read_frame(capture: cv2.VideoCapture) -> Image | None:
    """Next BGR frame, or None after MAX_CONSECUTIVE_READ_FAILURES failed reads in a row."""
    for _ in range(MAX_CONSECUTIVE_READ_FAILURES):
        is_read_ok, frame = capture.read()
        if is_read_ok:
            return np.asarray(frame, dtype=np.uint8)
    return None
