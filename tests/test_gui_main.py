import time
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
from PySide6.QtCore import Q_ARG, QMetaObject, QObject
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
from snap_vanish.gui.updates import Updates
from snap_vanish.link_state import LinkState
from snap_vanish.settings import Settings
from snap_vanish.setup_checks import CheckResult
from snap_vanish.updates import CheckProblem, Release, UpdateCheckResult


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
UPDATE_WAIT_SECONDS = 2.0
SETTINGS_PAGE = 2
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
    updates = Updates(
        fetch=lambda: UpdateCheckResult(release=None, problem=CheckProblem.NETWORK), current="0.2.0"
    )

    is_loaded = create_window(engine, bridge, preferences, updates)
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
    updates = Updates(
        fetch=lambda: UpdateCheckResult(release=None, problem=CheckProblem.NETWORK), current="0.2.0"
    )
    assert create_window(engine, bridge, preferences, updates)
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


def open_window_with_checks(
    application: QGuiApplication,
    tmp_path: Path,
    checks: dict[str, CheckResult],
    camera: LinkState,
    page_before: int | None = None,
) -> int:
    engine = QQmlApplicationEngine()
    bridge = Bridge(RecordingCommands())
    preferences = make_preferences(tmp_path)
    updates = Updates(
        fetch=lambda: UpdateCheckResult(release=None, problem=CheckProblem.NETWORK), current="0.2.0"
    )
    assert create_window(engine, bridge, preferences, updates)
    root = engine.rootObjects()[0]
    if page_before is not None:
        QMetaObject.invokeMethod(root, "goTo", Q_ARG("QVariant", page_before))

    bridge.set_checks(checks)
    bridge.show_frame(frame_with(replace(STATUS, camera=camera)))
    application.processEvents()
    page = root.property("currentPage")
    close_window(engine)
    assert preferences is not None
    return int(page)


def ready_checks(**overrides: LinkState) -> dict[str, CheckResult]:
    states = {"camera": LinkState.OK, "obs": LinkState.OK, "extension": LinkState.OK}
    states.update(overrides)
    return {name: CheckResult(state, name) for name, state in states.items()}


def test_window_opens_setup_when_obs_is_missing(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    page = open_window_with_checks(
        qt_application, tmp_path, ready_checks(obs=LinkState.MISSING), LinkState.OK
    )

    assert page == SETUP_PAGE


def test_window_stays_on_studio_when_setup_is_complete(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    page = open_window_with_checks(qt_application, tmp_path, ready_checks(), LinkState.OK)

    assert page == STUDIO_PAGE


def test_a_working_camera_outweighs_an_undecided_permission_at_launch(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    page = open_window_with_checks(
        qt_application, tmp_path, ready_checks(camera=LinkState.WARNING), LinkState.OK
    )

    assert page == STUDIO_PAGE


def test_launch_rule_leaves_a_page_the_user_already_chose(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    page = open_window_with_checks(
        qt_application,
        tmp_path,
        ready_checks(obs=LinkState.MISSING),
        LinkState.OK,
        page_before=SETTINGS_PAGE,
    )

    assert page == SETTINGS_PAGE


NEWER_RELEASE = Release(
    version="0.3.0",
    page_url="https://github.com/HimanshuJain04/snap-vanish/releases/tag/v0.3.0",
    download_url="https://github.com/HimanshuJain04/snap-vanish/releases/download/v0.3.0/snap-vanish.dmg",
)


@pytest.mark.parametrize(("current", "is_shown"), [("0.2.0", True), ("0.3.0", False)])
def test_update_banner_shows_only_for_a_newer_release(
    qt_application: QGuiApplication, tmp_path: Path, current: str, is_shown: bool
) -> None:
    engine = QQmlApplicationEngine()
    bridge = Bridge(RecordingCommands())
    preferences = make_preferences(tmp_path)
    updates = Updates(
        fetch=lambda: UpdateCheckResult(release=NEWER_RELEASE, problem=None), current=current
    )
    assert create_window(engine, bridge, preferences, updates)
    root = engine.rootObjects()[0]

    updates.check()
    deadline = time.monotonic() + UPDATE_WAIT_SECONDS
    while updates.property("isChecking") and time.monotonic() < deadline:
        qt_application.processEvents()
    qt_application.processEvents()
    banner = root.findChild(QObject, "updateBanner")
    assert banner is not None
    is_visible = banner.property("visible")
    close_window(engine)
    updates.shutdown()

    assert is_visible is is_shown
