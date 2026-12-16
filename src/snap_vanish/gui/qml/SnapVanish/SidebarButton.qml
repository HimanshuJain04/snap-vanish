import QtQuick
import QtQuick.Controls

AbstractButton {
    id: button

    property string iconName
    property bool isCurrent: false

    implicitWidth: Theme.sidebarButtonWidth
    implicitHeight: Theme.sidebarButtonHeight
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: text
    Accessible.role: Accessible.PageTab
    Accessible.selected: isCurrent

    function fillColor() {
        if (isCurrent)
            return Theme.accentSoft
        if (hovered)
            return Theme.raisedHover
        return "transparent"
    }

    function inkColor() {
        if (isCurrent)
            return Theme.accent
        if (hovered)
            return Theme.text
        return Theme.mutedText
    }

    background: Rectangle {
        radius: Theme.radiusMedium
        color: button.fillColor()
        Behavior on color { ColorAnimation { duration: Theme.duration(Theme.fast) } }
        FocusRing { visible: button.visualFocus; cornerRadius: parent.radius }
    }

    contentItem: Item {
        Column {
            anchors.centerIn: parent
            spacing: Theme.spacingTiny

            Icon {
                anchors.horizontalCenter: parent.horizontalCenter
                name: button.iconName
                color: button.inkColor()
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: button.text
                color: button.inkColor()
                font.pixelSize: Theme.sidebarLabelSize
                font.weight: button.isCurrent ? Font.DemiBold : Font.Normal
            }
        }
    }
}
