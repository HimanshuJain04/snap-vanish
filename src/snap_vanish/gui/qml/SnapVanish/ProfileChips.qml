import QtQuick
import QtQuick.Controls

Column {
    id: chips

    property var profiles: []
    property string current
    readonly property var titles: ({ "meet": "Meet", "teams": "Teams", "discord": "Discord", "zoom": "Zoom" })
    signal chosen(string name)

    spacing: Theme.spacingSmall
    Accessible.role: Accessible.Grouping
    Accessible.name: "Meeting app"

    Text {
        text: "Meeting app"
        color: Theme.mutedText
        font.pixelSize: Theme.captionSize
    }

    Row {
        spacing: Theme.chipGap

        Repeater {
            model: chips.profiles

            AbstractButton {
                id: chip
                required property string modelData
                readonly property bool isCurrent: modelData === chips.current

                implicitHeight: Theme.chipHeight
                implicitWidth: label.implicitWidth + Theme.chipPadding * 2
                hoverEnabled: true
                focusPolicy: Qt.StrongFocus
                Accessible.checkable: true
                Accessible.checked: isCurrent
                text: chips.titles[modelData] || modelData
                Accessible.name: `${text} profile`
                Accessible.role: Accessible.RadioButton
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
                    border.width: Theme.borderWidth
                    Behavior on color { ColorAnimation { duration: Theme.duration(Theme.fast) } }
                    Behavior on border.color { ColorAnimation { duration: Theme.duration(Theme.fast) } }
                    FocusRing { visible: chip.visualFocus; cornerRadius: parent.radius }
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
}
