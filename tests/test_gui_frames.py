import numpy as np
from PySide6.QtGui import QGuiApplication

from snap_vanish.gui.frames import to_video_frame


def test_to_video_frame_keeps_size_and_is_valid(qt_application: QGuiApplication) -> None:
    image = np.zeros((72, 128, 3), dtype=np.uint8)

    frame = to_video_frame(image)

    assert frame.isValid()
    assert (frame.width(), frame.height()) == (128, 72)


def test_to_video_frame_keeps_colours(qt_application: QGuiApplication) -> None:
    image = np.zeros((4, 4, 3), dtype=np.uint8)
    image[:, :] = (255, 0, 0)

    picture = to_video_frame(image).toImage()

    assert picture.pixelColor(0, 0).blue() == 255
    assert picture.pixelColor(0, 0).red() == 0


def test_to_video_frame_owns_its_pixels(qt_application: QGuiApplication) -> None:
    image = np.zeros((4, 4, 3), dtype=np.uint8)
    frame = to_video_frame(image)

    image[:, :] = 255

    assert frame.toImage().pixelColor(0, 0).red() == 0
