import cv2
from PySide6.QtGui import QImage
from PySide6.QtMultimedia import QVideoFrame

from snap_vanish.camera import Image

BYTES_PER_RGBX_PIXEL = 4


def to_video_frame(image: Image) -> QVideoFrame:
    """A QVideoFrame holding its own copy of the BGR `image`."""
    height, width = image.shape[:2]
    rgbx = cv2.cvtColor(image, cv2.COLOR_BGR2RGBA)
    picture = QImage(
        rgbx.data, width, height, width * BYTES_PER_RGBX_PIXEL, QImage.Format.Format_RGBX8888
    )
    return QVideoFrame(picture.copy())
