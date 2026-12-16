import logging
import plistlib
import re
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from snap_vanish.link_state import LinkState

logger = logging.getLogger(__name__)

OBS_BUNDLE_ID = "com.obsproject.obs-studio"
OBS_EXTENSION_ID = "com.obsproject.obs-studio.mac-camera-extension"
MINIMUM_OBS_MAJOR_VERSION = 30
OBS_APP_CANDIDATES = (Path("/Applications/OBS.app"), Path.home() / "Applications" / "OBS.app")
OBS_PROCESS_PATTERN = "OBS.app/Contents/MacOS/"
MAJOR_VERSION_PATTERN = re.compile(r"^([0-9]{1,9})(?:\.|\s|-|$)")
EXTENSION_STATE_PATTERN = re.compile(r"\[([^\]]+)\]\s*$")
COMMAND_TIMEOUT_SECONDS = 5
PGREP_MATCH_EXIT = 0
PGREP_NO_MATCH_EXIT = 1
SUCCESS_EXIT = 0

OBS_FOUND_DETAIL = "OBS {version}"
OBS_MISSING_DETAIL = "OBS is not installed"
OBS_TOO_OLD_DETAIL = "OBS {version} is too old, install {minimum} or newer"
OBS_UNKNOWN_VERSION_DETAIL = (
    "Could not read the OBS version ({version}), install {minimum} or newer"
)
OBS_UNREADABLE_DETAIL = "Found OBS at {app} but could not read its Info.plist"
EXTENSION_OK_DETAIL = "OBS Virtual Camera is turned on"
EXTENSION_APPROVAL_DETAIL = (
    "Approve OBS Virtual Camera in System Settings > General > Login Items & Extensions"
)
EXTENSION_DISABLED_DETAIL = (
    "Turn on OBS Virtual Camera in System Settings > General > Login Items & Extensions"
)
EXTENSION_REMOVED_DETAIL = "OBS Virtual Camera was removed. Open OBS and start Virtual Camera once"
EXTENSION_UNKNOWN_DETAIL = "OBS Virtual Camera is {state}"
EXTENSION_MISSING_DETAIL = "OBS Virtual Camera is not turned on yet"
EXTENSION_UNCHECKED_DETAIL = "Could not check whether OBS Virtual Camera is turned on"
OBS_RUNNING_DETAIL = "OBS is open. Quit it so snap-vanish can use the virtual camera"
OBS_CLOSED_DETAIL = "OBS is closed"
OBS_RUNNING_UNCHECKED_DETAIL = "Could not check whether OBS is open"

ENABLED_STATE = "activated enabled"
REMOVED_STATE_PREFIX = "terminated"
KNOWN_EXTENSION_STATES = {
    ENABLED_STATE: (LinkState.OK, EXTENSION_OK_DETAIL),
    "activated waiting for user": (LinkState.WARNING, EXTENSION_APPROVAL_DETAIL),
    "activated disabled": (LinkState.WARNING, EXTENSION_DISABLED_DETAIL),
}
STATE_PRIORITY = (LinkState.OK, LinkState.WARNING, LinkState.MISSING)


@dataclass(frozen=True)
class CheckResult:
    state: LinkState
    detail: str


@dataclass(frozen=True)
class CommandResult:
    stdout: str
    exit_code: int


