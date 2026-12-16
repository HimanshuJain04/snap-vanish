import logging
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QImageReader
from PySide6.QtMultimedia import QMediaDevices

from snap_vanish.backgrounds import (
    UNREADABLE_PICTURE_MESSAGE,
    display_name,
    import_picture,
    is_library_picture,
    list_pictures,
    remove_picture,
)
from snap_vanish.camera import DEFAULT_HEIGHT, DEFAULT_WIDTH, FULL_HD_HEIGHT, FULL_HD_WIDTH
from snap_vanish.compositing import (
    BACKGROUNDS_DIRECTORY,
    BUNDLED_BACKGROUND_PATH,
    default_background_path,
)
from snap_vanish.errors import SetupError
from snap_vanish.settings import (
    MILLISECONDS_PER_SECOND,
    PROFILE_NAMES,
    PROFILE_TITLES,
    Settings,
    is_number,
    save_settings,
)
from snap_vanish.virtual_camera import OBS_VIRTUAL_CAMERA_NAME

logger = logging.getLogger(__name__)

SECONDS_STEP = 0.1
SECONDS_LIMITS = {
    "dissolveSeconds": (1.0, 6.0),
    "goneSeconds": (1.0, 15.0),
    "returnSeconds": (0.2, 2.0),
}
TIMING_FIELDS = {
    "dissolveSeconds": "dissolve_ms",
    "goneSeconds": "gone_ms",
    "returnSeconds": "return_ms",
}
WIDTH_BY_HEIGHT = {DEFAULT_HEIGHT: DEFAULT_WIDTH, FULL_HD_HEIGHT: FULL_HD_WIDTH}
BUNDLED_PICTURE_NAME = "Clouds"
LOCAL_DEFAULT_PICTURE_NAME = "Default"
UNKNOWN_PICTURE_MESSAGE = "That picture is not in your library. Add it first."
READABLE_FORMATS = frozenset({b"png", b"jpeg"})


class SettingsCommands(Protocol):
    def apply_settings(self, settings: Settings) -> None: ...


def list_camera_names() -> list[str]:
    """Camera names in the order macOS lists them, which OpenCV's indexes follow."""
    return [device.description() for device in QMediaDevices.videoInputs()]


def url_of(path: Path) -> str:
    return QUrl.fromLocalFile(str(path)).toString()


def path_of(url: str) -> Path | None:
    """The local file behind `url`, or None for a web link or other non-file address."""
    local = QUrl(url).toLocalFile()
    return Path(local) if local else None


def is_readable_picture(path: Path) -> bool:
    """True when Qt can read a PNG or JPEG header with a real size from `path`, without decoding."""
    reader = QImageReader(str(path))
    reader.setDecideFormatFromContent(True)
    return bytes(reader.format().data()) in READABLE_FORMATS and reader.size().isValid()


def joined_titles(profiles: list[str]) -> str:
    titles = [PROFILE_TITLES[name] for name in profiles]
    if len(titles) == 1:
        return titles[0]
    return f"{', '.join(titles[:-1])} and {titles[-1]}"


