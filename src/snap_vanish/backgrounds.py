import logging
import re
import shutil
from pathlib import Path

import cv2

from snap_vanish.compositing import BACKGROUNDS_DIRECTORY
from snap_vanish.errors import SetupError
from snap_vanish.models import compute_sha256

logger = logging.getLogger(__name__)

PICTURE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg"})
HASH_PREFIX_LENGTH = 8
UNREADABLE_PICTURE_MESSAGE = "Use a PNG or JPEG picture"
CONTENT_HASH_SUFFIX = re.compile(rf"-[0-9a-f]{{{HASH_PREFIX_LENGTH}}}$")


def list_pictures(directory: Path = BACKGROUNDS_DIRECTORY) -> list[Path]:
    """Pictures in the library, newest first; empty when the library does not exist yet."""
    if not directory.is_dir():
        return []
    pictures = [path for path in directory.iterdir() if path.suffix.lower() in PICTURE_SUFFIXES]
    return sorted(pictures, key=lambda path: path.stat().st_mtime, reverse=True)


def display_name(picture: Path) -> str:
    """The picture's name as the user gave it, without the content hash the library adds."""
    return CONTENT_HASH_SUFFIX.sub("", picture.stem)


def import_picture(source: Path, directory: Path = BACKGROUNDS_DIRECTORY) -> Path:
    """Copy `source` into the library, named by its content so a repeat import is a no-op."""
    suffix = source.suffix.lower()
    if suffix not in PICTURE_SUFFIXES or cv2.imread(str(source), cv2.IMREAD_COLOR) is None:
        raise SetupError(f"{UNREADABLE_PICTURE_MESSAGE}; could not read {source.name}")
    target = directory / f"{source.stem}-{compute_sha256(source)[:HASH_PREFIX_LENGTH]}{suffix}"
    if target.is_file():
        return target
    try:
        directory.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    except OSError as error:
        raise SetupError(f"could not copy {source.name} into {directory}: {error}") from error
    logger.info("imported background %s", target.name)
    return target


def remove_picture(path: Path, directory: Path = BACKGROUNDS_DIRECTORY) -> None:
    """Delete a picture the user imported; SetupError for anything outside the library."""
    if path.resolve().parent != directory.resolve():
        raise SetupError(f"{path} is not in the backgrounds library")
    try:
        path.unlink(missing_ok=True)
    except OSError as error:
        raise SetupError(f"could not remove {path.name}: {error}") from error
