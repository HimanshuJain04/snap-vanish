import os
from collections.abc import Iterator

import pytest
from PySide6.QtGui import QGuiApplication

OFFSCREEN_PLATFORM = "offscreen"


@pytest.fixture(scope="session")
def qt_application() -> Iterator[QGuiApplication]:
    os.environ.setdefault("QT_QPA_PLATFORM", OFFSCREEN_PLATFORM)
    application = QGuiApplication.instance() or QGuiApplication([])
    assert isinstance(application, QGuiApplication)
    yield application
