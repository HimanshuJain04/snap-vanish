import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from snap_vanish.updates import (
    Release,
    current_version,
    fetch_latest_release,
    find_newer_release,
    is_release_link,
)

logger = logging.getLogger(__name__)

CHECKING_STATUS = "Checking for updates…"
UP_TO_DATE_STATUS = "You have the latest version."
CHECK_FAILED_STATUS = "Could not check for updates right now. Check your internet connection."
UPDATE_STATUS = "snap-vanish {version} is out."


class Updates(QObject):
    """Checks GitHub for a newer release off the window thread and offers its download."""

    changed = Signal()
    _finished = Signal(object)

    def __init__(
        self,
        fetch: Callable[[], Release | None] = fetch_latest_release,
        current: str | None = None,
    ) -> None:
        super().__init__()
        self._fetch = fetch
        self._current = current if current is not None else current_version()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="update-check")
        self._is_checking = False
        self._is_dismissed = False
        self._newer: Release | None = None
        self._status = ""
        self._finished.connect(self._show_result)

    @Slot()
    def check(self) -> None:
        if self._is_checking:
            return
        self._is_checking = True
        self._status = CHECKING_STATUS
        self.changed.emit()
        self._executor.submit(self._run_check)

    @Slot()
    def openDownload(self) -> None:
        if self._newer is None or not is_release_link(self._newer.download_url):
            return
        if not QDesktopServices.openUrl(QUrl(self._newer.download_url)):
            logger.warning("macOS could not open %s", self._newer.download_url)

    @Slot()
    def dismiss(self) -> None:
        self._is_dismissed = True
        self.changed.emit()

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _run_check(self) -> None:
        try:
            release = self._fetch()
        except Exception:
            logger.exception("the update check failed")
            release = None
        self._finished.emit(release)

    @Slot(object)
    def _show_result(self, release: Release | None) -> None:
        self._is_checking = False
        self._newer = find_newer_release(self._current, release)
        self._status = self._status_for(release)
        self.changed.emit()

    def _status_for(self, release: Release | None) -> str:
        if self._newer is not None:
            return UPDATE_STATUS.format(version=self._newer.version)
        if release is None:
            return CHECK_FAILED_STATUS
        return UP_TO_DATE_STATUS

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
