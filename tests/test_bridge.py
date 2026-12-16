from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtMultimedia import QVideoSink

from snap_vanish.engine import EngineFrame, EngineStatus
from snap_vanish.gui.bridge import Bridge
from snap_vanish.link_state import LinkState
from snap_vanish.setup_checks import CheckResult
from snap_vanish.timeline import EffectState

STATUS = EngineStatus(
    camera=LinkState.OK,
    camera_detail="Camera is working",
    camera_fps=30.0,
    sending=LinkState.OK,
    sending_detail="Sending to OBS Virtual Camera",
    effect_state=EffectState.LIVE,
    profile="meet",
    is_hand_visible=True,
    snap_count=0,
)


def frame_with(status: EngineStatus) -> EngineFrame:
    return EngineFrame(np.zeros((8, 8, 3), dtype=np.uint8), status)


class RecordingCommands:
    def __init__(self) -> None:
        self.calls: list[tuple[str, object]] = []

    def vanish(self) -> None:
        self.calls.append(("vanish", None))

    def switch_profile(self, name: str) -> None:
        self.calls.append(("switch_profile", name))

    def set_sending(self, is_sending: bool) -> None:
        self.calls.append(("set_sending", is_sending))


def make_bridge() -> tuple[Bridge, RecordingCommands]:
    commands = RecordingCommands()
    return Bridge(commands), commands


def test_bridge_forwards_commands(qt_application: QGuiApplication) -> None:
    bridge, commands = make_bridge()

    bridge.vanish()
    bridge.switchProfile("zoom")
    bridge.setSending(False)

    assert commands.calls == [("vanish", None), ("switch_profile", "zoom"), ("set_sending", False)]


def test_status_reaches_qml_names(qt_application: QGuiApplication) -> None:
    bridge, _ = make_bridge()

    bridge.show_frame(frame_with(STATUS))

    assert bridge.property("status")["camera"] == "ok"
    assert bridge.property("status")["effectState"] == "live"
    assert bridge.property("status")["isHandVisible"] is True
    assert bridge.property("status")["isSending"] is True


def test_status_change_is_signalled_only_on_change(qt_application: QGuiApplication) -> None:
    bridge, _ = make_bridge()
    changes: list[None] = []
    bridge.statusChanged.connect(lambda: changes.append(None))

    bridge.show_frame(frame_with(STATUS))
    bridge.show_frame(frame_with(STATUS))
    bridge.show_frame(frame_with(replace(STATUS, profile="zoom")))

    assert len(changes) == 2


def test_fps_jitter_alone_does_not_signal(qt_application: QGuiApplication) -> None:
    bridge, _ = make_bridge()
    bridge.show_frame(frame_with(STATUS))
    changes: list[None] = []
    bridge.statusChanged.connect(lambda: changes.append(None))

    bridge.show_frame(frame_with(replace(STATUS, camera_fps=30.2)))

    assert changes == []


def test_snapped_fires_when_snap_count_rises(qt_application: QGuiApplication) -> None:
    bridge, _ = make_bridge()
    snaps: list[None] = []
    bridge.snapped.connect(lambda: snaps.append(None))

    bridge.show_frame(frame_with(STATUS))
    bridge.show_frame(frame_with(replace(STATUS, snap_count=1)))
    bridge.show_frame(frame_with(replace(STATUS, snap_count=1)))

    assert len(snaps) == 1


def test_preview_reaches_the_video_sink(qt_application: QGuiApplication) -> None:
    bridge, _ = make_bridge()
    sink = QVideoSink()
    bridge.attachVideoSink(sink)

    bridge.show_frame(frame_with(STATUS))

    assert sink.videoFrame().isValid()


def test_checks_reach_qml_names(qt_application: QGuiApplication) -> None:
    bridge, _ = make_bridge()

    bridge.set_checks({"obs": CheckResult(LinkState.WARNING, "OBS 29.1 is too old")})

    assert bridge.property("checks") == {
        "obs": {"state": "warning", "detail": "OBS 29.1 is too old"}
    }


