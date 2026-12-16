from pathlib import Path

import cv2
import numpy as np
import pytest
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication

from snap_vanish.compositing import BUNDLED_BACKGROUND_PATH
from snap_vanish.errors import SetupError
from snap_vanish.gui.preferences import Preferences
from snap_vanish.settings import Settings
from snap_vanish.timeline import EffectTimings


class RecordingEngine:
    def __init__(self) -> None:
        self.applied: list[Settings] = []

    def apply_settings(self, settings: Settings) -> None:
        self.applied.append(settings)


class Harness:
    def __init__(self, tmp_path: Path, settings: Settings | None = None) -> None:
        self.saved: list[Settings] = []
        self.is_save_failing = False
        self.engine = RecordingEngine()
        self.library = tmp_path / "library"
        self.toasts: list[str] = []
        self.undoable_toasts: list[str] = []
        self.default_picture = BUNDLED_BACKGROUND_PATH
        self.preferences = Preferences(
            self.engine,
            settings or Settings(),
            save=self.save,
            library=self.library,
            camera_names=lambda: ["FaceTime HD Camera", "Desk View"],
            default_picture=lambda: self.default_picture,
        )
        self.preferences.toast.connect(self.record_toast)

    def record_toast(self, message: str, can_undo: bool) -> None:
        self.toasts.append(message)
        if can_undo:
            self.undoable_toasts.append(message)

    def save(self, settings: Settings) -> None:
        if self.is_save_failing:
            raise SetupError("could not save settings to config.toml: disk full")
        self.saved.append(settings)


def url_of(path: Path) -> str:
    return QUrl.fromLocalFile(str(path)).toString()


def write_picture(path: Path, value: int = 90) -> Path:
    cv2.imwrite(str(path), np.full((12, 16, 3), value, dtype=np.uint8))
    return path


def test_bundled_clouds_come_first_and_cannot_be_removed(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)

    pictures = harness.preferences.property("pictures")

    assert pictures[0]["url"] == url_of(BUNDLED_BACKGROUND_PATH)
    assert pictures[0]["isRemovable"] is False


