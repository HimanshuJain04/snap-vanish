import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
APPLICATION_NAME = "snap-vanish"
BUNDLE_DIRECTORY_ATTRIBUTE = "_MEIPASS"


def is_packaged() -> bool:
    """True inside the PyInstaller-built app, where PROJECT_ROOT is read-only."""
    return bool(getattr(sys, "frozen", False))


def data_directory() -> Path:
    """Where config, backgrounds and the last profile live; created when packaged."""
    if not is_packaged():
        return PROJECT_ROOT
    directory = Path.home() / "Library" / "Application Support" / APPLICATION_NAME
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def models_directory() -> Path:
    """The models bundled inside the app when packaged, else PROJECT_ROOT/models."""
    if is_packaged():
        return Path(getattr(sys, BUNDLE_DIRECTORY_ATTRIBUTE)) / "models"
    return PROJECT_ROOT / "models"


DATA_DIRECTORY = data_directory()
