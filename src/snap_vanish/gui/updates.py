import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from snap_vanish.updates import (
    CheckProblem,
    Release,
    UpdateCheckResult,
    current_version,
    fetch_latest_release,
    find_newer_release,
    is_release_link,
    parse_version,
)

logger = logging.getLogger(__name__)

CHECKING_STATUS = "Checking for updates…"
UP_TO_DATE_STATUS = "You have the latest version."
UPDATE_STATUS = "snap-vanish {version} is out."
NETWORK_PROBLEM_STATUS = "Could not reach GitHub. Check your internet connection and try again."
SERVICE_PROBLEM_STATUS = "GitHub is not answering update checks right now. Try again later."
UNREADABLE_RELEASE_STATUS = (
    "The latest release has a version this app cannot read. Check the releases page by hand."
)
UNKNOWN_VERSION_STATUS = "This copy does not know its own version, so it cannot check for updates."
OPEN_FAILED_STATUS = "macOS could not open the download. Open {url} in your browser instead."
PROBLEM_STATUSES = {
    CheckProblem.NETWORK: NETWORK_PROBLEM_STATUS,
    CheckProblem.SERVICE: SERVICE_PROBLEM_STATUS,
    CheckProblem.UNREADABLE: UNREADABLE_RELEASE_STATUS,
}


class Updates(QObject):
    """Checks GitHub for a newer release off the window thread and offers its download."""

    changed = Signal()
    _finished = Signal(object)

    def __init__(
        self,
        fetch: Callable[[], UpdateCheckResult] = fetch_latest_release,
        current: str | None = None,
    ) -> None:
        super().__init__()
        self._fetch = fetch
        self._current = current if current is not None else current_version()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="update-check")
        self._is_checking = False
        self._is_shut_down = False
        self._is_dismissed = False
        self._newer: Release | None = None
        self._status = ""
        self._finished.connect(self._show_result)

    @Slot()
    def check(self) -> None:
        if self._is_checking or self._is_shut_down:
            return
        if parse_version(self._current) is None:
            logger.warning("cannot check for updates: running version %r is unknown", self._current)
            self._status = UNKNOWN_VERSION_STATUS
            self.changed.emit()
            return
        self._is_checking = True
        self._status = CHECKING_STATUS
        self.changed.emit()
        self._executor.submit(self._run_check)

    @Slot()
    def openDownload(self) -> None:
        if self._newer is None:
            return
        if not is_release_link(self._newer.download_url):
            logger.warning(
                "refusing to open %s: not a snap-vanish release link", self._newer.download_url
            )
            return
        if not QDesktopServices.openUrl(QUrl(self._newer.download_url)):
            logger.warning("macOS could not open %s", self._newer.download_url)
            self._status = OPEN_FAILED_STATUS.format(url=self._newer.page_url)
            self.changed.emit()

    @Slot()
    def dismiss(self) -> None:
        self._is_dismissed = True
        self.changed.emit()

    def shutdown(self) -> None:
        self._is_shut_down = True
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _run_check(self) -> None:
        try:
            result = self._fetch()
        except Exception:
            logger.exception("the update check failed")
            result = UpdateCheckResult(None, CheckProblem.UNREADABLE)
        self._finished.emit(result)

    @Slot(object)
    def _show_result(self, result: UpdateCheckResult) -> None:
        self._is_checking = False
        if result.problem is not None:
            self._status = PROBLEM_STATUSES[result.problem]
            self.changed.emit()
            return
        newer = find_newer_release(self._current, result.release)
        is_new_offer = newer is not None and (
            self._newer is None or newer.version != self._newer.version
        )
        if is_new_offer:
            self._is_dismissed = False
        self._newer = newer
        if self._newer is not None:
            self._status = UPDATE_STATUS.format(version=self._newer.version)
        else:
            self._status = UP_TO_DATE_STATUS
        self.changed.emit()

    def _get_current_version(self) -> str:
        return self._current

    def _get_new_version(self) -> str:
        return self._newer.version if self._newer is not None else ""

    def _get_is_update_shown(self) -> bool:
        return self._newer is not None and not self._is_dismissed

    def _get_status(self) -> str:
        return self._status

    def _get_is_checking(self) -> bool:
        return self._is_checking

    currentVersion = Property(str, _get_current_version, constant=True)
    newVersion = Property(str, _get_new_version, notify=changed)
    isUpdateShown = Property(bool, _get_is_update_shown, notify=changed)
    status = Property(str, _get_status, notify=changed)
    isChecking = Property(bool, _get_is_checking, notify=changed)
