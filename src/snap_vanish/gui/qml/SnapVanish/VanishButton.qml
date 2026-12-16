import QtQuick
import QtQuick.Controls

AbstractButton {
    id: button

    implicitWidth: Theme.vanishWidth
    implicitHeight: Theme.vanishHeight
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    property string disabledReason: "Needs the camera"

    text: "Vanish"
    opacity: enabled ? 1 : Theme.disabledOpacity
    Accessible.name: text
    Accessible.description: enabled ? "Turns you to dust, same as a snap" : disabledReason

    function ripple() {
        if (!Theme.isReducedMotion)
            rippleAnimation.restart()
    }

    function fillColor() {
        if (pressed)
            return Theme.accentPressed
        if (hovered)
            return Theme.accentHover
        return Theme.accent
    }

    onClicked: ripple()

    Rectangle {
        id: ring
        anchors.fill: parent
        radius: height / 2
        color: "transparent"
        border.color: Theme.accent
        border.width: Theme.rippleWidth
        opacity: 0
    }

    ParallelAnimation {
        id: rippleAnimation
        NumberAnimation { target: ring; property: "scale"; from: 1; to: Theme.rippleScale; duration: Theme.ripple; easing.type: Easing.OutCubic }
        NumberAnimation { target: ring; property: "opacity"; from: Theme.rippleOpacity; to: 0; duration: Theme.ripple; easing.type: Easing.OutCubic }
    }

    background: Rectangle {
        radius: height / 2
        color: button.fillColor()
        scale: button.pressed && !Theme.isReducedMotion ? Theme.pressScale : 1
        Behavior on scale { NumberAnimation { duration: Theme.duration(Theme.fast) } }
        Behavior on color { ColorAnimation { duration: Theme.duration(Theme.fast) } }
        FocusRing { visible: button.visualFocus; cornerRadius: parent.radius }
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