class Preferences(QObject):
    """Saved choices the Backgrounds and Settings pages edit; every change saves and applies."""

    settingsChanged = Signal()
    picturesChanged = Signal()
    cameraOptionsChanged = Signal()
    toast = Signal(str, bool)

    def __init__(
        self,
        engine: SettingsCommands,
        settings: Settings,
        save: Callable[[Settings], None] = save_settings,
        library: Path = BACKGROUNDS_DIRECTORY,
        camera_names: Callable[[], list[str]] = list_camera_names,
        default_picture: Callable[[], Path] = default_background_path,
    ) -> None:
        super().__init__()
        self._engine = engine
        self._settings = settings
        self._save = save
        self._library = library
        self._list_camera_names = camera_names
        self._camera_names = camera_names()
        self._default_picture = default_picture
        self._pending_removal: Path | None = None
        self._profiles_using_removed: list[str] = []

    @Slot(str, list)
    def importPictures(self, profile: str, urls: list[str]) -> None:
        imported: Path | None = None
        unreadable: list[str] = []
        errors: list[str] = []
        for url in urls:
            source = path_of(url)
            if source is None or not is_readable_picture(source):
                unreadable.append(url if source is None else source.name)
                continue
            try:
                imported = import_picture(source, self._library)
            except SetupError as error:
                errors.append(str(error))
                continue
            if imported == self._pending_removal:
                self._pending_removal = None
                self._profiles_using_removed = []
        self.picturesChanged.emit()
        if unreadable:
            errors.insert(
                0,
                f"Couldn't add {len(unreadable)} of {len(urls)} pictures: {', '.join(unreadable)}. "
                f"{UNREADABLE_PICTURE_MESSAGE}.",
            )
        if errors:
            self.toast.emit(" ".join(errors), False)
        if imported is not None:
            self._commit(self._with_background(profile, imported))

    @Slot(str)
    def removePicture(self, url: str) -> None:
        picture = path_of(url)
        if picture is None or not is_library_picture(picture, self._library):
            self.toast.emit("Only pictures you added can be removed.", False)
            return
        self.finishRemoval()
        users = [name for name, path in self._settings.backgrounds.items() if path == picture]
        current = self._settings
        remaining = {name: path for name, path in current.backgrounds.items() if path != picture}
        if users and not self._commit(replace(current, backgrounds=remaining)):
            return
        self._pending_removal = picture
        self._profiles_using_removed = users
        self.picturesChanged.emit()
        self.toast.emit(self._removal_message(picture, users), True)

    @Slot()
    def undoRemoval(self) -> None:
        picture = self._pending_removal
        if picture is None:
            return
        backgrounds = self._settings.backgrounds
        users = [name for name in self._profiles_using_removed if name not in backgrounds]
        if users:
            restored = dict(backgrounds) | dict.fromkeys(users, picture)
            if not self._commit(replace(self._settings, backgrounds=restored)):
                return
        self._pending_removal = None
        self._profiles_using_removed = []
        self.picturesChanged.emit()

    @Slot()
    def finishRemoval(self) -> None:
        picture, self._pending_removal = self._pending_removal, None
        self._profiles_using_removed = []
        if picture is None:
            return
        try:
            remove_picture(picture, self._library)
        except SetupError as error:
            self.picturesChanged.emit()
            self.toast.emit(str(error), False)

    @Slot()
    def refreshCameras(self) -> None:
        names = self._list_camera_names()
        if names != self._camera_names:
            self._camera_names = names
            self.cameraOptionsChanged.emit()

    @Slot(str, str)
    def setBackground(self, profile: str, url: str) -> None:
        picture = path_of(url)
        is_default = picture in (self._default_picture(), BUNDLED_BACKGROUND_PATH)
        if picture is None or not (is_default or is_library_picture(picture, self._library)):
            self.toast.emit(UNKNOWN_PICTURE_MESSAGE, False)
            return
        self._commit(self._with_background(profile, picture))

    @Slot(str, "QVariant")
    def updateSetting(self, key: str, value: object) -> None:
        try:
            updated = self._settings_with(key, value)
        except ValueError as error:
            self.toast.emit(str(error), False)
            return
        self._commit(updated)

    def _removal_message(self, picture: Path, users: list[str]) -> str:
        removed = f"Removed {display_name(picture)}."
        if not users:
            return removed
        return f"{removed} {joined_titles(users)} now uses {self._default_picture_name()}."

    def _default_picture_name(self) -> str:
        if self._default_picture() == BUNDLED_BACKGROUND_PATH:
            return BUNDLED_PICTURE_NAME
        return LOCAL_DEFAULT_PICTURE_NAME

    def _with_background(self, profile: str, picture: Path) -> Settings:
        backgrounds = dict(self._settings.backgrounds)
        if picture in (self._default_picture(), BUNDLED_BACKGROUND_PATH):
            backgrounds.pop(profile, None)
        else:
            backgrounds[profile] = picture
        return replace(self._settings, backgrounds=backgrounds)

    def _settings_with(self, key: str, value: object) -> Settings:
        if key in SECONDS_LIMITS:
            return self._with_seconds(key, value)
        if key == "height":
            if not is_number(value) or value not in WIDTH_BY_HEIGHT:
                raise ValueError(f"Resolution must be 720p or 1080p, not {value}")
            height = int(value)
            return replace(self._settings, width=WIDTH_BY_HEIGHT[height], height=height)
        if key == "cameraIndex":
            camera_indexes = [option["value"] for option in self._get_camera_options()]
            if not is_number(value) or value not in camera_indexes:
                raise ValueError("That camera is no longer connected.")
            return replace(self._settings, camera_index=int(value))
        if key == "sendOnLaunch":
            if not isinstance(value, bool):
                raise ValueError("Send on launch must be on or off")
            return replace(self._settings, should_send_on_launch=value)
        raise ValueError(f"Unknown setting {key}")

    def _with_seconds(self, key: str, value: object) -> Settings:
        minimum, maximum = SECONDS_LIMITS[key]
        if not is_number(value) or not minimum <= float(value) <= maximum:
            raise ValueError(f"Pick between {minimum:g} and {maximum:g} seconds")
        milliseconds = round(float(value) * MILLISECONDS_PER_SECOND)
        timings = replace(self._settings.timings, **{TIMING_FIELDS[key]: milliseconds})
        return replace(self._settings, timings=timings)

    def _commit(self, settings: Settings) -> bool:
        """Save, then apply; False with a toast and the old settings kept when saving fails."""
        try:
            self._save(settings)
        except SetupError as error:
            logger.warning("%s", error)
            self.toast.emit("Couldn't save your settings. The log has the details.", False)
            return False
        self._settings = settings
        self._engine.apply_settings(settings)
        self.settingsChanged.emit()
        return True

    def _get_settings(self) -> dict[str, Any]:
        timings = self._settings.timings
        return {
            "cameraIndex": self._settings.camera_index,
            "height": self._settings.height,
            "dissolveSeconds": timings.dissolve_ms / MILLISECONDS_PER_SECOND,
            "goneSeconds": timings.gone_ms / MILLISECONDS_PER_SECOND,
            "returnSeconds": timings.return_ms / MILLISECONDS_PER_SECOND,
            "sendOnLaunch": self._settings.should_send_on_launch,
        }

    def _get_pictures(self) -> list[dict[str, Any]]:
        default = {
            "url": url_of(self._default_picture()),
            "name": self._default_picture_name(),
            "isRemovable": False,
        }
        imported = [
            {"url": url_of(path), "name": display_name(path), "isRemovable": True}
            for path in list_pictures(self._library)
            if path != self._pending_removal
        ]
        return [default, *imported]

    def _get_background_by_profile(self) -> dict[str, str]:
        return {
            name: url_of(self._settings.backgrounds.get(name) or self._default_picture())
            for name in PROFILE_NAMES
        }

    def _get_camera_options(self) -> list[dict[str, Any]]:
        return [
            {"value": index, "title": name}
            for index, name in enumerate(self._camera_names)
            if name != OBS_VIRTUAL_CAMERA_NAME
        ]

    def _get_limits(self) -> dict[str, dict[str, float]]:
        return {
            key: {"minimum": minimum, "maximum": maximum, "step": SECONDS_STEP}
            for key, (minimum, maximum) in SECONDS_LIMITS.items()
        }

    settings = Property(dict, _get_settings, notify=settingsChanged)
    pictures = Property(list, _get_pictures, notify=picturesChanged)
    backgroundByProfile = Property(dict, _get_background_by_profile, notify=settingsChanged)
    cameraOptions = Property(list, _get_camera_options, notify=cameraOptionsChanged)
    limits = Property(dict, _get_limits, constant=True)
