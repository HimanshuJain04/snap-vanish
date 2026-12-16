import contextlib
import logging
import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeGuard

import tomli_w

from snap_vanish.camera import DEFAULT_HEIGHT, DEFAULT_WIDTH
from snap_vanish.errors import SetupError
from snap_vanish.models import PARTIAL_SUFFIX
from snap_vanish.paths import DATA_DIRECTORY
from snap_vanish.session import DEFAULT_CAMERA_INDEX
from snap_vanish.timeline import EffectTimings

logger = logging.getLogger(__name__)

PROFILE_NAMES = ("meet", "teams", "discord", "zoom")
PROFILE_TITLES = {"meet": "Meet", "teams": "Teams", "discord": "Discord", "zoom": "Zoom"}
CONFIG_PATH = DATA_DIRECTORY / "config.toml"
LAST_PROFILE_PATH = DATA_DIRECTORY / "last_profile"
TOP_LEVEL_KEYS = frozenset(
    {
        "gone_seconds",
        "dissolve_seconds",
        "return_seconds",
        "active_profile",
        "send_on_launch",
        "camera",
        "profiles",
    }
)
CAMERA_KEYS = frozenset({"index", "width", "height"})
MILLISECONDS_PER_SECOND = 1000
MINIMUM_SECONDS = 0.1
MAXIMUM_SECONDS = 600
MAXIMUM_CAMERA_INDEX = 99
MAXIMUM_WIDTH = 3840
MAXIMUM_HEIGHT = 2160


@dataclass(frozen=True)
class Settings:
    """Everything config.toml can set. `backgrounds` maps a profile name to its picture."""

    timings: EffectTimings = field(default_factory=EffectTimings)
    camera_index: int = DEFAULT_CAMERA_INDEX
    width: int = DEFAULT_WIDTH
    height: int = DEFAULT_HEIGHT
    backgrounds: Mapping[str, Path] = field(default_factory=dict)
    active_profile: str = PROFILE_NAMES[0]
    should_send_on_launch: bool = True


def is_number(value: object) -> TypeGuard[int | float]:
    """True for ints and floats, but not for bools, which Python counts as ints."""
    return isinstance(value, int | float) and not isinstance(value, bool)


def load_settings(path: Path = CONFIG_PATH) -> Settings:
    """Defaults when `path` is missing; SetupError naming the file and key for any bad value."""
    if not path.is_file():
        return Settings()
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise SetupError(f"{path}: not valid TOML: {error}") from error
    reject_unknown_keys(path, "", document, TOP_LEVEL_KEYS)
    camera = read_table(path, document, "camera")
    reject_unknown_keys(path, "camera.", camera, CAMERA_KEYS)
    profiles = read_table(path, document, "profiles")
    reject_unknown_keys(path, "profiles.", profiles, frozenset(PROFILE_NAMES))
    defaults = Settings()
    return Settings(
        timings=EffectTimings(
            dissolve_ms=read_milliseconds(
                path, document, "dissolve_seconds", defaults.timings.dissolve_ms
            ),
            gone_ms=read_milliseconds(path, document, "gone_seconds", defaults.timings.gone_ms),
            return_ms=read_milliseconds(
                path, document, "return_seconds", defaults.timings.return_ms
            ),
        ),
        camera_index=read_integer(
            path, camera, "camera.index", defaults.camera_index, 0, MAXIMUM_CAMERA_INDEX
        ),
        width=read_integer(path, camera, "camera.width", defaults.width, 1, MAXIMUM_WIDTH),
        height=read_integer(path, camera, "camera.height", defaults.height, 1, MAXIMUM_HEIGHT),
        backgrounds={
            name: read_picture_path(path, name, value) for name, value in profiles.items()
        },
        active_profile=read_profile_name(path, document, defaults.active_profile),
        should_send_on_launch=read_boolean(
            path, document, "send_on_launch", defaults.should_send_on_launch
        ),
    )


