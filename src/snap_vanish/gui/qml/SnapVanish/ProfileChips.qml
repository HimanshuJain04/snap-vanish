import QtQuick
import QtQuick.Controls

Row {
    id: chips

    property var profiles: []
    property string current
    readonly property var titles: ({ "meet": "Meet", "teams": "Teams", "discord": "Discord", "zoom": "Zoom" })
    signal chosen(string name)

    spacing: 6

    Repeater {
        model: chips.profiles

        AbstractButton {
            id: chip
            required property string modelData
            readonly property bool isCurrent: modelData === chips.current

            implicitHeight: 34
            implicitWidth: label.implicitWidth + 28
            hoverEnabled: true
            text: chips.titles[modelData] || modelData
            Accessible.name: text + " profile"
            Accessible.role: Accessible.RadioButton
            Accessible.checked: isCurrent
            onClicked: chips.chosen(modelData)

            function fillColor() {
                if (isCurrent)
                    return Theme.accentSoft
                if (hovered)
                    return Theme.raisedHover
                return Theme.raised
            }

            background: Rectangle {
                radius: height / 2
                color: chip.fillColor()
                border.color: chip.isCurrent ? Theme.accent : Theme.border
                border.width: 1
                Behavior on color { ColorAnimation { duration: Theme.fast } }
                Behavior on border.color { ColorAnimation { duration: Theme.fast } }
            }

            contentItem: Text {
                id: label
                text: chip.text
                color: chip.isCurrent ? Theme.accent : Theme.text
                font.pixelSize: Theme.bodySize
                font.weight: chip.isCurrent ? Font.DemiBold : Font.Normal
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
        }
    }
}
