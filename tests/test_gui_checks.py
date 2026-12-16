import threading
import time
from collections.abc import Callable, ItemsView, Iterator, Mapping

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

from snap_vanish.gui.checks import (
    CAMERA_DENIED_DETAIL,
    CAMERA_UNDECIDED_DETAIL,
    CheckRunner,
    grade_camera_permission,
)
from snap_vanish.link_state import LinkState
from snap_vanish.setup_checks import CheckResult

WAIT_SECONDS = 2.0
SETTLE_SECONDS = 0.2


def wait_for(application: QGuiApplication, condition: Callable[[], object]) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while not condition() and time.monotonic() < deadline:
        application.processEvents()


def ok(detail: str) -> CheckResult:
    return CheckResult(LinkState.OK, detail)


def test_refresh_delivers_every_result_on_the_window_thread(
    qt_application: QGuiApplication,
) -> None:
    check_threads: list[int] = []

    def obs() -> CheckResult:
        check_threads.append(threading.get_ident())
        return ok("OBS 33.0.3")

    runner = CheckRunner(
        {"obs": obs, "extension": lambda: ok("on")}, camera=lambda: ok("Camera is working")
    )
    results: list[dict[str, CheckResult]] = []
    receiving_threads: list[int] = []

    def record(checks: dict[str, CheckResult]) -> None:
        results.append(checks)
        receiving_threads.append(threading.get_ident())

    runner.updated.connect(record)

    runner.refresh()
    wait_for(qt_application, lambda: results)

    assert set(results[0]) == {"obs", "extension", "camera"}
    assert check_threads != [threading.get_ident()]
    assert receiving_threads == [threading.get_ident()]
    runner.shutdown()


def test_refresh_while_one_is_running_is_skipped(qt_application: QGuiApplication) -> None:
    release = threading.Event()
    calls: list[int] = []

    def slow() -> CheckResult:
        calls.append(1)
        release.wait(WAIT_SECONDS)
        return ok("done")

    runner = CheckRunner({"obs": slow}, camera=lambda: ok("Camera is working"))
    runner.refresh()
    runner.refresh()
    release.set()
    results: list[dict[str, CheckResult]] = []
    runner.updated.connect(results.append)
    wait_for(qt_application, lambda: results)

    assert calls == [1]
    runner.shutdown()


def test_a_check_that_raises_is_reported_not_fatal(qt_application: QGuiApplication) -> None:
    def broken() -> CheckResult:
        raise OSError("no such tool")

    runner = CheckRunner({"obs": broken}, camera=lambda: ok("Camera is working"))
    results: list[dict[str, CheckResult]] = []
    runner.updated.connect(results.append)

    runner.refresh()
    wait_for(qt_application, lambda: results)

    assert results[0]["obs"].state is LinkState.WARNING
    assert "Could not check" in results[0]["obs"].detail
    runner.shutdown()


def test_timer_refreshes_until_stopped(qt_application: QGuiApplication) -> None:
    runner = CheckRunner({"obs": lambda: ok("on")}, camera=lambda: ok("Camera is working"))
    results: list[dict[str, CheckResult]] = []
    runner.updated.connect(results.append)

    runner.start(interval_milliseconds=50)
    wait_for(qt_application, lambda: len(results) >= 2)
    runner.stop()
    count = len(results)
    deadline = time.monotonic() + 0.3
    while time.monotonic() < deadline:
        qt_application.processEvents()

    assert count >= 2
    assert len(results) <= count + 1
    runner.shutdown()


@pytest.mark.parametrize(
    ("permission", "is_camera_working", "state", "detail"),
    [
        (Qt.PermissionStatus.Granted, False, LinkState.OK, "Camera access is allowed"),
        (Qt.PermissionStatus.Undetermined, False, LinkState.WARNING, CAMERA_UNDECIDED_DETAIL),
        (Qt.PermissionStatus.Denied, False, LinkState.MISSING, CAMERA_DENIED_DETAIL),
        (Qt.PermissionStatus.Denied, True, LinkState.OK, "Camera access is allowed"),
    ],
)
def test_camera_permission_grades(
    permission: Qt.PermissionStatus, is_camera_working: bool, state: LinkState, detail: str
) -> None:
    result = grade_camera_permission(permission, is_camera_working)

    assert result == CheckResult(state, detail)


def test_shutdown_does_not_wait_for_a_slow_check(qt_application: QGuiApplication) -> None:
    release = threading.Event()

    def slow() -> CheckResult:
        release.wait(WAIT_SECONDS)
        return ok("done")

    runner = CheckRunner({"obs": slow}, camera=lambda: ok("Camera is working"))
    runner.refresh()
    started = time.monotonic()

    runner.shutdown()
    elapsed = time.monotonic() - started
    release.set()

    assert elapsed < WAIT_SECONDS / 4


class ChecksThatFailOnce(Mapping[str, Callable[[], CheckResult]]):
    def __init__(self) -> None:
        self.checks: dict[str, Callable[[], CheckResult]] = {"obs": lambda: ok("on")}
        self.has_failed = False

    def __getitem__(self, name: str) -> Callable[[], CheckResult]:
        return self.checks[name]

    def __iter__(self) -> Iterator[str]:
        return iter(self.checks)

    def __len__(self) -> int:
        return len(self.checks)

    def items(self) -> ItemsView[str, Callable[[], CheckResult]]:
        if not self.has_failed:
            self.has_failed = True
            raise RuntimeError("cannot list checks")
        return self.checks.items()


def test_a_failed_run_is_logged_and_does_not_stop_later_runs(
    qt_application: QGuiApplication, caplog: pytest.LogCaptureFixture
) -> None:
    runner = CheckRunner(ChecksThatFailOnce(), camera=lambda: ok("Camera is working"))
    runner.refresh()
    wait_for(qt_application, lambda: "setup checks failed" in caplog.text)
    settle_deadline = time.monotonic() + SETTLE_SECONDS
    while time.monotonic() < settle_deadline:
        qt_application.processEvents()
    results: list[dict[str, CheckResult]] = []
    runner.updated.connect(results.append)

    runner.refresh()
    wait_for(qt_application, lambda: results)

    assert "setup checks failed" in caplog.text
    assert results
    runner.shutdown()
