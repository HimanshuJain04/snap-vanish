import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import QtMultimedia

Rectangle {
    id: panel

    property var status: ({})
    readonly property bool isCameraOk: status.camera === "ok"
    readonly property var effectTitles: ({
        "live": "Live",
        "dissolving": "Dissolving",
        "gone": "Gone",
        "returning": "Returning"
    })
    readonly property alias videoSink: video.videoSink
    signal setupRequested()

    radius: Theme.radiusLarge
    color: Theme.surface
    border.color: Theme.border
    border.width: 1

    VideoOutput {
        id: video
        anchors.fill: parent
        anchors.margins: 1
        fillMode: VideoOutput.PreserveAspectFit
        layer.enabled: true
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: mask
            maskThresholdMin: 0.5
            maskSpreadAtMin: 1.0
        }
    }

    Item {
        id: mask
        anchors.fill: video
        layer.enabled: true
        visible: false

        Rectangle {
            x: video.contentRect.x
            y: video.contentRect.y
            width: video.contentRect.width
            height: video.contentRect.height
            radius: Theme.radiusLarge - 2
        }
    }

    Rectangle {
        id: stateChip
        x: video.contentRect.x + Theme.spacing
        y: video.contentRect.y + video.contentRect.height - height - Theme.spacing
        visible: panel.isCameraOk
        height: 28
        width: stateRow.implicitWidth + 22
        radius: height / 2
        color: Theme.scrim

        Row {
            id: stateRow
            anchors.centerIn: parent
            spacing: 6

            Rectangle {
                width: 7
                height: 7
                radius: 3.5
                anchors.verticalCenter: parent.verticalCenter
                color: panel.status.effectState === "live" ? Theme.ok : Theme.accent
            }
            Text {
                text: panel.effectTitles[panel.status.effectState] || ""
                color: Theme.text
                font.pixelSize: Theme.captionSize + 1
                font.weight: Font.Medium
            }
        }
    }

    Text {
        x: video.contentRect.x + video.contentRect.width - width - Theme.spacing
        y: video.contentRect.y + Theme.spacing
        visible: panel.isCameraOk
        text: (panel.status.cameraFps || 0) + " fps"
        color: Theme.mutedText
        font.pixelSize: Theme.captionSize
        style: Text.Raised
        styleColor: Theme.background
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: 1
        radius: Theme.radiusLarge
        color: Theme.scrim
        opacity: panel.isCameraOk ? 0 : 1
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.normal } }

        Column {
            anchors.centerIn: parent
            width: Math.min(parent.width - 48, 420)
            spacing: Theme.spacingSmall

            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: panel.status.error ? "snap-vanish stopped" : "Camera unavailable"
                color: Theme.text
                font.pixelSize: Theme.headingSize + 3
                font.weight: Font.DemiBold
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: panel.status.cameraDetail || "Starting the camera"
                color: Theme.mutedText
                font.pixelSize: Theme.bodySize
                wrapMode: Text.Wrap
            }
            Item { width: 1; height: Theme.spacingSmall }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: !panel.status.error
                text: "Open the setup guide"
                onClicked: panel.setupRequested()
            }
        }
    }
}