def test_warning_starts_with_the_given_text(qt_application: QGuiApplication) -> None:
    assert Bridge(RecordingCommands(), "bad config").property("warning") == "bad config"


def test_reduced_motion_is_passed_to_qml(qt_application: QGuiApplication) -> None:
    bridge = Bridge(RecordingCommands(), is_reduced_motion=True)

    assert bridge.property("isReducedMotion") is True


def test_sending_off_is_its_own_state(qt_application: QGuiApplication) -> None:
    bridge, _ = make_bridge()

    bridge.show_frame(frame_with(replace(STATUS, sending=LinkState.OFF)))

    assert bridge.property("status")["sending"] == "off"
    assert bridge.property("status")["isSending"] is False


def test_open_log_folder_opens_the_log_directory(
    qt_application: QGuiApplication, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    opened: list[str] = []

    def record(url: QUrl) -> bool:
        opened.append(url.toLocalFile())
        return True

    monkeypatch.setattr("snap_vanish.gui.bridge.QDesktopServices.openUrl", record)
    bridge = Bridge(RecordingCommands(), log_directory=tmp_path)

    bridge.openLogFolder()

    assert opened == [str(tmp_path)]


@pytest.mark.parametrize(
    ("states", "is_needed"),
    [
        ({"camera": "ok", "obs": "ok", "extension": "ok", "obsRunning": "warning"}, False),
        ({"camera": "ok", "obs": "missing", "extension": "ok"}, True),
        ({"camera": "warning", "obs": "ok", "extension": "ok"}, True),
        ({"camera": "ok", "obs": "ok", "extension": "warning"}, True),
    ],
)
def test_setup_is_needed_when_a_required_check_is_not_ok(
    qt_application: QGuiApplication, states: dict[str, str], is_needed: bool
) -> None:
    bridge, _ = make_bridge()
    bridge.show_frame(frame_with(replace(STATUS, camera=LinkState.MISSING)))

    bridge.set_checks(
        {name: CheckResult(LinkState(state), "detail") for name, state in states.items()}
    )

    assert bridge.property("isSetupNeeded") is is_needed


def test_a_working_camera_outweighs_an_undecided_permission(
    qt_application: QGuiApplication,
) -> None:
    bridge, _ = make_bridge()
    bridge.show_frame(frame_with(STATUS))

    bridge.set_checks(
        {
            "camera": CheckResult(LinkState.WARNING, "undecided"),
            "obs": CheckResult(LinkState.OK, "OBS 33"),
            "extension": CheckResult(LinkState.OK, "on"),
        }
    )

    assert bridge.property("isSetupNeeded") is False


def test_open_link_opens_the_named_page(
    qt_application: QGuiApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []

    def record(url: QUrl) -> bool:
        opened.append(url.toString())
        return True

    monkeypatch.setattr("snap_vanish.gui.bridge.QDesktopServices.openUrl", record)
    bridge, _ = make_bridge()

    bridge.openLink("obsDownload")
    bridge.openLink("unknown")

    assert opened == ["https://obsproject.com/download"]


def test_open_obs_link_opens_the_copy_that_exists(
    qt_application: QGuiApplication, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    opened: list[str] = []

    def record(url: QUrl) -> bool:
        opened.append(url.toLocalFile())
        return True

    monkeypatch.setattr("snap_vanish.gui.bridge.QDesktopServices.openUrl", record)
    user_copy = tmp_path / "Applications" / "OBS.app"
    user_copy.mkdir(parents=True)
    monkeypatch.setattr(
        "snap_vanish.gui.bridge.OBS_APP_CANDIDATES", (tmp_path / "missing" / "OBS.app", user_copy)
    )
    bridge, _ = make_bridge()

    bridge.openLink("openObs")

    assert opened == [str(user_copy)]


def test_counted_setup_checks_reach_qml(qt_application: QGuiApplication) -> None:
    bridge, _ = make_bridge()

    assert bridge.property("countedChecks") == ["camera", "obs", "extension", "obsRunning"]
