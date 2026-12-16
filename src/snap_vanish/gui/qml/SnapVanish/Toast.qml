import QtQuick

Rectangle {
    id: toast

    property string message

    function show(text) {
        message = text
        hideTimer.restart()
    }

    anchors.horizontalCenter: parent.horizontalCenter
    anchors.bottom: parent.bottom
    anchors.bottomMargin: Theme.toastMargin
    width: Math.min(label.implicitWidth + Theme.bannerPadding * 2, parent.width - Theme.toastMargin * 2)
    height: label.implicitHeight + Theme.bannerVerticalPadding * 2
    radius: Theme.radiusMedium
    color: Theme.raised
    border.color: Theme.tint(Theme.danger, Theme.tintBorderAlpha)
    border.width: Theme.borderWidth
    opacity: hideTimer.running ? 1 : 0
    visible: opacity > 0
    Accessible.role: Accessible.AlertMessage
    Accessible.name: message
    Behavior on opacity { NumberAnimation { duration: Theme.duration(Theme.normal) } }

    Timer {
        id: hideTimer
        interval: Theme.toastVisibleMilliseconds
    }

    Text {
        id: label
        anchors.centerIn: parent
        width: Math.min(implicitWidth, toast.parent.width - Theme.toastMargin * 2 - Theme.bannerPadding * 2)
        text: toast.message
        color: Theme.text
        font.pixelSize: Theme.bodySize
        wrapMode: Text.Wrap
        horizontalAlignment: Text.AlignHCenter
    }
}
