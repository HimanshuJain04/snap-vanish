import threading
import time
from collections.abc import Callable

import pytest
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication

from snap_vanish.gui.updates import (
    NETWORK_PROBLEM_STATUS,
    SERVICE_PROBLEM_STATUS,
    UNKNOWN_VERSION_STATUS,
    UNREADABLE_RELEASE_STATUS,
    UP_TO_DATE_STATUS,
    Updates,
)
from snap_vanish.updates import CheckProblem, Release, UpdateCheckResult

WAIT_SECONDS = 2.0
DMG_URL = "https://github.com/HimanshuJain04/snap-vanish/releases/download/v0.3.0/snap-vanish.dmg"
PAGE_URL = "https://github.com/HimanshuJain04/snap-vanish/releases/tag/v0.3.0"
NEWER = Release(version="0.3.0", page_url=PAGE_URL, download_url=DMG_URL)
FOUND = UpdateCheckResult(release=NEWER, problem=None)


def failed(problem: CheckProblem) -> UpdateCheckResult:
    return UpdateCheckResult(release=None, problem=problem)


def wait_until(application: QGuiApplication, condition: Callable[[], object]) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while not condition() and time.monotonic() < deadline:
        application.processEvents()


def checked(application: QGuiApplication, updates: Updates) -> Updates:
    updates.check()
    wait_until(application, lambda: not updates.property("isChecking"))
    return updates


def test_a_newer_release_shows_its_version(qt_application: QGuiApplication) -> None:
    updates = checked(qt_application, Updates(fetch=lambda: FOUND, current="0.2.0"))

    assert updates.property("newVersion") == "0.3.0"
    assert updates.property("isUpdateShown") is True
    assert "0.3.0" in updates.property("status")
    updates.shutdown()


def test_the_latest_version_shows_no_banner(qt_application: QGuiApplication) -> None:
    updates = checked(qt_application, Updates(fetch=lambda: FOUND, current="0.3.0"))

    assert updates.property("isUpdateShown") is False
    assert updates.property("status") == UP_TO_DATE_STATUS
    updates.shutdown()


@pytest.mark.parametrize(
    ("problem", "status"),
    [
        (CheckProblem.NETWORK, NETWORK_PROBLEM_STATUS),
        (CheckProblem.SERVICE, SERVICE_PROBLEM_STATUS),
        (CheckProblem.UNREADABLE, UNREADABLE_RELEASE_STATUS),
    ],
)
def test_a_failed_check_explains_itself_and_shows_no_banner(
    qt_application: QGuiApplication, problem: CheckProblem, status: str
) -> None:
    updates = checked(qt_application, Updates(fetch=lambda: failed(problem), current="0.2.0"))

    assert updates.property("isUpdateShown") is False
    assert updates.property("status") == status
    updates.shutdown()


def test_a_failed_recheck_keeps_the_update_already_found(
    qt_application: QGuiApplication,
) -> None:
    results = [FOUND, failed(CheckProblem.NETWORK)]
    updates = Updates(fetch=lambda: results.pop(0), current="0.2.0")
    checked(qt_application, updates)

    checked(qt_application, updates)

    assert updates.property("isUpdateShown") is True
    assert updates.property("newVersion") == "0.3.0"
    assert updates.property("status") == NETWORK_PROBLEM_STATUS
    updates.shutdown()


def test_an_unknown_running_version_says_so(
    qt_application: QGuiApplication, caplog: pytest.LogCaptureFixture
) -> None:
    updates = checked(qt_application, Updates(fetch=lambda: FOUND, current="unknown"))

    assert updates.property("isUpdateShown") is False
    assert updates.property("status") == UNKNOWN_VERSION_STATUS
    updates.shutdown()


def test_the_check_runs_off_the_window_thread(qt_application: QGuiApplication) -> None:
    fetch_threads: list[int] = []

    def fetch() -> UpdateCheckResult:
        fetch_threads.append(threading.get_ident())
        return FOUND

    updates = checked(qt_application, Updates(fetch=fetch, current="0.2.0"))

    assert fetch_threads and fetch_threads[0] != threading.get_ident()
    updates.shutdown()


def test_dismiss_hides_the_banner(qt_application: QGuiApplication) -> None:
    updates = checked(qt_application, Updates(fetch=lambda: FOUND, current="0.2.0"))

    updates.dismiss()

    assert updates.property("isUpdateShown") is False
    updates.shutdown()


def test_open_download_opens_the_dmg(
    qt_application: QGuiApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []

    def record(url: QUrl) -> bool:
        opened.append(url.toString())
        return True

    monkeypatch.setattr("snap_vanish.gui.updates.QDesktopServices.openUrl", record)
    updates = checked(qt_application, Updates(fetch=lambda: FOUND, current="0.2.0"))

    updates.openDownload()

    assert opened == [DMG_URL]
    updates.shutdown()


def test_current_version_reaches_qml(qt_application: QGuiApplication) -> None:
    updates = Updates(fetch=lambda: FOUND, current="0.2.0")

    assert updates.property("currentVersion") == "0.2.0"
    updates.shutdown()
