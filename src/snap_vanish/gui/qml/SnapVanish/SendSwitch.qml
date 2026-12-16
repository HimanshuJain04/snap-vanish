import QtQuick
import QtQuick.Controls

AbstractButton {
    id: control

    property bool isOn: false
    property string detail

    implicitWidth: 230
    implicitHeight: 48
    hoverEnabled: true
    text: "Send to meetings"
    Accessible.name: text
    Accessible.role: Accessible.CheckBox
    Accessible.checked: isOn

    contentItem: Item {
        Rectangle {
            id: track
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            width: 44
            height: 26
            radius: height / 2
            color: control.isOn ? Theme.accent : Theme.raised
            border.color: control.isOn ? Theme.accent : Theme.border
            border.width: 1
            Behavior on color { ColorAnimation { duration: Theme.fast } }

            Rectangle {
                width: 20
                height: 20
                radius: 10
                anchors.verticalCenter: parent.verticalCenter
                x: control.isOn ? parent.width - width - 3 : 3
                color: control.isOn ? Theme.textOnAccent : Theme.mutedText
                Behavior on x { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
            }
        }

        Column {
            anchors.right: track.left
            anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            spacing: 2

            Text {
                anchors.right: parent.right
                text: control.text
                color: Theme.text
                font.pixelSize: Theme.bodySize
                font.weight: Font.Medium
            }
            Text {
                anchors.right: parent.right
                width: Math.min(implicitWidth, 260)
                text: control.detail
                color: Theme.mutedText
                font.pixelSize: Theme.captionSize
                elide: Text.ElideRight
                horizontalAlignment: Text.AlignRight
            }
        }
    }
}
