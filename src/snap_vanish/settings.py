import logging
import math
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from snap_vanish.camera import DEFAULT_HEIGHT, DEFAULT_WIDTH
from snap_vanish.errors import SetupError
from snap_vanish.paths import PROJECT_ROOT
from snap_vanish.session import DEFAULT_CAMERA_INDEX
from snap_vanish.timeline import EffectTimings

logger = logging.getLogger(__name__)

PROFILE_NAMES = ("meet", "teams", "discord", "zoom")
CONFIG_PATH = PROJECT_ROOT / "config.toml"
LAST_PROFILE_PATH = PROJECT_ROOT / "last_profile"
TOP_LEVEL_KEYS = frozenset(
    {"gone_seconds", "dissolve_seconds", "active_profile", "camera", "profiles"}
)
CAMERA_KEYS = frozenset({"index", "width", "height"})
MILLISECONDS_PER_SECOND = 1000


@dataclass(frozen=True)
class Settings:
    """Everything config.toml can set. `backgrounds` maps a profile name to its picture."""

    timings: EffectTimings = field(default_factory=EffectTimings)
    camera_index: int = DEFAULT_CAMERA_INDEX
    width: int = DEFAULT_WIDTH
    height: int = DEFAULT_HEIGHT
    backgrounds: Mapping[str, Path] = field(default_factory=dict)
    active_profile: str = PROFILE_NAMES[0]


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
        ),
        camera_index=read_integer(path, camera, "camera.index", defaults.camera_index, minimum=0),
        width=read_integer(path, camera, "camera.width", defaults.width, minimum=1),
        height=read_integer(path, camera, "camera.height", defaults.height, minimum=1),
        backgrounds={
            name: read_picture_path(path, name, value) for name, value in profiles.items()
        },
        active_profile=read_profile_name(path, document, defaults.active_profile),
    )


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
    is_number = isinstance(seconds, int | float) and not isinstance(seconds, bool)
    if not is_number or not math.isfinite(seconds) or seconds <= 0:
        raise SetupError(f"{path}: {key} must be a positive number of seconds, got {seconds!r}")
    return round(float(seconds) * MILLISECONDS_PER_SECOND)


def read_integer(
    path: Path, table: Mapping[str, Any], dotted_key: str, default: int, minimum: int
) -> int:
    key = dotted_key.rsplit(".", 1)[-1]
    if key not in table:
        return default
    value = table[key]
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise SetupError(f"{path}: {dotted_key} must be a whole number >= {minimum}, got {value!r}")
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
    if not path.is_file():
        return None
    name = path.read_text(encoding="utf-8").strip()
    return name if name in PROFILE_NAMES else None


def save_last_profile(path: Path, name: str) -> None:
    try:
        path.write_text(f"{name}\n", encoding="utf-8")
    except OSError as error:
        logger.warning("could not remember profile %s in %s: %s", name, path, error)
