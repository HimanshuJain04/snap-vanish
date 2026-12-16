import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page

    required property var bridge
    readonly property var status: bridge.status
    readonly property var checks: bridge.checks
    readonly property bool isStopped: (status.error || "").length > 0
    readonly property bool isSendingBroken: status.sending === "missing" && !isStopped
    signal setupRequested()

    function check(name) {
        return checks[name] || { "state": "", "detail": "" }
    }

    function obsCheck() {
        const installed = check("obs")
        const running = check("obsRunning")
        if (installed.state === "ok" && running.state === "warning")
            return running
        return installed
    }

    function needsSetup(linkState) {
        return linkState === "warning" || linkState === "missing"
    }

    Connections {
        target: page.bridge
        function onSnapped() { vanishButton.ripple() }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.spacingLarge
        anchors.topMargin: Theme.pageTopMargin
        spacing: Theme.spacing

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.spacingSmall

            Text {
                text: "Studio"
                color: Theme.text
                font.pixelSize: Theme.titleSize
                font.weight: Font.Bold
                Layout.rightMargin: Theme.spacing
                Accessible.role: Accessible.Heading
            }
            Item { Layout.fillWidth: true }
            StatusPill {
                label: "Camera"
                linkState: page.status.camera || ""
                detail: page.status.cameraDetail || ""
                isActionable: page.needsSetup(page.check("camera").state) && !page.isStopped
                onClicked: if (isActionable) page.setupRequested()
            }
            StatusPill {
                label: "OBS"
                linkState: page.obsCheck().state
                detail: page.obsCheck().detail
                isActionable: page.needsSetup(linkState)
                onClicked: if (isActionable) page.setupRequested()
            }
            StatusPill {
                label: "Virtual camera"
                linkState: page.check("extension").state
                detail: page.check("extension").detail
                isActionable: page.needsSetup(linkState)
                onClicked: if (isActionable) page.setupRequested()
            }
            StatusPill {
                label: "Meetings"
                linkState: page.status.sending || ""
                detail: page.status.sendingDetail || ""
                isActionable: linkState === "off" && !page.isStopped
                actionDescription: "Start sending"
                onClicked: if (isActionable) page.bridge.setSending(true)
            }
        }

        Banner {
            Layout.fillWidth: true
            message: page.bridge.warning
        }

        Banner {
            objectName: "sendingBanner"
            Layout.fillWidth: true
            message: page.isSendingBroken ? page.status.sendingDetail : ""
            tone: Theme.danger
        }

        PreviewPanel {
            id: preview
            Layout.fillWidth: true
            Layout.fillHeight: true
            status: page.status
            onOpenLogRequested: page.bridge.openLogFolder()
            Component.onCompleted: page.bridge.attachVideoSink(preview.videoSink)
        }

        Item {
            Layout.fillWidth: true
            implicitHeight: Math.max(chips.implicitHeight, vanishRow.implicitHeight, sendSwitch.implicitHeight)

            ChoiceChips {
                id: chips
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: -labelBlockHeight / 2
                label: "Meeting app"
                options: page.bridge.profiles
                current: page.status.profile || ""
                onChosen: (name) => page.bridge.switchProfile(name)
            }

            Row {
                id: vanishRow
                anchors.centerIn: parent
                spacing: Theme.spacing

                Icon {
                    id: hand
                    readonly property bool isSeen: page.status.isHandVisible || false
                    anchors.verticalCenter: parent.verticalCenter
                    name: "hand"
                    implicitWidth: Theme.handIconSize
                    implicitHeight: Theme.handIconSize
                    color: isSeen ? Theme.accent : Theme.faintText
                    Accessible.role: Accessible.Indicator
                    Accessible.name: isSeen ? "Hand in view" : "No hand in view"
                    ToolTip.visible: handHover.hovered
                    ToolTip.delay: Theme.tooltipDelay
                    ToolTip.text: isSeen ? "Hand in view. Snap to vanish" : "Show your hand to snap"
                    Behavior on color { ColorAnimation { duration: Theme.duration(Theme.normal) } }

                    HoverHandler { id: handHover }
                }

                VanishButton {
                    id: vanishButton
                    enabled: preview.isCameraOk
                    disabledReason: page.isStopped ? "snap-vanish stopped" : "Needs the camera"
                    onClicked: page.bridge.vanish()
                }

                Item { width: Theme.handIconSize; height: Theme.borderWidth }
            }

            ToggleSwitch {
                id: sendSwitch
                text: "Send to meetings"
                objectName: "sendSwitch"
                enabled: !page.isStopped
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                isOn: page.status.isSending || false
                caption: page.isSendingBroken ? "" : (page.status.sendingDetail || "")
                onClicked: page.bridge.setSending(!isOn)
            }
        }
    }
}
