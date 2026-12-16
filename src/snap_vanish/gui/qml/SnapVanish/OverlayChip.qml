import QtQuick

Rectangle {
    id: chip

    property string text
    property color dotColor: "transparent"
    readonly property bool hasDot: dotColor.a > 0

    height: Theme.overlayChipHeight
    width: row.implicitWidth + Theme.overlayChipPadding * 2
    radius: height / 2
    color: Theme.scrim

    Row {
        id: row
        anchors.centerIn: parent
        spacing: Theme.spacingTiny * 1.5

        Rectangle {
            visible: chip.hasDot
            width: Theme.overlayDotSize
            height: Theme.overlayDotSize
            radius: width / 2
            anchors.verticalCenter: parent.verticalCenter
            color: chip.dotColor
        }
        Text {
            text: chip.text
            color: Theme.text
            font.pixelSize: Theme.labelSize
            font.weight: Font.Medium
        }
    }
}
