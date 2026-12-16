import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol

from PySide6.QtCore import Property, QCameraPermission, QObject, QPermission, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtMultimedia import QVideoSink

from snap_vanish.engine import EngineFrame, EngineStatus
from snap_vanish.gui.frames import to_video_frame
from snap_vanish.link_state import LinkState
from snap_vanish.paths import LOG_DIRECTORY
from snap_vanish.settings import PROFILE_NAMES, PROFILE_TITLES
from snap_vanish.setup_checks import OBS_APP_CANDIDATES, CheckResult

SETUP_LINKS = {
    "cameraPrivacy": QUrl("x-apple.systempreferences:com.apple.preference.security?Privacy_Camera"),
    "obsDownload": QUrl("https://obsproject.com/download"),
    "extensions": QUrl("x-apple.systempreferences:com.apple.LoginItems-Settings.extension"),
}
OPEN_OBS_LINK = "openObs"
CAMERA_CHECK = "camera"
REQUIRED_CHECKS = (CAMERA_CHECK, "obs", "extension")
COUNTED_CHECKS = (*REQUIRED_CHECKS, "obsRunning")

logger = logging.getLogger(__name__)


class CheckScheduler(Protocol):
    def refresh(self) -> None: ...


class EngineCommands(Protocol):
    def vanish(self) -> None: ...

    def switch_profile(self, name: str) -> None: ...

    def set_sending(self, is_sending: bool) -> None: ...


def status_for_qml(status: EngineStatus) -> dict[str, Any]:
    return {
        "camera": status.camera.value,
        "cameraDetail": status.camera_detail,
        "cameraFps": round(status.camera_fps),
        "sending": status.sending.value,
        "sendingDetail": status.sending_detail,
        "isSending": status.sending is LinkState.OK,
        "effectState": status.effect_state.value,
        "profile": status.profile,
        "isHandVisible": status.is_hand_visible,
        "snapCount": status.snap_count,
        "error": status.error,
    }


class Bridge(QObject):
    """What the QML window reads and calls; lives on the window thread."""

    statusChanged = Signal()
    setupNeededChanged = Signal()
    checksChanged = Signal()
    snapped = Signal()

    def __init__(
        self,
        commands: EngineCommands,
        warning: str = "",
        is_reduced_motion: bool = False,
        log_directory: Path = LOG_DIRECTORY,
        check_scheduler: CheckScheduler | None = None,
    ) -> None:
        super().__init__()
        self._commands = commands
        self._check_scheduler = check_scheduler
        self._is_reduced_motion = is_reduced_motion
        self._log_directory = log_directory
        self._status: dict[str, Any] = {}
        self._checks: dict[str, dict[str, str]] = {}
        self._warning = warning
        self._snap_count = 0
        self._video_sink: QVideoSink | None = None

    def show_frame(self, frame: EngineFrame) -> None:
        if self._video_sink is not None:
            self._video_sink.setVideoFrame(to_video_frame(frame.preview))
        status = status_for_qml(frame.status)
        if status != self._status:
            is_camera_change = status.get("camera") != self._status.get("camera")
            self._status = status
            self.statusChanged.emit()
            if is_camera_change:
                self.setupNeededChanged.emit()
        if frame.status.snap_count > self._snap_count:
            self.snapped.emit()
        self._snap_count = frame.status.snap_count

    def is_camera_working(self) -> bool:
        return self._status.get("camera") == LinkState.OK.value

    def set_checks(self, checks: Mapping[str, CheckResult]) -> None:
        qml_checks = {
            name: {"state": result.state.value, "detail": result.detail}
            for name, result in checks.items()
        }
        if qml_checks != self._checks:
            self._checks = qml_checks
            self.checksChanged.emit()
            self.setupNeededChanged.emit()

    def _get_status(self) -> dict[str, Any]:
        return self._status

    def _get_checks(self) -> dict[str, dict[str, str]]:
        return self._checks

    def _get_warning(self) -> str:
        return self._warning

    def _get_is_setup_needed(self) -> bool:
        """True while a required check fails; a working camera counts as allowed camera access."""
        failing = {
            name
            for name in REQUIRED_CHECKS
            if self._checks.get(name, {}).get("state") != LinkState.OK.value
        }
        if self.is_camera_working():
            failing.discard(CAMERA_CHECK)
        return bool(failing)

    def _get_counted_checks(self) -> list[str]:
        return list(COUNTED_CHECKS)

    def _get_is_reduced_motion(self) -> bool:
        return self._is_reduced_motion

    def _get_profiles(self) -> list[dict[str, str]]:
        return [{"value": name, "title": PROFILE_TITLES[name]} for name in PROFILE_NAMES]

    status = Property(dict, _get_status, notify=statusChanged)
    checks = Property(dict, _get_checks, notify=checksChanged)
    warning = Property(str, _get_warning, constant=True)
    profiles = Property(list, _get_profiles, constant=True)
    isReducedMotion = Property(bool, _get_is_reduced_motion, constant=True)
    isSetupNeeded = Property(bool, _get_is_setup_needed, notify=setupNeededChanged)
    countedChecks = Property(list, _get_counted_checks, constant=True)

    @Slot()
    def vanish(self) -> None:
        self._commands.vanish()

    @Slot(str)
    def switchProfile(self, name: str) -> None:
        self._commands.switch_profile(name)

    @Slot(bool)
    def setSending(self, is_sending: bool) -> None:
        self._commands.set_sending(is_sending)

    @Slot(str)
    def openLink(self, name: str) -> None:
        link = self._obs_app_link() if name == OPEN_OBS_LINK else SETUP_LINKS.get(name)
        if link is None:
            logger.warning("no setup link named %s", name)
            return
        if not QDesktopServices.openUrl(link):
            logger.warning("macOS could not open %s", link.toString())

    def _obs_app_link(self) -> QUrl:
        installed = next((app for app in OBS_APP_CANDIDATES if app.exists()), OBS_APP_CANDIDATES[0])
        return QUrl.fromLocalFile(str(installed))

    @Slot()
    def requestCameraAccess(self) -> None:
        application = QGuiApplication.instance()
        if not isinstance(application, QGuiApplication):
            return
        application.requestPermission(QCameraPermission(), self, self._camera_answered)

    def _camera_answered(self, permission: QPermission) -> None:
        if permission.status() == Qt.PermissionStatus.Denied:
            self.openLink("cameraPrivacy")
        if self._check_scheduler is not None:
            self._check_scheduler.refresh()

    @Slot()
    def openLogFolder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._log_directory)))

    @Slot(QVideoSink)
    def attachVideoSink(self, sink: QVideoSink) -> None:
        self._video_sink = sink
