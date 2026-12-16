import QtQuick

Rectangle {
    id: banner

    property string message
    property color tone: Theme.warning

    implicitHeight: message.length > 0 ? content.implicitHeight + 20 : 0
    visible: message.length > 0
    radius: Theme.radiusMedium
    color: Qt.rgba(tone.r, tone.g, tone.b, 0.12)
    border.color: Qt.rgba(tone.r, tone.g, tone.b, 0.4)
    border.width: 1

    Row {
        id: content
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        spacing: 10

        Rectangle {
            width: 8
            height: 8
            radius: 4
            color: banner.tone
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            width: parent.width - 18
            text: banner.message
            color: Theme.text
            font.pixelSize: Theme.bodySize
            wrapMode: Text.Wrap
        }
    }
}
