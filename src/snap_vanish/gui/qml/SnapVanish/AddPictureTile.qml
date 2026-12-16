import QtQuick
import QtQuick.Controls

AbstractButton {
    id: tile

    implicitWidth: Theme.thumbnailWidth
    implicitHeight: Theme.thumbnailHeight
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    text: "Add pictures"
    Accessible.name: text
    Accessible.description: "PNG or JPEG. You can also drop files on this page."

    background: Rectangle {
        radius: Theme.radiusMedium
        color: tile.hovered ? Theme.raisedHover : Theme.surface
        border.color: tile.hovered ? Theme.accent : Theme.switchOffBorder
        border.width: Theme.borderWidth
        Behavior on color { ColorAnimation { duration: Theme.duration(Theme.fast) } }
        FocusRing { visible: tile.visualFocus; cornerRadius: parent.radius }
    }

    contentItem: Column {
        anchors.centerIn: parent
        spacing: Theme.spacingTiny

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Theme.addGlyph
            color: tile.hovered ? Theme.accent : Theme.mutedText
            font.pixelSize: Theme.addTileIconSize
            font.weight: Font.Light
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: tile.text
            color: Theme.text
            font.pixelSize: Theme.labelSize
            font.weight: Font.Medium
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "or drop PNG and JPEG files here"
            color: Theme.mutedText
            font.pixelSize: Theme.captionSize
        }
    }
}
