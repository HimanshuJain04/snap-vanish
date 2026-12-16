import time

from PySide6.QtCore import QByteArray, QObject, Qt
from PySide6.QtGui import QGuiApplication, QWindow
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest

from snap_vanish.gui.main import CONTROLS_STYLE, QML_IMPORT_DIRECTORY

SLIDER_WINDOW = b"""
import QtQuick
import SnapVanish

Window {
    id: root
    width: 400
    height: 120
    visible: true
    property var committedValues: []
    property real storedValue: 2.0

    LabeledSlider {
        objectName: "slider"
        anchors.fill: parent
        title: "Gone"
        value: root.storedValue
        minimum: 1
        maximum: 6
        step: 0.1
        onCommitted: (seconds) => root.committedValues = root.committedValues.concat([seconds])
    }
}
"""
COMMIT_WAIT_SECONDS = 0.8


def press_right_and_wait(application: QGuiApplication, window: QWindow, times: int) -> None:
    for _ in range(times):
        QTest.keyClick(window, Qt.Key.Key_Right)
    deadline = time.monotonic() + COMMIT_WAIT_SECONDS
    while time.monotonic() < deadline:
        application.processEvents()


def test_arrow_keys_step_from_the_shown_value_and_save_once(
    qt_application: QGuiApplication,
) -> None:
    if QQuickStyle.name() != CONTROLS_STYLE:
        QQuickStyle.setStyle(CONTROLS_STYLE)
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(QML_IMPORT_DIRECTORY))
    engine.loadData(QByteArray(SLIDER_WINDOW))
    window = engine.rootObjects()[0]
    assert isinstance(window, QWindow)
    slider = window.findChild(QObject, "slider")
    assert slider is not None
    window.requestActivate()
    qt_application.processEvents()
    for child in slider.findChildren(QObject):
        if isinstance(child, QQuickItem) and child.inherits("QQuickSlider"):
            child.forceActiveFocus()

    press_right_and_wait(qt_application, window, times=3)

    committed = [round(value, 1) for value in window.property("committedValues").toVariant()]
    assert committed == [2.3]
    engine.deleteLater()
