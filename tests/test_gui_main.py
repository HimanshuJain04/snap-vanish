from pathlib import Path

import cv2
import numpy as np
import pytest
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from test_bridge import RecordingCommands

from snap_vanish.gui.bridge import Bridge
from snap_vanish.gui.main import (
    StillPictureCapture,
    close_window,
    create_window,
    load_settings_for_app,
    log_uncaught_error,
)
from snap_vanish.settings import Settings


def test_bad_config_opens_with_defaults_and_warning(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text('gone_seconds = "five"\n', encoding="utf-8")

    settings, warning = load_settings_for_app(path)

    assert settings == Settings()
    assert "gone_seconds" in warning
    assert "default" in warning


def test_good_config_has_no_warning(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text("gone_seconds = 4\n", encoding="utf-8")

    settings, warning = load_settings_for_app(path)

    assert settings.timings.gone_ms == 4000
    assert warning == ""


def test_main_qml_loads_without_warnings(qt_application: QGuiApplication) -> None:
    engine = QQmlApplicationEngine()
    warnings: list[str] = []
    engine.warnings.connect(lambda errors: warnings.extend(error.toString() for error in errors))
    bridge = Bridge(RecordingCommands(), "bad config")

    is_loaded = create_window(engine, bridge)
    qt_application.processEvents()
    close_window(engine)

    assert is_loaded
    assert warnings == []
    assert engine.rootObjects() == []


def test_still_picture_capture_returns_the_picture(tmp_path: Path) -> None:
    path = tmp_path / "still.png"
    cv2.imwrite(str(path), np.full((10, 20, 3), 7, dtype=np.uint8))

    is_read_ok, frame = StillPictureCapture(path).read()

    assert is_read_ok
    assert isinstance(frame, np.ndarray)
    assert frame.shape == (10, 20, 3)


def test_uncaught_errors_reach_the_log(caplog: pytest.LogCaptureFixture) -> None:
    try:
        raise ValueError("boom")
    except ValueError as error:
        log_uncaught_error(type(error), error, error.__traceback__)

    assert "boom" in caplog.text
    assert caplog.records[-1].levelname == "CRITICAL"
