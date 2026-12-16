import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root

    property string title
    property string caption
    property real value
    property real minimum
    property real maximum
    property real step: 0.1
    signal committed(real value)

    spacing: Theme.spacingTiny

    RowLayout {
        Layout.fillWidth: true

        Text {
            text: root.title
            color: Theme.text
            font.pixelSize: Theme.bodySize
            font.weight: Font.Medium
        }
        Item { Layout.fillWidth: true }
        Text {
            text: `${slider.value.toFixed(1)} s`
            color: Theme.accent
            font.pixelSize: Theme.bodySize
            font.weight: Font.DemiBold
            font.features: { "tnum": 1 }
        }
    }

    Slider {
        id: slider
        Layout.fillWidth: true
        implicitHeight: Theme.sliderHeight
        from: root.minimum
        to: root.maximum
        stepSize: root.step
        snapMode: Slider.SnapAlways
        focusPolicy: Qt.StrongFocus
        Accessible.name: root.title
        onPressedChanged: if (!pressed) root.committed(value)
        onMoved: if (!pressed) root.committed(value)

        Binding on value {
            value: root.value
            when: !slider.pressed
        }

        background: Rectangle {
            x: slider.leftPadding
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: slider.availableWidth
            height: Theme.sliderTrackHeight
            radius: height / 2
            color: Theme.raised

            Rectangle {
                width: slider.visualPosition * parent.width
                height: parent.height
                radius: parent.radius
                color: Theme.accent
            }
        }

        handle: Rectangle {
            x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: Theme.sliderHandleSize
            height: Theme.sliderHandleSize
            radius: width / 2
            color: slider.pressed ? Theme.accentPressed : Theme.text
            border.color: Theme.accent
            border.width: Theme.focusRingWidth
            FocusRing { visible: slider.visualFocus; cornerRadius: parent.radius }
        }
    }

    Text {
        Layout.fillWidth: true
        visible: root.caption.length > 0
        text: root.caption
        color: Theme.mutedText
        font.pixelSize: Theme.captionSize
        wrapMode: Text.Wrap
    }
}
