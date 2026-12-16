import QtQuick
import QtQuick.Controls

Column {
    id: chips

    property string label
    property string accessibleName
    property var options: []
    property var current
    property bool isWrapping: false
    signal chosen(var value)

    readonly property real labelBlockHeight: labelText.visible ? labelText.height + spacing : 0
    readonly property bool hasCurrent: options.some((option) => option.value === current)

    function choose(index) {
        const wrapped = (index + options.length) % options.length
        chosen(options[wrapped].value)
        const chip = layout.item ? layout.item.chipAt(wrapped) : null
        if (chip)
            chip.forceActiveFocus(Qt.TabFocusReason)
    }

    spacing: Theme.spacingSmall
    Accessible.role: Accessible.Grouping
    Accessible.name: accessibleName || label

    Text {
        id: labelText
        visible: chips.label.length > 0
        text: chips.label
        color: Theme.mutedText
        font.pixelSize: Theme.captionSize
    }

    Loader {
        id: layout
        width: chips.isWrapping ? chips.width : implicitWidth
        sourceComponent: chips.isWrapping ? wrappingRow : singleRow
    }

    Component {
        id: singleRow
        Row {
            function chipAt(index) { return rowRepeater.itemAt(index) }
            spacing: Theme.chipGap
            Repeater { id: rowRepeater; model: chips.options; delegate: chipDelegate }
        }
    }

    Component {
        id: wrappingRow
        Flow {
            function chipAt(index) { return flowRepeater.itemAt(index) }
            width: chips.width
            spacing: Theme.chipGap
            Repeater { id: flowRepeater; model: chips.options; delegate: chipDelegate }
        }
    }

    Component {
        id: chipDelegate

        AbstractButton {
            id: chip
            required property int index
            required property var modelData
            readonly property bool isCurrent: modelData.value === chips.current

            implicitHeight: Theme.chipHeight
            implicitWidth: label.implicitWidth + Theme.chipPadding * 2
            hoverEnabled: true
            focusPolicy: Qt.StrongFocus
            activeFocusOnTab: isCurrent || (!chips.hasCurrent && index === 0)
            text: modelData.title
            Keys.onRightPressed: chips.choose(index + 1)
            Keys.onDownPressed: chips.choose(index + 1)
            Keys.onLeftPressed: chips.choose(index - 1)
            Keys.onUpPressed: chips.choose(index - 1)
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
