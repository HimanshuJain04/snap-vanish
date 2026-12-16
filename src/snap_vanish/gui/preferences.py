from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol, TypeGuard

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtMultimedia import QMediaDevices

from snap_vanish.backgrounds import display_name, import_picture, list_pictures, remove_picture
from snap_vanish.compositing import (
    BACKGROUNDS_DIRECTORY,
    BUNDLED_BACKGROUND_PATH,
    default_background_path,
)
from snap_vanish.errors import SetupError
from snap_vanish.settings import MILLISECONDS_PER_SECOND, PROFILE_NAMES, Settings, save_settings
from snap_vanish.timeline import EffectTimings
from snap_vanish.virtual_camera import OBS_VIRTUAL_CAMERA_NAME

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
WIDTH_BY_HEIGHT = {720: 1280, 1080: 1920}
BUNDLED_PICTURE_NAME = "Clouds"


class SettingsCommands(Protocol):
    def apply_settings(self, settings: Settings) -> None: ...


def list_camera_names() -> list[str]:
    """Camera names in the order macOS lists them, which OpenCV's indexes follow."""
    return [device.description() for device in QMediaDevices.videoInputs()]


def url_of(path: Path) -> str:
    return QUrl.fromLocalFile(str(path)).toString()


def path_of(url: str) -> Path:
    return Path(QUrl(url).toLocalFile())


def is_number(value: object) -> TypeGuard[int | float]:
    return isinstance(value, int | float) and not isinstance(value, bool)


class Preferences(QObject):
    """Saved choices the Backgrounds and Settings pages edit; every change saves and applies."""

    settingsChanged = Signal()
    picturesChanged = Signal()
    toast = Signal(str)

    def __init__(
        self,
        engine: SettingsCommands,
        settings: Settings,
        save: Callable[[Settings], None] = save_settings,
        library: Path = BACKGROUNDS_DIRECTORY,
        camera_names: Callable[[], list[str]] = list_camera_names,
    ) -> None:
        super().__init__()
        self._engine = engine
        self._settings = settings
        self._save = save
        self._library = library
        self._camera_names = camera_names()

    @Slot(str, list)
    def importPictures(self, profile: str, urls: list[str]) -> None:
        imported: Path | None = None
        for url in urls:
            try:
                imported = import_picture(path_of(url), self._library)
            except SetupError as error:
                self.toast.emit(str(error))
        self.picturesChanged.emit()
        if imported is not None:
            self._commit(self._with_background(profile, imported))

    @Slot(str)
    def removePicture(self, url: str) -> None:
        picture = path_of(url)
        try:
            remove_picture(picture, self._library)
        except SetupError as error:
            self.toast.emit(str(error))
            return
        self.picturesChanged.emit()
        remaining = {
            name: path for name, path in self._settings.backgrounds.items() if path != picture
        }
        if remaining != dict(self._settings.backgrounds):
            self._commit(replace(self._settings, backgrounds=remaining))

    @Slot(str, str)
    def setBackground(self, profile: str, url: str) -> None:
        self._commit(self._with_background(profile, path_of(url)))

    @Slot(str, "QVariant")
    def updateSetting(self, key: str, value: object) -> None:
        try:
            updated = self._settings_with(key, value)
        except ValueError as error:
            self.toast.emit(str(error))
            return
        self._commit(updated)

    def _with_background(self, profile: str, picture: Path) -> Settings:
        backgrounds = dict(self._settings.backgrounds)
        if picture == BUNDLED_BACKGROUND_PATH:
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
            if not is_number(value) or int(value) not in camera_indexes:
                raise ValueError(f"There is no camera number {value}")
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

    def _commit(self, settings: Settings) -> None:
        try:
            self._save(settings)
        except SetupError as error:
            self.toast.emit(str(error))
            return
        self._settings = settings
        self._engine.apply_settings(settings)
        self.settingsChanged.emit()

    def _get_settings(self) -> dict[str, Any]:
        timings: EffectTimings = self._settings.timings
        return {
            "cameraIndex": self._settings.camera_index,
            "height": self._settings.height,
            "dissolveSeconds": timings.dissolve_ms / MILLISECONDS_PER_SECOND,
            "goneSeconds": timings.gone_ms / MILLISECONDS_PER_SECOND,
            "returnSeconds": timings.return_ms / MILLISECONDS_PER_SECOND,
            "sendOnLaunch": self._settings.should_send_on_launch,
        }

    def _get_pictures(self) -> list[dict[str, Any]]:
        bundled = {
            "url": url_of(BUNDLED_BACKGROUND_PATH),
            "name": BUNDLED_PICTURE_NAME,
            "isRemovable": False,
        }
        imported = [
            {"url": url_of(path), "name": display_name(path), "isRemovable": True}
            for path in list_pictures(self._library)
        ]
        return [bundled, *imported]

    def _get_background_by_profile(self) -> dict[str, str]:
        return {
            name: url_of(self._settings.backgrounds.get(name) or default_background_path())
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
    cameraOptions = Property(list, _get_camera_options, constant=True)
    limits = Property(dict, _get_limits, constant=True)