def run_command(arguments: list[str]) -> CommandResult | None:
    """The command's output and exit code, or None when it cannot start or times out."""
    try:
        completed = subprocess.run(
            arguments,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        logger.debug("could not run %s: %s", arguments[0], error)
        return None
    return CommandResult(completed.stdout, completed.returncode)


def check_obs_installed(candidates: Sequence[Path] = OBS_APP_CANDIDATES) -> CheckResult:
    """The best OBS among `candidates`, so a supported copy wins over an old one."""
    found = [result for app in candidates if (result := inspect_obs_app(app)) is not None]
    return best(found) if found else CheckResult(LinkState.MISSING, OBS_MISSING_DETAIL)


def inspect_obs_app(app: Path) -> CheckResult | None:
    """None when `app` is absent or is not OBS."""
    try:
        with (app / "Contents" / "Info.plist").open("rb") as file:
            info = plistlib.load(file)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except Exception as error:
        logger.debug("could not read %s: %s", app, error)
        return CheckResult(LinkState.WARNING, OBS_UNREADABLE_DETAIL.format(app=app))
    if not isinstance(info, dict):
        logger.debug("could not read %s: Info.plist is not a dictionary", app)
        return CheckResult(LinkState.WARNING, OBS_UNREADABLE_DETAIL.format(app=app))
    if info.get("CFBundleIdentifier") != OBS_BUNDLE_ID:
        return None
    return grade_obs_version(str(info.get("CFBundleShortVersionString", "")))


def grade_obs_version(version: str) -> CheckResult:
    match = MAJOR_VERSION_PATTERN.match(version)
    if match is None:
        detail = OBS_UNKNOWN_VERSION_DETAIL.format(
            version=version or "none", minimum=MINIMUM_OBS_MAJOR_VERSION
        )
        return CheckResult(LinkState.WARNING, detail)
    if int(match.group(1)) < MINIMUM_OBS_MAJOR_VERSION:
        detail = OBS_TOO_OLD_DETAIL.format(version=version, minimum=MINIMUM_OBS_MAJOR_VERSION)
        return CheckResult(LinkState.WARNING, detail)
    return CheckResult(LinkState.OK, OBS_FOUND_DETAIL.format(version=version))


def parse_extension_state(listing: str) -> CheckResult:
    """Grade `systemextensionsctl list` output for the OBS camera extension."""
    results = [
        grade_extension_state(match.group(1))
        for line in listing.splitlines()
        if OBS_EXTENSION_ID in line and (match := EXTENSION_STATE_PATTERN.search(line))
    ]
    return best(results) if results else CheckResult(LinkState.MISSING, EXTENSION_MISSING_DETAIL)


def grade_extension_state(state: str) -> CheckResult:
    if state in KNOWN_EXTENSION_STATES:
        link_state, detail = KNOWN_EXTENSION_STATES[state]
        return CheckResult(link_state, detail)
    if state.startswith(REMOVED_STATE_PREFIX):
        return CheckResult(LinkState.MISSING, EXTENSION_REMOVED_DETAIL)
    return CheckResult(LinkState.WARNING, EXTENSION_UNKNOWN_DETAIL.format(state=state))


def best(results: Sequence[CheckResult]) -> CheckResult:
    return min(results, key=lambda result: STATE_PRIORITY.index(result.state))


def check_virtual_camera_extension(
    run: Callable[[list[str]], CommandResult | None] = run_command,
) -> CheckResult:
    result = run(["systemextensionsctl", "list"])
    if result is None or result.exit_code != SUCCESS_EXIT:
        return CheckResult(LinkState.WARNING, EXTENSION_UNCHECKED_DETAIL)
    return parse_extension_state(result.stdout)


def is_reduce_motion_on(run: Callable[[list[str]], CommandResult | None] = run_command) -> bool:
    """macOS's Accessibility > Display > Reduce motion setting; False when it cannot be read."""
    result = run(["defaults", "read", "com.apple.universalaccess", "reduceMotion"])
    return result is not None and result.exit_code == SUCCESS_EXIT and result.stdout.strip() == "1"


def check_obs_running(
    run: Callable[[list[str]], CommandResult | None] = run_command,
) -> CheckResult:
    result = run(["pgrep", "-f", OBS_PROCESS_PATTERN])
    if result is None or result.exit_code not in (PGREP_MATCH_EXIT, PGREP_NO_MATCH_EXIT):
        return CheckResult(LinkState.WARNING, OBS_RUNNING_UNCHECKED_DETAIL)
    if result.exit_code == PGREP_MATCH_EXIT:
        return CheckResult(LinkState.WARNING, OBS_RUNNING_DETAIL)
    return CheckResult(LinkState.OK, OBS_CLOSED_DETAIL)
