import plistlib
from pathlib import Path

import pytest

from snap_vanish.link_state import LinkState
from snap_vanish.setup_checks import (
    check_obs_installed,
    check_obs_running,
    check_virtual_camera_extension,
    parse_extension_state,
    run_command,
)

ACTIVE_EXTENSION = (
    "*\t*\t2MMRE5MTB8\tcom.obsproject.obs-studio.mac-camera-extension "
    "(33.0.3/44970766363)\tOBS Virtual Camera\t[activated enabled]"
)
WAITING_EXTENSION = ACTIVE_EXTENSION.replace("[activated enabled]", "[activated waiting for user]")
LISTING_HEADER = (
    "1 extension(s)\n--- com.apple.system_extension.cmio\n"
    "enabled\tactive\tteamID\tbundleID (version)\tname\t[state]\n"
)


def make_app(directory: Path, bundle_id: str, version: str) -> Path:
    app = directory / "OBS.app"
    contents = app / "Contents"
    contents.mkdir(parents=True)
    with (contents / "Info.plist").open("wb") as file:
        plistlib.dump(
            {"CFBundleIdentifier": bundle_id, "CFBundleShortVersionString": version}, file
        )
    return app


def test_obs_33_installed_is_ok(tmp_path: Path) -> None:
    app = make_app(tmp_path, "com.obsproject.obs-studio", "33.0.3")

    result = check_obs_installed([app])

    assert result.state is LinkState.OK
    assert result.detail == "OBS 33.0.3"


def test_obs_29_is_too_old(tmp_path: Path) -> None:
    app = make_app(tmp_path, "com.obsproject.obs-studio", "29.1")

    result = check_obs_installed([app])

    assert result.state is LinkState.WARNING
    assert result.detail == "OBS 29.1 is too old, install 30 or newer"


def test_no_obs_is_missing(tmp_path: Path) -> None:
    result = check_obs_installed([tmp_path / "OBS.app"])

    assert result.state is LinkState.MISSING
    assert result.detail == "OBS is not installed"


def test_other_app_named_obs_is_missing(tmp_path: Path) -> None:
    app = make_app(tmp_path, "com.example.not-obs", "33.0.0")

    assert check_obs_installed([app]).state is LinkState.MISSING


def test_unreadable_version_is_a_warning(tmp_path: Path) -> None:
    app = make_app(tmp_path, "com.obsproject.obs-studio", "beta")

    assert check_obs_installed([app]).state is LinkState.WARNING


def test_corrupt_plist_is_missing(tmp_path: Path) -> None:
    contents = tmp_path / "OBS.app" / "Contents"
    contents.mkdir(parents=True)
    (contents / "Info.plist").write_bytes(b"not a plist")

    assert check_obs_installed([tmp_path / "OBS.app"]).state is LinkState.MISSING


def test_second_candidate_is_found(tmp_path: Path) -> None:
    app = make_app(tmp_path, "com.obsproject.obs-studio", "30.0")

    assert check_obs_installed([tmp_path / "missing.app", app]).state is LinkState.OK


def test_activated_enabled_extension_is_ok() -> None:
    result = parse_extension_state(LISTING_HEADER + ACTIVE_EXTENSION)

    assert result.state is LinkState.OK


def test_waiting_for_user_extension_is_warning() -> None:
    result = parse_extension_state(LISTING_HEADER + WAITING_EXTENSION)

    assert result.state is LinkState.WARNING
    assert "activated waiting for user" in result.detail


def test_enabled_line_wins_over_stale_lines() -> None:
    stale = ACTIVE_EXTENSION.replace("[activated enabled]", "[terminated waiting to uninstall]")

    result = parse_extension_state(f"{LISTING_HEADER}{stale}\n{ACTIVE_EXTENSION}")

    assert result.state is LinkState.OK


def test_no_extension_is_missing() -> None:
    assert parse_extension_state(LISTING_HEADER).state is LinkState.MISSING


def test_extension_check_runs_systemextensionsctl() -> None:
    commands: list[list[str]] = []

    def run(arguments: list[str]) -> str:
        commands.append(arguments)
        return ACTIVE_EXTENSION

    assert check_virtual_camera_extension(run).state is LinkState.OK
    assert commands == [["systemextensionsctl", "list"]]


def test_obs_running_is_warning() -> None:
    result = check_obs_running(lambda arguments: "4242\n")

    assert result.state is LinkState.WARNING
    assert "Quit it" in result.detail


def test_obs_not_running_is_ok() -> None:
    assert check_obs_running(lambda arguments: "").state is LinkState.OK


def test_command_failure_reads_as_empty(caplog: pytest.LogCaptureFixture) -> None:
    assert run_command(["/nonexistent/command"]) == ""
    assert "could not run" in caplog.text


def test_command_output_is_returned() -> None:
    assert run_command(["/bin/echo", "hello"]) == "hello\n"