def test_import_adds_the_picture_and_uses_it_for_the_profile(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    source = write_picture(tmp_path / "beach.png")

    harness.preferences.importPictures("zoom", [url_of(source)])

    imported = harness.saved[-1].backgrounds["zoom"]
    assert imported.parent == harness.library
    assert harness.engine.applied[-1] == harness.saved[-1]
    assert harness.preferences.property("backgroundByProfile")["zoom"] == url_of(imported)
    assert len(harness.preferences.property("pictures")) == 2


def test_import_bad_file_toasts_and_saves_nothing(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    source = tmp_path / "photo.heic"
    source.write_bytes(b"heic")

    harness.preferences.importPictures("meet", [url_of(source)])

    assert harness.saved == []
    assert "PNG or JPEG" in harness.toasts[-1]


def test_set_background_saves_and_applies(qt_application: QGuiApplication, tmp_path: Path) -> None:
    harness = Harness(tmp_path)
    harness.library.mkdir()
    picture = write_picture(harness.library / "office-1a2b3c4d.png")

    harness.preferences.setBackground("teams", url_of(picture))

    assert harness.saved[-1].backgrounds == {"teams": picture}
    assert harness.engine.applied[-1].backgrounds == {"teams": picture}


def test_choosing_the_clouds_returns_the_profile_to_the_default(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    picture = write_picture(tmp_path / "office.png")
    harness = Harness(tmp_path, Settings(backgrounds={"teams": picture}))

    harness.preferences.setBackground("teams", url_of(BUNDLED_BACKGROUND_PATH))

    assert harness.saved[-1].backgrounds == {}


def test_remove_hides_the_picture_and_deletes_it_only_when_finished(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    source = write_picture(tmp_path / "beach.png")
    harness.preferences.importPictures("zoom", [url_of(source)])
    imported = harness.saved[-1].backgrounds["zoom"]

    harness.preferences.removePicture(url_of(imported))

    assert harness.saved[-1].backgrounds == {}
    assert imported.exists()
    assert len(harness.preferences.property("pictures")) == 1
    assert harness.undoable_toasts == ["Removed beach. Zoom now uses Clouds."]

    harness.preferences.finishRemoval()

    assert not imported.exists()


def test_undo_brings_the_picture_back_for_its_profiles(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    source = write_picture(tmp_path / "beach.png")
    harness.preferences.importPictures("zoom", [url_of(source)])
    imported = harness.saved[-1].backgrounds["zoom"]
    harness.preferences.removePicture(url_of(imported))

    harness.preferences.undoRemoval()
    harness.preferences.finishRemoval()

    assert imported.exists()
    assert harness.saved[-1].backgrounds == {"zoom": imported}
    assert len(harness.preferences.property("pictures")) == 2


def test_remove_keeps_the_file_when_saving_fails(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    source = write_picture(tmp_path / "beach.png")
    harness.preferences.importPictures("zoom", [url_of(source)])
    imported = harness.saved[-1].backgrounds["zoom"]
    saved_before = list(harness.saved)
    applied_before = list(harness.engine.applied)
    harness.is_save_failing = True

    harness.preferences.removePicture(url_of(imported))
    harness.preferences.finishRemoval()

    assert imported.exists()
    assert len(harness.preferences.property("pictures")) == 2
    assert harness.saved == saved_before
    assert harness.engine.applied == applied_before
    assert harness.preferences.property("backgroundByProfile")["zoom"] == url_of(imported)


def test_local_default_picture_is_the_first_tile_and_picking_it_clears_the_profile(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    office = write_picture(tmp_path / "office.png")
    local_default = write_picture(tmp_path / "default.png")
    harness = Harness(tmp_path, Settings(backgrounds={"teams": office}))
    harness.default_picture = local_default

    harness.preferences.setBackground("teams", url_of(local_default))

    first = harness.preferences.property("pictures")[0]
    assert first == {"url": url_of(local_default), "name": "Default", "isRemovable": False}
    assert harness.saved[-1].backgrounds == {}
    assert harness.preferences.property("backgroundByProfile")["teams"] == url_of(local_default)


def test_set_background_refuses_a_picture_outside_the_library(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    stray = write_picture(tmp_path / "stray.png")

    harness.preferences.setBackground("meet", url_of(stray))

    assert harness.saved == []
    assert harness.toasts


def test_mixed_import_adds_the_good_files_and_reports_the_rest_once(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    good = write_picture(tmp_path / "beach.png")
    bad = tmp_path / "photo.heic"
    bad.write_bytes(b"heic")
    other_bad = tmp_path / "notes.pdf"
    other_bad.write_bytes(b"%PDF")

    harness.preferences.importPictures("meet", [url_of(bad), url_of(good), url_of(other_bad)])

    assert harness.saved[-1].backgrounds["meet"].name.startswith("beach-")
    assert harness.toasts == [
        "Couldn't add 2 of 3 pictures: photo.heic, notes.pdf. Use a PNG or JPEG picture."
    ]


def test_dropped_web_link_is_reported_by_its_address(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)

    harness.preferences.importPictures("meet", ["https://example.com/sky.png"])

    assert harness.saved == []
    assert "https://example.com/sky.png" in harness.toasts[-1]


def test_remove_bundled_picture_is_refused(qt_application: QGuiApplication, tmp_path: Path) -> None:
    harness = Harness(tmp_path)

    harness.preferences.removePicture(url_of(BUNDLED_BACKGROUND_PATH))

    assert BUNDLED_BACKGROUND_PATH.is_file()
    assert harness.toasts


@pytest.mark.parametrize(
    ("key", "value", "expected"),
    [
        ("dissolveSeconds", 2.5, Settings(timings=EffectTimings(dissolve_ms=2500))),
        ("goneSeconds", 8, Settings(timings=EffectTimings(gone_ms=8000))),
        ("returnSeconds", 1.2, Settings(timings=EffectTimings(return_ms=1200))),
        ("height", 1080, Settings(width=1920, height=1080)),
        ("cameraIndex", 1, Settings(camera_index=1)),
        ("sendOnLaunch", False, Settings(should_send_on_launch=False)),
    ],
)
def test_update_setting_saves_and_applies(
    qt_application: QGuiApplication, tmp_path: Path, key: str, value: object, expected: Settings
) -> None:
    harness = Harness(tmp_path)

    harness.preferences.updateSetting(key, value)

    assert harness.saved == [expected]
    assert harness.engine.applied == [expected]
    assert harness.preferences.property("settings")[key] == value


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("goneSeconds", 0),
        ("dissolveSeconds", 60),
        ("height", 480),
        ("cameraIndex", 7),
        ("cameraIndex", 0.5),
        ("sendOnLaunch", "yes"),
        ("unknown", 1),
    ],
)
def test_update_setting_rejects_bad_values(
    qt_application: QGuiApplication, tmp_path: Path, key: str, value: object
) -> None:
    harness = Harness(tmp_path)

    harness.preferences.updateSetting(key, value)

    assert harness.saved == []
    assert harness.engine.applied == []
    assert harness.toasts


def test_failed_save_toasts_and_keeps_the_old_settings(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    harness.is_save_failing = True

    harness.preferences.updateSetting("goneSeconds", 8)

    assert harness.engine.applied == []
    assert harness.preferences.property("settings")["goneSeconds"] == 5
    assert "Couldn't save" in harness.toasts[-1]


def test_camera_names_and_limits_reach_qml(qt_application: QGuiApplication, tmp_path: Path) -> None:
    preferences = Harness(tmp_path).preferences

    assert [option["title"] for option in preferences.property("cameraOptions")] == [
        "FaceTime HD Camera",
        "Desk View",
    ]
    assert preferences.property("limits")["goneSeconds"]["maximum"] == 15


def test_imported_pictures_show_without_their_content_hash(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    source = write_picture(tmp_path / "beach-house.png")

    harness.preferences.importPictures("meet", [url_of(source)])

    assert harness.preferences.property("pictures")[1]["name"] == "beach-house"


def test_obs_virtual_camera_is_not_offered_as_an_input(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    preferences = Preferences(
        RecordingEngine(),
        Settings(),
        save=lambda settings: None,
        library=tmp_path,
        camera_names=lambda: ["MacBook Camera", "OBS Virtual Camera", "Desk Camera"],
        default_picture=lambda: BUNDLED_BACKGROUND_PATH,
    )

    assert preferences.property("cameraOptions") == [
        {"value": 0, "title": "MacBook Camera"},
        {"value": 2, "title": "Desk Camera"},
    ]


def test_undo_restores_only_the_picture_and_keeps_later_changes(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    source = write_picture(tmp_path / "beach.png")
    harness.preferences.importPictures("zoom", [url_of(source)])
    imported = harness.saved[-1].backgrounds["zoom"]
    harness.preferences.removePicture(url_of(imported))
    harness.preferences.updateSetting("goneSeconds", 8)

    harness.preferences.undoRemoval()

    assert harness.saved[-1].backgrounds == {"zoom": imported}
    assert harness.saved[-1].timings.gone_ms == 8000


def test_reimporting_a_picture_waiting_for_removal_keeps_it(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    source = write_picture(tmp_path / "beach.png")
    harness.preferences.importPictures("zoom", [url_of(source)])
    imported = harness.saved[-1].backgrounds["zoom"]
    harness.preferences.removePicture(url_of(imported))

    harness.preferences.importPictures("meet", [url_of(source)])
    harness.preferences.finishRemoval()

    assert imported.exists()
    assert harness.saved[-1].backgrounds["meet"] == imported
    assert len(harness.preferences.property("pictures")) == 2


def test_picture_with_a_valid_header_but_broken_body_is_refused(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"\x89PNG\r\n\x1a\n" + b"garbage" * 20)

    harness.preferences.importPictures("meet", [url_of(broken)])

    assert harness.saved == []
    assert "broken.png" in harness.toasts[-1]


def test_a_copy_failure_says_so_instead_of_blaming_the_file_type(
    qt_application: QGuiApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    harness = Harness(tmp_path)
    source = write_picture(tmp_path / "beach.png")

    def refuse(source_path: Path, directory: Path) -> Path:
        raise SetupError(
            "Couldn't add beach.png. snap-vanish could not write to its picture library."
        )

    monkeypatch.setattr("snap_vanish.gui.preferences.import_picture", refuse)

    harness.preferences.importPictures("meet", [url_of(source)])

    assert "could not write" in harness.toasts[-1]
    assert "PNG or JPEG" not in harness.toasts[-1]


def test_reimporting_a_pending_picture_among_others_keeps_it(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    first = write_picture(tmp_path / "beach.png")
    second = write_picture(tmp_path / "forest.png", value=30)
    harness.preferences.importPictures("zoom", [url_of(first)])
    imported = harness.saved[-1].backgrounds["zoom"]
    harness.preferences.removePicture(url_of(imported))

    harness.preferences.importPictures("meet", [url_of(first), url_of(second)])
    harness.preferences.finishRemoval()

    assert imported.exists()
    assert harness.saved[-1].backgrounds["meet"].name.startswith("forest-")
    assert url_of(imported) in [
        picture["url"] for picture in harness.preferences.property("pictures")
    ]


def test_undo_leaves_a_profile_the_user_reassigned_meanwhile(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    harness = Harness(tmp_path)
    beach = write_picture(tmp_path / "beach.png")
    forest = write_picture(tmp_path / "forest.png", value=30)
    harness.preferences.importPictures("zoom", [url_of(forest)])
    forest_copy = harness.saved[-1].backgrounds["zoom"]
    harness.preferences.importPictures("zoom", [url_of(beach)])
    beach_copy = harness.saved[-1].backgrounds["zoom"]
    harness.preferences.setBackground("teams", url_of(beach_copy))
    harness.preferences.removePicture(url_of(beach_copy))
    harness.preferences.setBackground("zoom", url_of(forest_copy))

    harness.preferences.undoRemoval()

    assert harness.saved[-1].backgrounds == {"zoom": forest_copy, "teams": beach_copy}


def test_camera_list_refreshes_when_asked(qt_application: QGuiApplication, tmp_path: Path) -> None:
    cameras = ["FaceTime HD Camera"]
    preferences = Preferences(
        RecordingEngine(),
        Settings(),
        save=lambda settings: None,
        library=tmp_path,
        camera_names=lambda: list(cameras),
        default_picture=lambda: BUNDLED_BACKGROUND_PATH,
    )
    changes: list[None] = []
    preferences.cameraOptionsChanged.connect(lambda: changes.append(None))
    cameras.append("Desk View Camera")

    preferences.refreshCameras()

    assert [option["title"] for option in preferences.property("cameraOptions")] == [
        "FaceTime HD Camera",
        "Desk View Camera",
    ]
    assert changes == [None]
