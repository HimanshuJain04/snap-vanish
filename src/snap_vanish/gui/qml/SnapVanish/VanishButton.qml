import QtQuick
import QtQuick.Controls

AbstractButton {
    id: button

    implicitWidth: 168
    implicitHeight: 48
    hoverEnabled: true
    text: "Vanish"
    Accessible.name: "Vanish now, same as a snap"

    function ripple() {
        rippleAnimation.restart()
    }

    onClicked: ripple()

    Rectangle {
        id: ring
        anchors.centerIn: parent
        width: parent.width
        height: parent.height
        radius: height / 2
        color: "transparent"
        border.color: Theme.accent
        border.width: 2
        opacity: 0
    }

    ParallelAnimation {
        id: rippleAnimation
        NumberAnimation { target: ring; property: "scale"; from: 1; to: 1.35; duration: Theme.ripple; easing.type: Easing.OutCubic }
        NumberAnimation { target: ring; property: "opacity"; from: 0.9; to: 0; duration: Theme.ripple; easing.type: Easing.OutCubic }
    }

    background: Rectangle {
        radius: height / 2
        color: button.pressed ? Theme.accentPressed : Theme.accent
        scale: button.pressed ? 0.97 : 1
        Behavior on scale { NumberAnimation { duration: Theme.fast } }
        Behavior on color { ColorAnimation { duration: Theme.fast } }
    }

    contentItem: Text {
        text: button.text
        color: Theme.textOnAccent
        font.pixelSize: Theme.headingSize
        font.weight: Font.DemiBold
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
}
