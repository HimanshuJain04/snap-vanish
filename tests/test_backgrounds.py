import os
from pathlib import Path

import cv2
import numpy as np
import pytest

from snap_vanish.backgrounds import (
    UNREADABLE_PICTURE_MESSAGE,
    import_picture,
    list_pictures,
    remove_picture,
)
from snap_vanish.compositing import LOCAL_BACKGROUND_PATH
from snap_vanish.errors import SetupError


def write_picture(path: Path, value: int = 90) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), np.full((12, 16, 3), value, dtype=np.uint8))
    return path


def test_import_copies_into_library(tmp_path: Path) -> None:
    source = write_picture(tmp_path / "Downloads" / "beach.png")
    library = tmp_path / "library"

    copy = import_picture(source, library)

    assert copy.parent == library
    assert copy.name.startswith("beach-")
    assert copy.suffix == ".png"
    assert copy.read_bytes() == source.read_bytes()


def test_import_same_picture_twice_keeps_one_copy(tmp_path: Path) -> None:
    source = write_picture(tmp_path / "beach.jpg")
    library = tmp_path / "library"

    first = import_picture(source, library)
    second = import_picture(source, library)

    assert first == second
    assert list(library.iterdir()) == [first]


def test_import_keeps_working_after_the_original_moves(tmp_path: Path) -> None:
    source = write_picture(tmp_path / "beach.png")
    copy = import_picture(source, tmp_path / "library")

    source.unlink()

    assert copy.is_file()


@pytest.mark.parametrize(("name", "content"), [("photo.heic", b"ftypheic"), ("broken.png", b"no")])
def test_import_rejects_unreadable_picture(tmp_path: Path, name: str, content: bytes) -> None:
    source = tmp_path / name
    source.write_bytes(content)
    library = tmp_path / "library"

    with pytest.raises(SetupError, match=UNREADABLE_PICTURE_MESSAGE):
        import_picture(source, library)
    assert not library.exists() or list(library.iterdir()) == []


def test_import_of_missing_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SetupError, match=UNREADABLE_PICTURE_MESSAGE):
        import_picture(tmp_path / "gone.png", tmp_path / "library")


def test_list_is_newest_first_and_skips_other_files(tmp_path: Path) -> None:
    library = tmp_path / "library"
    older = write_picture(library / "older.png")
    newer = write_picture(library / "newer.jpg")
    (library / "notes.txt").write_text("not a picture", encoding="utf-8")
    os.utime(older, (1_000, 1_000))
    os.utime(newer, (2_000, 2_000))

    assert list_pictures(library) == [newer, older]


def test_list_of_missing_library_is_empty(tmp_path: Path) -> None:
    assert list_pictures(tmp_path / "missing") == []


def test_remove_deletes_a_library_picture(tmp_path: Path) -> None:
    library = tmp_path / "library"
    picture = write_picture(library / "beach.png")

    remove_picture(picture, library)

    assert not picture.exists()


def test_remove_refuses_paths_outside_library(tmp_path: Path) -> None:
    library = tmp_path / "library"
    library.mkdir()
    outside = write_picture(tmp_path / "keep.png")

    with pytest.raises(SetupError, match="pictures you added"):
        remove_picture(library / ".." / "keep.png", library)
    assert outside.exists()


def test_list_leaves_out_the_local_default_picture(tmp_path: Path) -> None:
    library = tmp_path / "library"
    write_picture(library / LOCAL_BACKGROUND_PATH.name)
    imported = write_picture(library / "beach-1a2b3c4d.png")

    assert list_pictures(library) == [imported]


def test_list_skips_a_broken_link(tmp_path: Path) -> None:
    library = tmp_path / "library"
    library.mkdir()
    (library / "gone.png").symlink_to(tmp_path / "missing.png")

    assert list_pictures(library) == []


def test_failed_copy_leaves_no_file_that_a_later_import_would_trust(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = write_picture(tmp_path / "beach.png")
    library = tmp_path / "library"

    def copy_half(source_path: object, target_path: object) -> None:
        Path(str(target_path)).write_bytes(b"\x89PNG half")
        raise OSError("disk full")

    monkeypatch.setattr("snap_vanish.backgrounds.shutil.copyfile", copy_half)

    with pytest.raises(SetupError, match="beach.png"):
        import_picture(source, library)
    assert list(library.iterdir()) == []


def test_import_checks_the_file_header_not_its_name(tmp_path: Path) -> None:
    source = tmp_path / "holiday.jpg"
    source.write_bytes(b"%PDF-1.7 not a picture")

    with pytest.raises(SetupError, match=UNREADABLE_PICTURE_MESSAGE):
        import_picture(source, tmp_path / "library")


def test_same_picture_under_another_name_keeps_one_copy(tmp_path: Path) -> None:
    library = tmp_path / "library"
    first = write_picture(tmp_path / "beach.png")
    renamed = tmp_path / "holiday.png"
    renamed.write_bytes(first.read_bytes())

    first_copy = import_picture(first, library)
    second_copy = import_picture(renamed, library)

    assert second_copy == first_copy
    assert list(library.iterdir()) == [first_copy]
