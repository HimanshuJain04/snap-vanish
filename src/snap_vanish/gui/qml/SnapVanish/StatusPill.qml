import QtQuick
import QtQuick.Controls

AbstractButton {
    id: pill

    property string label
    property string linkState
    property string detail

    implicitHeight: 32
    implicitWidth: row.implicitWidth + 24
    hoverEnabled: true
    Accessible.name: label + ": " + detail

    ToolTip.visible: hovered && detail.length > 0
    ToolTip.delay: 300
    ToolTip.text: detail

    onLinkStateChanged: pulse.restart()

    background: Rectangle {
        radius: height / 2
        color: pill.hovered ? Theme.raisedHover : Theme.raised
        border.color: Theme.border
        border.width: 1
        Behavior on color { ColorAnimation { duration: Theme.fast } }
    }

    contentItem: Item {
        Row {
            id: row
            anchors.centerIn: parent
            spacing: Theme.spacingSmall

            Item {
                width: 8
                height: 8
                anchors.verticalCenter: parent.verticalCenter

                Rectangle {
                    id: halo
                    anchors.centerIn: parent
                    width: 8
                    height: 8
                    radius: 4
                    color: Theme.stateColor(pill.linkState)
                    opacity: 0
                }
                Rectangle {
                    anchors.fill: parent
                    radius: 4
                    color: Theme.stateColor(pill.linkState)
                    Behavior on color { ColorAnimation { duration: Theme.normal } }
                }
            }

            Text {
                text: pill.label
                color: Theme.text
                font.pixelSize: Theme.captionSize + 1
                font.weight: Font.Medium
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    ParallelAnimation {
        id: pulse
        NumberAnimation { target: halo; property: "scale"; from: 1; to: 3; duration: Theme.pulse; easing.type: Easing.OutCubic }
        NumberAnimation { target: halo; property: "opacity"; from: 0.6; to: 0; duration: Theme.pulse; easing.type: Easing.OutCubic }
    }
}
