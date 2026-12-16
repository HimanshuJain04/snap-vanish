import time
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QByteArray, QMetaObject, QObject, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from snap_vanish.compositing import BUNDLED_BACKGROUND_PATH
from snap_vanish.errors import SetupError
from snap_vanish.gui.main import CONTROLS_STYLE, QML_IMPORT_DIRECTORY
from snap_vanish.gui.preferences import Preferences
from snap_vanish.settings import Settings

TOAST_WINDOW = b"""
import QtQuick
import SnapVanish

Window {
    id: root
    required property var preferences
    width: 800
    height: 300
    visible: true

    Toast {
        id: toast
        objectName: "toast"
        onUndoRequested: root.preferences.undoRemoval()
        onDismissed: (wasUndoable) => { if (wasUndoable) root.preferences.finishRemoval() }
    }

    Connections {
        target: root.preferences
        function onToast(message, canUndo) { toast.show(message, canUndo) }
    }
}
"""
SETTLE_SECONDS = 0.6
SHORT_TOAST_MILLISECONDS = 200


class IgnoredEngine:
    def apply_settings(self, settings: Settings) -> None:
        return None


def write_picture(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), np.full((8, 8, 3), 90, dtype=np.uint8))
    return path


def settle(application: QGuiApplication) -> None:
    deadline = time.monotonic() + SETTLE_SECONDS
    while time.monotonic() < deadline:
        application.processEvents()


def open_toast_window(
    preferences: Preferences,
) -> tuple[QQmlApplicationEngine, QObject, QObject]:
    if QQuickStyle.name() != CONTROLS_STYLE:
        QQuickStyle.setStyle(CONTROLS_STYLE)
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(QML_IMPORT_DIRECTORY))
    engine.setInitialProperties({"preferences": preferences})
    engine.loadData(QByteArray(TOAST_WINDOW))
    window = engine.rootObjects()[0]
    toast = window.findChild(QObject, "toast")
    assert toast is not None
    return engine, window, toast


def make_preferences(tmp_path: Path) -> Preferences:
    return Preferences(
        IgnoredEngine(),
        Settings(),
        save=lambda settings: None,
        library=tmp_path / "library",
        camera_names=list,
        default_picture=lambda: BUNDLED_BACKGROUND_PATH,
    )


def test_removing_a_second_picture_keeps_it_until_its_own_toast_ends(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    preferences = make_preferences(tmp_path)
    engine, _, _ = open_toast_window(preferences)
    first = write_picture(tmp_path / "library" / "first-1a2b3c4d.png")
    second = write_picture(tmp_path / "library" / "second-5e6f7a8b.png")

    preferences.removePicture(QUrl.fromLocalFile(str(first)).toString())
    preferences.removePicture(QUrl.fromLocalFile(str(second)).toString())
    preferences.undoRemoval()
    settle(qt_application)

    assert not first.exists()
    assert second.exists()
    assert len(preferences.property("pictures")) == 2
    engine.deleteLater()


def test_pausing_the_toast_keeps_it_on_screen_until_resumed(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    preferences = make_preferences(tmp_path)
    engine, window, toast = open_toast_window(preferences)
    toast.setProperty("minimumVisibleMilliseconds", SHORT_TOAST_MILLISECONDS)
    toast.setProperty("millisecondsPerCharacter", 0)
    picture = write_picture(tmp_path / "library" / "beach-1a2b3c4d.png")
    preferences.removePicture(QUrl.fromLocalFile(str(picture)).toString())

    toast.setProperty("isPaused", True)
    settle(qt_application)
    is_shown_while_paused = toast.property("isShown")
    toast.setProperty("isPaused", False)
    settle(qt_application)

    assert is_shown_while_paused is True
    assert toast.property("isShown") is False
    assert not picture.exists()
    assert window is not None
    engine.deleteLater()


def test_a_failed_undo_keeps_its_error_on_screen(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    saves: list[Settings] = []
    is_failing = [False]

    def save(settings: Settings) -> None:
        if is_failing[0]:
            raise SetupError("disk full")
        saves.append(settings)

    preferences = Preferences(
        IgnoredEngine(),
        Settings(),
        save=save,
        library=tmp_path / "library",
        camera_names=list,
        default_picture=lambda: BUNDLED_BACKGROUND_PATH,
    )
    engine, window, toast = open_toast_window(preferences)
    picture = write_picture(tmp_path / "library" / "beach-1a2b3c4d.png")
    preferences.setBackground("zoom", QUrl.fromLocalFile(str(picture)).toString())
    preferences.removePicture(QUrl.fromLocalFile(str(picture)).toString())
    is_failing[0] = True

    QMetaObject.invokeMethod(toast, "undo")
    qt_application.processEvents()

    assert toast.property("isShown") is True
    assert "Couldn't save" in toast.property("message")
    assert window is not None
    engine.deleteLater()


def test_an_error_toast_ends_the_undo_window_of_the_one_it_replaces(
    qt_application: QGuiApplication, tmp_path: Path
) -> None:
    preferences = make_preferences(tmp_path)
    engine, window, toast = open_toast_window(preferences)
    picture = write_picture(tmp_path / "library" / "beach-1a2b3c4d.png")
    preferences.removePicture(QUrl.fromLocalFile(str(picture)).toString())

    preferences.importPictures("meet", ["https://example.com/sky.png"])
    qt_application.processEvents()

    assert not picture.exists()
    assert toast.property("canUndo") is False
    assert window is not None
    engine.deleteLater()
