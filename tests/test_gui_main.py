from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
from PySide6.QtCore import QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from test_bridge import STATUS, RecordingCommands, frame_with

from snap_vanish.gui.bridge import Bridge
from snap_vanish.gui.main import (
    StillPictureCapture,
    close_window,
    create_window,
    load_settings_for_app,
    log_uncaught_error,
)
from snap_vanish.gui.preferences import Preferences
from snap_vanish.link_state import LinkState
from snap_vanish.settings import Settings
from snap_vanish.setup_checks import CheckResult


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


STUDIO_PAGE = 0
SETUP_PAGE = 3


def make_preferences(library: Path) -> Preferences:
    def keep(settings: Settings) -> None:
        return None

    class IgnoredEngine:
        def apply_settings(self, settings: Settings) -> None:
            return None

    return Preferences(IgnoredEngine(), Settings(), save=keep, library=library, camera_names=list)


def test_main_qml_loads_without_warnings(qt_application: QGuiApplication, tmp_path: Path) -> None:
    engine = QQmlApplicationEngine()
    warnings: list[str] = []
    engine.warnings.connect(lambda errors: warnings.extend(error.toString() for error in errors))
    bridge = Bridge(RecordingCommands(), "bad config")

    preferences = make_preferences(tmp_path)

    is_loaded = create_window(engine, bridge, preferences)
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


def test_stopped_engine_is_reported_once_and_disables_sending_controls(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    engine = QQmlApplicationEngine()
    bridge = Bridge(RecordingCommands())
    preferences = make_preferences(tmp_path)
    assert create_window(engine, bridge, preferences)
    root = engine.rootObjects()[0]

    stopped = replace(
        STATUS,
        camera=LinkState.MISSING,
        sending=LinkState.MISSING,
        sending_detail="Something went wrong",
        error="Something went wrong",
    )
    bridge.show_frame(frame_with(stopped))
    qt_application.processEvents()
    banner = root.findChild(QObject, "sendingBanner")
    send_switch = root.findChild(QObject, "sendSwitch")
    assert banner is not None
    assert send_switch is not None
    message = banner.property("message")
    is_switch_enabled = send_switch.property("enabled")
    close_window(engine)

    assert message == ""
    assert is_switch_enabled is False


@pytest.mark.parametrize(
    ("obs_state", "expected_page"),
    [(LinkState.MISSING, SETUP_PAGE), (LinkState.OK, STUDIO_PAGE)],
)
def test_window_opens_setup_only_when_setup_is_incomplete(
    qt_application: QGuiApplication, tmp_path: Path, obs_state: LinkState, expected_page: int
) -> None:
    engine = QQmlApplicationEngine()
    bridge = Bridge(RecordingCommands())
    preferences = make_preferences(tmp_path)
    assert create_window(engine, bridge, preferences)
    root = engine.rootObjects()[0]

    bridge.set_checks(
        {
            "camera": CheckResult(LinkState.OK, "Camera access is allowed"),
            "obs": CheckResult(obs_state, "OBS"),
            "extension": CheckResult(LinkState.OK, "on"),
        }
    )
    qt_application.processEvents()
    page = root.property("currentPage")
    close_window(engine)

    assert page == expected_page