def save_settings(settings: Settings, path: Path = CONFIG_PATH) -> None:
    """Write every setting to `path` atomically; SetupError naming `path` if writing fails."""
    document = {
        "dissolve_seconds": settings.timings.dissolve_ms / MILLISECONDS_PER_SECOND,
        "gone_seconds": settings.timings.gone_ms / MILLISECONDS_PER_SECOND,
        "return_seconds": settings.timings.return_ms / MILLISECONDS_PER_SECOND,
        "active_profile": settings.active_profile,
        "send_on_launch": settings.should_send_on_launch,
        "camera": {
            "index": settings.camera_index,
            "width": settings.width,
            "height": settings.height,
        },
        "profiles": {name: str(picture) for name, picture in settings.backgrounds.items()},
    }
    partial = path.with_name(f"{path.name}{PARTIAL_SUFFIX}")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_durably(partial, tomli_w.dumps(document))
        load_settings(partial)
        os.replace(partial, path)
    except (OSError, SetupError) as error:
        with contextlib.suppress(OSError):
            partial.unlink(missing_ok=True)
        raise SetupError(f"could not save settings to {path}: {error}") from error


def write_durably(path: Path, text: str) -> None:
    with path.open("w", encoding="utf-8") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())


def reject_unknown_keys(
    path: Path, prefix: str, table: Mapping[str, Any], allowed: frozenset[str]
) -> None:
    for key in table:
        if key not in allowed:
            known = ", ".join(sorted(prefix + name for name in allowed))
            raise SetupError(f"{path}: unknown setting {prefix}{key}; known settings: {known}")


def read_table(path: Path, document: Mapping[str, Any], key: str) -> Mapping[str, Any]:
    table = document.get(key, {})
    if not isinstance(table, dict):
        raise SetupError(f"{path}: {key} must be a [{key}] section")
    return table


def read_milliseconds(path: Path, document: Mapping[str, Any], key: str, default_ms: int) -> int:
    if key not in document:
        return default_ms
    seconds = document[key]
    if not is_number(seconds) or not MINIMUM_SECONDS <= seconds <= MAXIMUM_SECONDS:
        raise SetupError(
            f"{path}: {key} must be a number of seconds from {MINIMUM_SECONDS} to "
            f"{MAXIMUM_SECONDS}, got {seconds!r}"
        )
    return round(float(seconds) * MILLISECONDS_PER_SECOND)


def read_boolean(path: Path, document: Mapping[str, Any], key: str, default: bool) -> bool:
    value = document.get(key, default)
    if not isinstance(value, bool):
        raise SetupError(f"{path}: {key} must be true or false, got {value!r}")
    return value


def read_integer(
    path: Path, table: Mapping[str, Any], dotted_key: str, default: int, minimum: int, maximum: int
) -> int:
    key = dotted_key.rsplit(".", 1)[-1]
    if key not in table:
        return default
    value = table[key]
    if not isinstance(value, int) or isinstance(value, bool) or not minimum <= value <= maximum:
        raise SetupError(
            f"{path}: {dotted_key} must be a whole number from {minimum} to {maximum}, "
            f"got {value!r}"
        )
    return value


def read_picture_path(path: Path, profile: str, value: object) -> Path:
    if not isinstance(value, str):
        raise SetupError(f"{path}: profiles.{profile} must be a picture path in quotes")
    picture = Path(value).expanduser()
    return picture if picture.is_absolute() else path.parent / picture


def read_profile_name(path: Path, document: Mapping[str, Any], default: str) -> str:
    name = document.get("active_profile", default)
    if name not in PROFILE_NAMES:
        raise SetupError(
            f"{path}: active_profile must be one of {', '.join(PROFILE_NAMES)}, got {name!r}"
        )
    return str(name)


def choose_profile(
    flag: str | None, settings: Settings, last_profile_path: Path = LAST_PROFILE_PATH
) -> str:
    """The --profile flag, else the last profile used, else config.toml's active_profile."""
    return flag or read_last_profile(last_profile_path) or settings.active_profile


def read_last_profile(path: Path) -> str | None:
    try:
        name = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return name if name in PROFILE_NAMES else None


def save_last_profile(path: Path, name: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{name}\n", encoding="utf-8")
    except OSError as error:
        logger.warning("could not remember profile %s in %s: %s", name, path, error)
