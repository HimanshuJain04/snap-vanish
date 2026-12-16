import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
APPLICATION_NAME = "snap-vanish"
BUNDLE_DIRECTORY_ATTRIBUTE = "_MEIPASS"
MODELS_FOLDER_NAME = "models"
LOG_DIRECTORY = Path.home() / "Library" / "Logs" / APPLICATION_NAME


def is_packaged() -> bool:
    """True inside the PyInstaller-built app, where PROJECT_ROOT is read-only."""
    return hasattr(sys, BUNDLE_DIRECTORY_ATTRIBUTE)


def data_directory() -> Path:
    """Where config, backgrounds and the last profile live; writers create it when missing."""
    if not is_packaged():
        return PROJECT_ROOT
    return Path.home() / "Library" / "Application Support" / APPLICATION_NAME


def models_directory() -> Path:
    """The models bundled inside the app when packaged, else PROJECT_ROOT/models."""
    if is_packaged():
        return Path(getattr(sys, BUNDLE_DIRECTORY_ATTRIBUTE)) / MODELS_FOLDER_NAME
    return PROJECT_ROOT / MODELS_FOLDER_NAME


DATA_DIRECTORY = data_directory()
