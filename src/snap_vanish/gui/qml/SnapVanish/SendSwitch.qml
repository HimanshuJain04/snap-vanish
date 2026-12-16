import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AbstractButton {
    id: control

    property bool isOn: false
    property string caption

    implicitWidth: layout.implicitWidth
    implicitHeight: Math.max(layout.implicitHeight, Theme.switchHeight)
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    opacity: enabled ? 1 : Theme.disabledOpacity
    text: "Send to meetings"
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

            Text {
                Layout.alignment: Qt.AlignRight
                text: control.text
                color: Theme.text
                font.pixelSize: Theme.bodySize
                font.weight: Font.Medium
            }
            Text {
                Layout.alignment: Qt.AlignRight
                Layout.maximumWidth: Theme.switchCaptionWidth
                visible: control.caption.length > 0
                text: control.caption
                color: Theme.mutedText
                font.pixelSize: Theme.captionSize
                elide: Text.ElideRight
                horizontalAlignment: Text.AlignRight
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
