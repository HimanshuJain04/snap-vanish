import QtQuick
import QtQuick.Controls

AbstractButton {
    id: button

    property string iconName
    property bool isCurrent: false

    implicitWidth: 52
    implicitHeight: 52
    hoverEnabled: true
    Accessible.name: text
    Accessible.role: Accessible.PageTab

    function fillColor() {
        if (isCurrent)
            return Theme.accentSoft
        if (hovered)
            return Theme.raisedHover
        return "transparent"
    }

    function iconColor() {
        if (isCurrent)
            return Theme.accent
        if (hovered)
            return Theme.text
        return Theme.mutedText
    }

    ToolTip.visible: hovered
    ToolTip.delay: 400
    ToolTip.text: text

    background: Rectangle {
        radius: Theme.radiusMedium
        color: button.fillColor()
        Behavior on color { ColorAnimation { duration: Theme.fast } }
    }

    contentItem: Item {
        Icon {
            anchors.centerIn: parent
            name: button.iconName
            color: button.iconColor()
            Behavior on color { ColorAnimation { duration: Theme.fast } }
        }
    }
}
