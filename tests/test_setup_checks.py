import plistlib
import subprocess
from pathlib import Path

import pytest

from snap_vanish.link_state import LinkState
from snap_vanish.setup_checks import (
    MINIMUM_OBS_MAJOR_VERSION,
    OBS_BUNDLE_ID,
    OBS_EXTENSION_ID,
    OBS_PROCESS_PATTERN,
    OBS_UNREADABLE_DETAIL,
    PGREP_NO_MATCH_EXIT,
    SUCCESS_EXIT,
    CheckResult,
    CommandResult,
    check_obs_installed,
    check_obs_running,
    check_virtual_camera_extension,
    is_reduce_motion_on,
    parse_extension_state,
    run_command,
)

ACTIVE_EXTENSION = (
    f"*\t*\t2MMRE5MTB8\t{OBS_EXTENSION_ID} (33.0.3/44970766363)\tOBS Virtual Camera"
    "\t[activated enabled]"
)
LISTING_HEADER = (
    "1 extension(s)\n--- com.apple.system_extension.cmio\n"
    "enabled\tactive\tteamID\tbundleID (version)\tname\t[state]\n"
)
ERROR_EXIT = 2


def extension_line(state: str) -> str:
    return ACTIVE_EXTENSION.replace("[activated enabled]", f"[{state}]")


def make_app(directory: Path, version: str, bundle_id: str = OBS_BUNDLE_ID) -> Path:
    app = directory / "OBS.app"
    contents = app / "Contents"
    contents.mkdir(parents=True)
    with (contents / "Info.plist").open("wb") as file:
        plistlib.dump(
            {"CFBundleIdentifier": bundle_id, "CFBundleShortVersionString": version}, file
        )
    return app


def make_raw_app(directory: Path, plist: bytes) -> Path:
    contents = directory / "OBS.app" / "Contents"
    contents.mkdir(parents=True)
    (contents / "Info.plist").write_bytes(plist)
    return directory / "OBS.app"


@pytest.mark.parametrize("version", ["33.0.3", "30.0.0-beta1", "31.1.1 (arm64)", "30"])
def test_supported_obs_is_ok(tmp_path: Path, version: str) -> None:
    result = check_obs_installed([make_app(tmp_path, version)])

    assert result.state is LinkState.OK
    assert result.detail == f"OBS {version}"


def test_obs_29_is_too_old(tmp_path: Path) -> None:
    result = check_obs_installed([make_app(tmp_path, "29.1")])

    assert result.state is LinkState.WARNING
    assert result.detail == f"OBS 29.1 is too old, install {MINIMUM_OBS_MAJOR_VERSION} or newer"


@pytest.mark.parametrize("version", ["beta", "", "²"])
def test_unreadable_version_says_so(tmp_path: Path, version: str) -> None:
    result = check_obs_installed([make_app(tmp_path, version)])

    assert result.state is LinkState.WARNING
    assert "Could not read the OBS version" in result.detail


def test_no_obs_is_missing(tmp_path: Path) -> None:
    result = check_obs_installed([tmp_path / "OBS.app"])

    assert result.state is LinkState.MISSING
    assert result.detail == "OBS is not installed"


def test_other_app_named_obs_is_missing(tmp_path: Path) -> None:
    app = make_app(tmp_path, "33.0.0", bundle_id="com.example.not-obs")

    assert check_obs_installed([app]).state is LinkState.MISSING


@pytest.mark.parametrize(
    "plist",
    [
        b"not a plist",
        b'<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundle',
        plistlib.dumps(["an", "array"]),
        b'<?xml version="1.0"?><plist version="1.0"><integer>zz</integer></plist>',
        b'<?xml version="1.0" encoding="UTF-8S"?><plist version="1.0"><dict/></plist>',
    ],
)
def test_damaged_plist_reports_instead_of_raising(tmp_path: Path, plist: bytes) -> None:
    app = make_raw_app(tmp_path, plist)

    result = check_obs_installed([app])

    assert result == CheckResult(LinkState.WARNING, OBS_UNREADABLE_DETAIL.format(app=app))


def test_huge_version_number_is_unreadable(tmp_path: Path) -> None:
    result = check_obs_installed([make_app(tmp_path, "9" * 5000 + ".0")])

    assert "Could not read the OBS version" in result.detail


