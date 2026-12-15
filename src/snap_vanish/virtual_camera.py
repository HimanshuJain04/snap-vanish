import logging
from typing import Protocol

import pyvirtualcam

from snap_vanish.camera import Image
from snap_vanish.errors import SetupError

logger = logging.getLogger(__name__)

VIRTUAL_CAMERA_BACKEND = "obs"
OBS_SETUP_HINT = (
    "Install OBS 30 or later, click Start Virtual Camera once, then Stop Virtual Camera and quit "
    "OBS. Run with --no-virtual-camera to try the cutout in the preview window only."
)


class VirtualCamera(Protocol):
    device: str

    def send(self, frame: Image) -> None: ...

    def close(self) -> None: ...


def open_virtual_camera(width: int, height: int, fps: float) -> VirtualCamera:
    """OBS Virtual Camera taking BGR frames of width x height; SetupError when it is missing."""
    try:
        camera: VirtualCamera = pyvirtualcam.Camera(
            width, height, fps, fmt=pyvirtualcam.PixelFormat.BGR, backend=VIRTUAL_CAMERA_BACKEND
        )
    except RuntimeError as error:
        raise SetupError(f"{error} {OBS_SETUP_HINT}") from error
    logger.info("sending video to %s at %dx%d", camera.device, width, height)
    return camera
