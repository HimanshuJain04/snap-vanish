import QtQuick
import QtQuick.Layouts

Item {
    id: page

    required property var bridge
    readonly property var status: bridge.status
    readonly property var checks: bridge.checks
    signal setupRequested()

    function checkState(name) {
        const check = checks[name]
        return check ? check.state : ""
    }

    function checkDetail(name) {
        const check = checks[name]
        return check ? check.detail : ""
    }

    function openSetupUnlessOk(linkState) {
        if (linkState !== "ok")
            page.setupRequested()
    }

    Connections {
        target: page.bridge
        function onSnapped() { vanishButton.ripple() }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.spacingLarge
        anchors.topMargin: Theme.spacingLarge + 12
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
            }
            Item { Layout.fillWidth: true }
            StatusPill {
                label: "Camera"
                linkState: page.status.camera || ""
                detail: page.status.cameraDetail || ""
                onClicked: page.openSetupUnlessOk(linkState)
            }
            StatusPill {
                label: "OBS"
                linkState: page.checkState("obs")
                detail: page.checkDetail("obs")
                onClicked: page.openSetupUnlessOk(linkState)
            }
            StatusPill {
                label: "Virtual camera"
                linkState: page.checkState("extension")
                detail: page.checkDetail("extension")
                onClicked: page.openSetupUnlessOk(linkState)
            }
            StatusPill {
                label: "Live in meetings"
                linkState: page.status.sending || ""
                detail: page.status.sendingDetail || ""
                onClicked: page.openSetupUnlessOk(linkState)
            }
        }

        Banner {
            Layout.fillWidth: true
            message: page.bridge.warning
        }

        Banner {
            Layout.fillWidth: true
            message: page.status.error || ""
            tone: Theme.danger
        }

        PreviewPanel {
            id: preview
            Layout.fillWidth: true
            Layout.fillHeight: true
            status: page.status
            onSetupRequested: page.setupRequested()
            Component.onCompleted: page.bridge.attachVideoSink(preview.videoSink)
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.spacing

            ProfileChips {
                profiles: page.bridge.profiles
                current: page.status.profile || ""
                onChosen: (name) => page.bridge.switchProfile(name)
            }

            Item { Layout.fillWidth: true }

            Icon {
                name: "hand"
                implicitWidth: 26
                implicitHeight: 26
                color: page.status.isHandVisible ? Theme.accent : Theme.faintText
                opacity: page.status.isHandVisible ? 1 : 0.6
                Accessible.name: page.status.isHandVisible ? "Hand seen" : "No hand seen"
                Behavior on opacity { NumberAnimation { duration: Theme.normal } }
            }

            VanishButton {
                id: vanishButton
                enabled: page.status.camera === "ok"
                onClicked: page.bridge.vanish()
            }

            Item { Layout.fillWidth: true }

            SendSwitch {
                isOn: page.status.isSending || false
                detail: page.status.sendingDetail || ""
                onClicked: page.bridge.setSending(!isOn)
            }
        }
    }
}
