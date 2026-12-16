import QtQuick
import QtQuick.Effects
import QtMultimedia

Rectangle {
    id: panel

    property var status: ({})
    readonly property bool isStarting: status.camera === undefined
    readonly property bool isStopped: (status.error || "").length > 0
    readonly property bool isCameraOk: status.camera === "ok" && !isStopped
    readonly property var effectTitles: ({
        "live": "On camera",
        "dissolving": "Dissolving",
        "gone": "Gone",
        "returning": "Returning"
    })
    readonly property alias videoSink: video.videoSink
    signal openLogRequested()

    function overlayTitle() {
        if (isStopped)
            return "snap-vanish stopped"
        if (isStarting)
            return "Starting the camera"
        return "Camera unavailable"
    }

    function overlayBody() {
        if (isStopped)
            return status.error
        if (isStarting)
            return ""
        return status.cameraDetail || ""
    }

    radius: Theme.radiusLarge
    color: Theme.surface
    border.color: Theme.border
    border.width: Theme.borderWidth

    VideoOutput {
        id: video
        anchors.fill: parent
        anchors.margins: Theme.borderWidth
        fillMode: VideoOutput.PreserveAspectFit
        layer.enabled: true
        layer.effect: MultiEffect {
            maskEnabled: true
            maskSource: mask
            maskThresholdMin: Theme.maskThreshold
            maskSpreadAtMin: Theme.maskSpread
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
            radius: Theme.radiusLarge - Theme.borderWidth * 2
        }
    }

    OverlayChip {
        x: video.contentRect.x + Theme.spacing
        y: video.contentRect.y + video.contentRect.height - height - Theme.spacing
        visible: panel.isCameraOk
        text: panel.effectTitles[panel.status.effectState] || ""
        dotColor: panel.status.effectState === "live" ? Theme.ok : Theme.accent
    }

    OverlayChip {
        x: video.contentRect.x + video.contentRect.width - width - Theme.spacing
        y: video.contentRect.y + Theme.spacing
        visible: panel.isCameraOk
        text: `${panel.status.cameraFps || 0} fps`
        Accessible.name: `${panel.status.cameraFps || 0} frames a second`
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: Theme.borderWidth
        radius: Theme.radiusLarge
        color: panel.isStarting ? Theme.lightScrim : Theme.scrim
        opacity: panel.isCameraOk ? 0 : 1
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.duration(Theme.normal) } }
        Accessible.role: Accessible.AlertMessage
        Accessible.name: [panel.overlayTitle(), panel.overlayBody()].filter((part) => part.length > 0).join(". ")

        Column {
            anchors.centerIn: parent
            width: Math.min(parent.width - Theme.spacingLarge * 2, Theme.overlayMaximumWidth)
            spacing: Theme.spacingSmall

            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: panel.overlayTitle()
                color: Theme.text
                font.pixelSize: Theme.overlayTitleSize
                font.weight: Font.DemiBold
            }
            Text {
                width: parent.width
                visible: text.length > 0
                horizontalAlignment: Text.AlignHCenter
                text: panel.overlayBody()
                color: Theme.mutedText
                font.pixelSize: Theme.bodySize
                wrapMode: Text.Wrap
            }
            Item { width: Theme.borderWidth; height: Theme.spacingSmall; visible: panel.isStopped }
            SecondaryButton {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: panel.isStopped
                text: "Open the log folder"
                onClicked: panel.openLogRequested()
            }
        }
    }
}
