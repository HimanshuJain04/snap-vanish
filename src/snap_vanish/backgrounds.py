import logging
import os
import re
import shutil
from pathlib import Path

from snap_vanish.compositing import BACKGROUNDS_DIRECTORY, LOCAL_BACKGROUND_PATH
from snap_vanish.errors import SetupError
from snap_vanish.models import PARTIAL_SUFFIX, compute_sha256

logger = logging.getLogger(__name__)

PICTURE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg"})
PICTURE_SIGNATURES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")
SIGNATURE_LENGTH = max(len(signature) for signature in PICTURE_SIGNATURES)
HASH_PREFIX_LENGTH = 8
UNREADABLE_PICTURE_MESSAGE = "Use a PNG or JPEG picture"
CONTENT_HASH_SUFFIX = re.compile(rf"-[0-9a-f]{{{HASH_PREFIX_LENGTH}}}$")


def list_pictures(directory: Path = BACKGROUNDS_DIRECTORY) -> list[Path]:
    """Imported pictures, newest first, without the local default picture or broken entries."""
    if not directory.is_dir():
        return []
    dated: list[tuple[float, Path]] = []
    for path in directory.iterdir():
        if path.suffix.lower() not in PICTURE_SUFFIXES or path.name == LOCAL_BACKGROUND_PATH.name:
            continue
        try:
            dated.append((path.stat().st_mtime, path))
        except OSError as error:
            logger.debug("skipping %s: %s", path, error)
    return [path for _, path in sorted(dated, reverse=True)]


def display_name(picture: Path) -> str:
    """The picture's name as the user gave it, without the content hash the library adds."""
    return CONTENT_HASH_SUFFIX.sub("", picture.stem)


def has_picture_header(path: Path) -> bool:
    try:
        with path.open("rb") as file:
            header = file.read(SIGNATURE_LENGTH)
    except OSError:
        return False
    return header.startswith(PICTURE_SIGNATURES)


def import_picture(source: Path, directory: Path = BACKGROUNDS_DIRECTORY) -> Path:
    """Copy `source` into the library, named by its content so a repeat import is a no-op."""
    suffix = source.suffix.lower()
    if suffix not in PICTURE_SUFFIXES or not has_picture_header(source):
        raise SetupError(f"Couldn't add {source.name}. {UNREADABLE_PICTURE_MESSAGE}.")
    content_hash = compute_sha256(source)[:HASH_PREFIX_LENGTH]
    existing = sorted(directory.glob(f"*-{content_hash}{suffix}")) if directory.is_dir() else []
    if existing:
        return existing[0]
    target = directory / f"{source.stem}-{content_hash}{suffix}"
    partial = target.with_name(f"{target.name}{PARTIAL_SUFFIX}")
    try:
        directory.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, partial)
        os.replace(partial, target)
    except OSError as error:
        partial.unlink(missing_ok=True)
        logger.warning("could not copy %s into %s: %s", source, directory, error)
        raise SetupError(
            f"Couldn't add {source.name}. snap-vanish could not write to its picture library."
        ) from error
    logger.info("imported background %s", target.name)
    return target


def is_library_picture(path: Path, directory: Path = BACKGROUNDS_DIRECTORY) -> bool:
    return path.resolve().parent == directory.resolve() and path.is_file()


def remove_picture(path: Path, directory: Path = BACKGROUNDS_DIRECTORY) -> None:
    """Delete a picture the user imported; SetupError for anything outside the library."""
    if path.resolve().parent != directory.resolve():
        raise SetupError("Only pictures you added can be removed.")
    try:
        path.unlink(missing_ok=True)
    except OSError as error:
        logger.warning("could not remove %s: %s", path, error)
        raise SetupError(f"Couldn't remove {display_name(path)}.") from error
