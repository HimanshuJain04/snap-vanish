import QtQuick
import QtQuick.Controls

Column {
    id: chips

    property string label
    property var options: []
    property var current
    signal chosen(var value)

    spacing: Theme.spacingSmall
    Accessible.role: Accessible.Grouping
    Accessible.name: label

    Text {
        visible: chips.label.length > 0
        text: chips.label
        color: Theme.mutedText
        font.pixelSize: Theme.captionSize
    }

    Flow {
        width: parent.width > 0 ? parent.width : implicitWidth
        spacing: Theme.chipGap

        Repeater {
            model: chips.options

            AbstractButton {
                id: chip
                required property var modelData
                readonly property bool isCurrent: modelData.value === chips.current

                implicitHeight: Theme.chipHeight
                implicitWidth: label.implicitWidth + Theme.chipPadding * 2
                hoverEnabled: true
                focusPolicy: Qt.StrongFocus
                text: modelData.title
                Accessible.name: text
                Accessible.role: Accessible.RadioButton
                Accessible.checkable: true
                Accessible.checked: isCurrent
                onClicked: chips.chosen(modelData.value)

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
