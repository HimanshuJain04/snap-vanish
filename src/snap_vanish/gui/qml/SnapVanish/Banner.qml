import QtQuick

Rectangle {
    id: banner

    property string message
    property color tone: Theme.warning

    implicitHeight: message.length > 0 ? content.implicitHeight + Theme.bannerPadding * 1.5 : 0
    visible: message.length > 0
    radius: Theme.radiusMedium
    color: Theme.tint(tone, Theme.tintAlpha)
    border.color: Theme.tint(tone, Theme.tintBorderAlpha)
    border.width: Theme.borderWidth
    Accessible.role: Accessible.AlertMessage
    Accessible.name: message

    Row {
        id: content
        anchors.verticalCenter: parent.verticalCenter
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: Theme.bannerPadding
        anchors.rightMargin: Theme.bannerPadding
        spacing: Theme.spacingSmall + Theme.spacingTiny / 2

        Rectangle {
            width: Theme.bannerDotSize
            height: Theme.bannerDotSize
            radius: width / 2
            color: banner.tone
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            width: parent.width - Theme.bannerDotSize - parent.spacing
            text: banner.message
            color: Theme.text
            font.pixelSize: Theme.bodySize
            wrapMode: Text.Wrap
        }
    }
}
