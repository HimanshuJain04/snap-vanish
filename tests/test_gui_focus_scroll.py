import time

from PySide6.QtCore import QByteArray
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow
from PySide6.QtQuickControls2 import QQuickStyle

from snap_vanish.gui.main import CONTROLS_STYLE, QML_IMPORT_DIRECTORY

SCROLL_WINDOW = b"""
import QtQuick
import QtQuick.Controls
import SnapVanish

Window {
    id: root
    width: 300
    height: 200
    visible: true

    FocusScroller {
        flickable: scroller.contentItem
        window: root
    }

    ScrollView {
        id: scroller
        objectName: "scroller"
        anchors.fill: parent

        Column {
            Repeater {
                model: 20
                SecondaryButton {
                    required property int index
                    objectName: `button${index}`
                    text: `Button ${index}`
                }
            }
        }
    }
}
"""
SETTLE_SECONDS = 0.3


def find_item(item: QQuickItem, name: str) -> QQuickItem | None:
    for child in item.childItems():
        if child.objectName() == name:
            return child
        found = find_item(child, name)
        if found is not None:
            return found
    return None


def test_focusing_a_control_below_the_fold_scrolls_it_into_view(
    qt_application: QGuiApplication,
) -> None:
    if QQuickStyle.name() != CONTROLS_STYLE:
        QQuickStyle.setStyle(CONTROLS_STYLE)
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(QML_IMPORT_DIRECTORY))
    engine.loadData(QByteArray(SCROLL_WINDOW))
    window = engine.rootObjects()[0]
    assert isinstance(window, QQuickWindow)
    window.requestActivate()
    last = find_item(window.contentItem(), "button19")
    scroller = find_item(window.contentItem(), "scroller")
    assert isinstance(last, QQuickItem)
    assert scroller is not None

    last.forceActiveFocus()
    deadline = time.monotonic() + SETTLE_SECONDS
    while time.monotonic() < deadline:
        qt_application.processEvents()
    flickable = scroller.property("contentItem")

    assert flickable.property("contentY") > 0
    engine.deleteLater()