def test_unreadable_plist_reports_instead_of_raising(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = make_app(tmp_path, "33.0.3")

    def refuse(self: Path, mode: str = "r") -> None:
        raise PermissionError("not allowed")

    monkeypatch.setattr(Path, "open", refuse)

    result = check_obs_installed([app])

    assert result == CheckResult(LinkState.WARNING, OBS_UNREADABLE_DETAIL.format(app=app))


def test_supported_copy_beats_an_old_one(tmp_path: Path) -> None:
    old = make_app(tmp_path / "system", "29.1")
    new = make_app(tmp_path / "user", "31.0")

    assert check_obs_installed([old, new]).detail == "OBS 31.0"


def test_activated_enabled_extension_is_ok() -> None:
    assert parse_extension_state(LISTING_HEADER + ACTIVE_EXTENSION).state is LinkState.OK


def test_waiting_for_user_asks_for_approval() -> None:
    result = parse_extension_state(LISTING_HEADER + extension_line("activated waiting for user"))

    assert result.state is LinkState.WARNING
    assert "System Settings" in result.detail


def test_disabled_extension_asks_to_turn_it_on() -> None:
    result = parse_extension_state(LISTING_HEADER + extension_line("activated disabled"))

    assert result.state is LinkState.WARNING
    assert "Turn on" in result.detail


def test_terminated_extension_is_missing() -> None:
    result = parse_extension_state(
        LISTING_HEADER + extension_line("terminated waiting to uninstall on reboot")
    )

    assert result.state is LinkState.MISSING


def test_unknown_state_is_a_warning_naming_it() -> None:
    result = parse_extension_state(LISTING_HEADER + extension_line("activated mystery"))

    assert result.state is LinkState.WARNING
    assert "activated mystery" in result.detail


def test_most_useful_state_wins_over_listing_order() -> None:
    listing = "\n".join(
        [
            LISTING_HEADER,
            extension_line("terminated waiting to uninstall on reboot"),
            extension_line("activated waiting for user"),
        ]
    )

    assert "System Settings" in parse_extension_state(listing).detail


def test_enabled_line_wins_over_stale_lines() -> None:
    listing = "\n".join(
        [LISTING_HEADER, extension_line("terminated waiting to uninstall"), ACTIVE_EXTENSION]
    )

    assert parse_extension_state(listing).state is LinkState.OK


def test_no_extension_is_missing() -> None:
    assert parse_extension_state(LISTING_HEADER).state is LinkState.MISSING


def test_extension_check_runs_systemextensionsctl() -> None:
    commands: list[list[str]] = []

    def run(arguments: list[str]) -> CommandResult:
        commands.append(arguments)
        return CommandResult(ACTIVE_EXTENSION, SUCCESS_EXIT)

    assert check_virtual_camera_extension(run).state is LinkState.OK
    assert commands == [["systemextensionsctl", "list"]]


@pytest.mark.parametrize("result", [None, CommandResult("", ERROR_EXIT)])
def test_extension_check_that_cannot_run_says_so(result: CommandResult | None) -> None:
    checked = check_virtual_camera_extension(lambda arguments: result)

    assert checked.state is LinkState.WARNING
    assert "Could not check" in checked.detail


def test_obs_running_is_warning() -> None:
    commands: list[list[str]] = []

    def run(arguments: list[str]) -> CommandResult:
        commands.append(arguments)
        return CommandResult("4242\n", SUCCESS_EXIT)

    result = check_obs_running(run)

    assert result.state is LinkState.WARNING
    assert "Quit it" in result.detail
    assert commands == [["pgrep", "-f", OBS_PROCESS_PATTERN]]


def test_obs_not_running_is_ok() -> None:
    result = check_obs_running(lambda arguments: CommandResult("", PGREP_NO_MATCH_EXIT))

    assert result.state is LinkState.OK


@pytest.mark.parametrize("result", [None, CommandResult("", ERROR_EXIT)])
def test_running_check_that_cannot_run_says_so(result: CommandResult | None) -> None:
    checked = check_obs_running(lambda arguments: result)

    assert checked.state is LinkState.WARNING
    assert "Could not check" in checked.detail


def test_command_that_cannot_start_is_none() -> None:
    assert run_command(["/nonexistent/command"]) is None


def test_command_that_times_out_is_none(monkeypatch: pytest.MonkeyPatch) -> None:
    def time_out(*arguments: object, **options: object) -> None:
        raise subprocess.TimeoutExpired("pgrep", 5)

    monkeypatch.setattr("snap_vanish.setup_checks.subprocess.run", time_out)

    assert run_command(["pgrep"]) is None


def test_command_output_and_exit_code_are_returned() -> None:
    assert run_command(["/bin/echo", "hello"]) == CommandResult("hello\n", SUCCESS_EXIT)
    assert run_command(["/usr/bin/false"]) == CommandResult("", PGREP_NO_MATCH_EXIT)


@pytest.mark.parametrize(
    ("result", "is_reduced"),
    [
        (CommandResult("1\n", SUCCESS_EXIT), True),
        (CommandResult("0\n", SUCCESS_EXIT), False),
        (CommandResult("", ERROR_EXIT), False),
        (None, False),
    ],
)
def test_reduce_motion_follows_macos(result: CommandResult | None, is_reduced: bool) -> None:
    commands: list[list[str]] = []

    def run(arguments: list[str]) -> CommandResult | None:
        commands.append(arguments)
        return result

    assert is_reduce_motion_on(run) is is_reduced
    assert commands == [["defaults", "read", "com.apple.universalaccess", "reduceMotion"]]
