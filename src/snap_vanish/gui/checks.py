import logging
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot

from snap_vanish.link_state import LinkState
from snap_vanish.setup_checks import CheckResult

logger = logging.getLogger(__name__)

CHECK_INTERVAL_MILLISECONDS = 2000
CAMERA_CHECK_NAME = "camera"
CAMERA_ALLOWED_DETAIL = "Camera access is allowed"
CAMERA_UNDECIDED_DETAIL = "Click Allow camera, then choose Allow in the macOS prompt"
CAMERA_DENIED_DETAIL = "Turn on snap-vanish in System Settings > Privacy & Security > Camera"
UNCHECKED_DETAIL = "Could not check this right now"


def grade_camera_permission(
    permission: Qt.PermissionStatus, is_camera_working: bool
) -> CheckResult:
    """OK when the camera is already working or macOS reports camera access as granted."""
    if is_camera_working or permission == Qt.PermissionStatus.Granted:
        return CheckResult(LinkState.OK, CAMERA_ALLOWED_DETAIL)
    if permission == Qt.PermissionStatus.Undetermined:
        return CheckResult(LinkState.WARNING, CAMERA_UNDECIDED_DETAIL)
    return CheckResult(LinkState.MISSING, CAMERA_DENIED_DETAIL)


def run_check(name: str, check: Callable[[], CheckResult]) -> CheckResult:
    try:
        return check()
    except Exception as error:
        logger.warning("setup check %s failed: %s", name, error)
        return CheckResult(LinkState.WARNING, UNCHECKED_DETAIL)


class CheckRunner(QObject):
    """Runs the setup checks off the window thread and reports them on it, one run at a time."""

    updated = Signal(object)
    _finished = Signal(object)
    _failed = Signal()

    def __init__(
        self,
        checks: Mapping[str, Callable[[], CheckResult]],
        camera: Callable[[], CheckResult],
    ) -> None:
        super().__init__()
        self._checks = checks
        self._camera = camera
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="setup-checks")
        self._is_running = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._finished.connect(self._publish)
        self._failed.connect(self._recover)

    @Slot()
    def refresh(self) -> None:
        if self._is_running:
            return
        self._is_running = True
        camera = run_check(CAMERA_CHECK_NAME, self._camera)
        self._executor.submit(self._run_all, camera)

    def start(self, interval_milliseconds: int = CHECK_INTERVAL_MILLISECONDS) -> None:
        self.refresh()
        self._timer.start(interval_milliseconds)

    def stop(self) -> None:
        self._timer.stop()

    def shutdown(self) -> None:
        self._timer.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _run_all(self, camera: CheckResult) -> None:
        try:
            results = {name: run_check(name, check) for name, check in self._checks.items()}
        except Exception:
            logger.exception("setup checks failed")
            self._failed.emit()
            return
        results[CAMERA_CHECK_NAME] = camera
        self._finished.emit(results)

    @Slot()
    def _recover(self) -> None:
        self._is_running = False

    @Slot(object)
    def _publish(self, results: dict[str, CheckResult]) -> None:
        self._is_running = False
        self.updated.emit(results)
