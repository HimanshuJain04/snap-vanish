import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: control

    property bool isOn: false
    property string caption
    property bool isFormRow: false

    implicitWidth: layout.implicitWidth
    implicitHeight: Math.max(layout.implicitHeight, Theme.switchHeight)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    opacity: enabled ? 1 : Theme.disabledOpacity
    Accessible.name: text
    Accessible.description: caption
    Accessible.role: Accessible.CheckBox
    Accessible.checkable: true
    Accessible.checked: isOn

    background: Item {
        FocusRing { visible: control.visualFocus; cornerRadius: Theme.radiusMedium }
    }

    contentItem: RowLayout {
        id: layout
        spacing: Theme.switchGap

        ColumnLayout {
            spacing: Theme.textLineGap
            Layout.alignment: Qt.AlignVCenter
            Layout.fillWidth: control.isFormRow

            Text {
                Layout.alignment: control.isFormRow ? Qt.AlignLeft : Qt.AlignRight
                text: control.text
                color: Theme.text
                font.pixelSize: Theme.bodySize
                font.weight: Font.Medium
            }
            Text {
                Layout.alignment: control.isFormRow ? Qt.AlignLeft : Qt.AlignRight
                Layout.fillWidth: control.isFormRow
                Layout.maximumWidth: control.isFormRow ? -1 : Theme.switchCaptionWidth
                visible: control.caption.length > 0
                text: control.caption
                color: Theme.mutedText
                font.pixelSize: Theme.captionSize
                elide: control.isFormRow ? Text.ElideNone : Text.ElideRight
                wrapMode: control.isFormRow ? Text.Wrap : Text.NoWrap
                horizontalAlignment: control.isFormRow ? Text.AlignLeft : Text.AlignRight
            }
        }

        Rectangle {
            Layout.alignment: Qt.AlignVCenter
            implicitWidth: Theme.switchTrackWidth
            implicitHeight: Theme.switchTrackHeight
            radius: height / 2
            color: control.isOn ? Theme.accent : Theme.raised
            border.color: control.isOn ? Theme.accent : Theme.switchOffBorder
            border.width: Theme.borderWidth
            Behavior on color { ColorAnimation { duration: Theme.duration(Theme.fast) } }

            Rectangle {
                width: Theme.switchKnobSize
                height: Theme.switchKnobSize
                radius: width / 2
                anchors.verticalCenter: parent.verticalCenter
                x: control.isOn ? parent.width - width - Theme.switchKnobInset : Theme.switchKnobInset
                color: control.isOn ? Theme.textOnAccent : Theme.mutedText
                Behavior on x { NumberAnimation { duration: Theme.duration(Theme.fast); easing.type: Easing.OutCubic } }
            }
        }
    }
}
