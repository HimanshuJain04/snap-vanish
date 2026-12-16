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
    property real step
    signal committed(real value)

    readonly property string rangeText: `${minimum.toFixed(Theme.secondsDecimals)} to ${maximum.toFixed(Theme.secondsDecimals)} seconds.`

    function commit() {
        commitTimer.stop()
        root.committed(slider.value)
        Qt.callLater(() => { slider.value = root.value })
    }

    spacing: Theme.spacingTiny

    Timer {
        id: commitTimer
        interval: Theme.sliderCommitDelay
        onTriggered: root.commit()
    }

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
            text: `${slider.value.toFixed(Theme.secondsDecimals)} s`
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
        Accessible.description: `${value.toFixed(Theme.secondsDecimals)} seconds. ${root.caption} ${root.rangeText}`
        onMoved: commitTimer.restart()
        onPressedChanged: if (!pressed && commitTimer.running) commitTimer.restart()

        Binding on value {
            value: root.value
            when: !slider.pressed && !commitTimer.running
            restoreMode: Binding.RestoreNone
        }

        background: Rectangle {
            x: slider.leftPadding
            y: slider.topPadding + slider.availableHeight / 2 - height / 2
            width: slider.availableWidth
            height: Theme.sliderTrackHeight
            radius: height / 2
            color: Theme.sliderTrack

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
        text: `${root.caption} ${root.rangeText}`
        color: Theme.mutedText
        font.pixelSize: Theme.captionSize
        wrapMode: Text.Wrap
    }
}
