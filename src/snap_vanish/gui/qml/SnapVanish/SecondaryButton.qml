import QtQuick
import QtQuick.Controls

AbstractButton {
    id: button

    implicitHeight: Theme.secondaryButtonHeight
    implicitWidth: label.implicitWidth + Theme.secondaryButtonPadding * 2
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: text

    background: Rectangle {
        radius: height / 2
        color: button.hovered ? Theme.raisedHover : Theme.raised
        border.color: Theme.switchOffBorder
        border.width: Theme.borderWidth
        Behavior on color { ColorAnimation { duration: Theme.duration(Theme.fast) } }
        FocusRing { visible: button.visualFocus; cornerRadius: parent.radius }
    }

    contentItem: Text {
        id: label
        text: button.text
        color: Theme.text
        font.pixelSize: Theme.labelSize
        font.weight: Font.Medium
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
}
