import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page

    required property var bridge
    readonly property var checks: bridge.checks
    readonly property var requiredChecks: ["camera", "obs", "extension", "obsRunning"]
    readonly property int doneCount: requiredChecks.filter((name) => state(name) === "ok").length

    function state(name) {
        const check = checks[name]
        return check ? check.state : ""
    }

    function detail(name) {
        const check = checks[name]
        return check ? check.detail : ""
    }

    function cameraActions() {
        if (state("camera") === "warning")
            return [{ "text": "Allow camera", "name": "requestCamera" }]
        return [{ "text": "Open camera privacy settings", "name": "cameraPrivacy" }]
    }

    function summary() {
        if (doneCount === requiredChecks.length)
            return "All set. Pick OBS Virtual Camera as the camera in your meeting app."
        return `${doneCount} of ${requiredChecks.length} steps done. Ticks update by themselves as you go.`
    }

    function act(name) {
        if (name === "requestCamera")
            bridge.requestCameraAccess()
        else
            bridge.openLink(name)
    }

    Column {
        id: heading
        x: Theme.spacingLarge
        y: Theme.pageTopMargin
        spacing: Theme.spacingSmall

        Text {
            text: "Setup"
            color: Theme.text
            font.pixelSize: Theme.titleSize
            font.weight: Font.Bold
            Accessible.role: Accessible.Heading
        }
        Text {
            text: page.summary()
            color: page.doneCount === page.requiredChecks.length ? Theme.ok : Theme.mutedText
            font.pixelSize: Theme.bodySize
            Accessible.role: Accessible.StaticText
        }
    }

    FocusScroller {
        flickable: scroller.contentItem
        window: page.Window.window
    }

    ScrollView {
        id: scroller
        anchors.fill: parent
        anchors.topMargin: heading.y + heading.height + Theme.spacing
        contentWidth: availableWidth
        clip: true

        ColumnLayout {
            x: Theme.spacingLarge
            width: Math.min(scroller.availableWidth - Theme.spacingLarge * 2, Theme.contentMaximumWidth)
            spacing: Theme.spacing

            SetupStep {
                Layout.fillWidth: true
                number: 1
                title: "Allow camera access"
                body: "snap-vanish needs the camera to see your hand and cut you out of the background."
                linkState: page.state("camera")
                detail: page.detail("camera")
                actions: page.cameraActions()
                onActionTriggered: (name) => page.act(name)
            }

            SetupStep {
                Layout.fillWidth: true
                number: 2
                title: "Install OBS"
                body: "Meeting apps see snap-vanish through OBS's virtual camera. OBS is free; version 30 or newer is needed."
                linkState: page.state("obs")
                detail: page.detail("obs")
                actions: [{ "text": "Download OBS", "name": "obsDownload" }]
                onActionTriggered: (name) => page.act(name)
            }

            SetupStep {
                Layout.fillWidth: true
                number: 3
                title: "Turn on the OBS Virtual Camera once"
                body: "Open OBS and click Start Virtual Camera. If macOS asks, allow it in System Settings > General > Login Items & Extensions. Then click Stop Virtual Camera and quit OBS. If OBS says it could not find the virtual camera system process, restart your Mac."
                linkState: page.state("extension")
                detail: page.detail("extension")
                actions: [{ "text": "Open Login Items & Extensions", "name": "extensions" }]
                onActionTriggered: (name) => page.act(name)
            }

            SetupStep {
                Layout.fillWidth: true
                number: 4
                title: "Keep OBS closed while you use snap-vanish"
                body: "OBS's own virtual camera fights snap-vanish for the same output, so quit OBS once step 3 is done."
                linkState: page.state("obsRunning")
                detail: page.detail("obsRunning")
            }

            SetupStep {
                Layout.fillWidth: true
                number: 5
                title: "Pick the camera in your meeting app"
                body: "Choose OBS Virtual Camera as the camera:\n• Meet: Settings > Video > Camera\n• Teams: Settings > Devices > Camera\n• Discord: User Settings > Voice & Video > Camera\n• Zoom: Settings > Video > Camera\n\nmacOS does not tell other apps whether a meeting app is using the camera, so this step has no tick."
            }

            Item { Layout.preferredHeight: Theme.spacingLarge }
        }
    }
}
