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
EXTENSION_ENABLED_STATE = "activated enabled"
EXTENSION_STATE_PATTERN = re.compile(r"\[([^\]]+)\]\s*$")
COMMAND_TIMEOUT_SECONDS = 5

OBS_MISSING_DETAIL = "OBS is not installed"
OBS_TOO_OLD_DETAIL = "OBS {version} is too old, install 30 or newer"
EXTENSION_OK_DETAIL = "OBS Virtual Camera is turned on"
EXTENSION_PENDING_DETAIL = "OBS Virtual Camera is {state}"
EXTENSION_MISSING_DETAIL = "OBS Virtual Camera is not turned on yet"
OBS_RUNNING_DETAIL = "OBS is open. Quit it so snap-vanish can use the virtual camera"
OBS_CLOSED_DETAIL = "OBS is closed"


@dataclass(frozen=True)
class CheckResult:
    state: LinkState
    detail: str


def run_command(arguments: list[str]) -> str:
    """Standard output of `arguments`, or "" with a warning when it cannot run."""
    try:
        completed = subprocess.run(
            arguments, capture_output=True, text=True, timeout=COMMAND_TIMEOUT_SECONDS, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        logger.warning("could not run %s: %s", arguments[0], error)
        return ""
    return completed.stdout


def check_obs_installed(candidates: Sequence[Path] = OBS_APP_CANDIDATES) -> CheckResult:
    for app in candidates:
        version = read_obs_version(app)
        if version is not None:
            return grade_obs_version(version)
    return CheckResult(LinkState.MISSING, OBS_MISSING_DETAIL)


def read_obs_version(app: Path) -> str | None:
    """OBS's version string when `app` is OBS, else None."""
    try:
        with (app / "Contents" / "Info.plist").open("rb") as file:
            info = plistlib.load(file)
    except (OSError, plistlib.InvalidFileException) as error:
        logger.debug("no OBS at %s: %s", app, error)
        return None
    if info.get("CFBundleIdentifier") != OBS_BUNDLE_ID:
        return None
    return str(info.get("CFBundleShortVersionString", ""))


def grade_obs_version(version: str) -> CheckResult:
    major = version.split(".", 1)[0]
    if not major.isdigit() or int(major) < MINIMUM_OBS_MAJOR_VERSION:
        return CheckResult(LinkState.WARNING, OBS_TOO_OLD_DETAIL.format(version=version))
    return CheckResult(LinkState.OK, f"OBS {version}")


def parse_extension_state(listing: str) -> CheckResult:
    """Grade `systemextensionsctl list` output for the OBS camera extension."""
    states = [
        match.group(1)
        for line in listing.splitlines()
        if OBS_EXTENSION_ID in line and (match := EXTENSION_STATE_PATTERN.search(line))
    ]
    if EXTENSION_ENABLED_STATE in states:
        return CheckResult(LinkState.OK, EXTENSION_OK_DETAIL)
    if states:
        return CheckResult(LinkState.WARNING, EXTENSION_PENDING_DETAIL.format(state=states[0]))
    return CheckResult(LinkState.MISSING, EXTENSION_MISSING_DETAIL)


def check_virtual_camera_extension(
    run: Callable[[list[str]], str] = run_command,
) -> CheckResult:
    return parse_extension_state(run(["systemextensionsctl", "list"]))


def check_obs_running(run: Callable[[list[str]], str] = run_command) -> CheckResult:
    if run(["pgrep", "-f", OBS_PROCESS_PATTERN]).strip():
        return CheckResult(LinkState.WARNING, OBS_RUNNING_DETAIL)
    return CheckResult(LinkState.OK, OBS_CLOSED_DETAIL)
