import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page

    required property var bridge
    readonly property var checks: bridge.checks
    readonly property bool hasChecks: Object.keys(checks).length > 0
    readonly property var stepStates: [checkState("camera"), checkState("obs"), checkState("extension"), obsClosedState()]
    readonly property int doneCount: stepStates.filter((linkState) => linkState === "ok").length
    readonly property int countedTotal: bridge.countedChecks.length
    readonly property bool isAllSet: hasChecks && doneCount === countedTotal
    signal studioRequested()

    onIsAllSetChanged: if (isAllSet) Accessible.announce(summary())

    function checkState(name) {
        const check = checks[name]
        return check ? check.state : ""
    }

    function checkDetail(name) {
        const check = checks[name]
        return check ? check.detail : ""
    }

    function obsClosedState() {
        if (checkState("obs") !== "ok" || checkState("extension") !== "ok")
            return ""
        return checkState("obsRunning")
    }

    function obsClosedDetail() {
        if (checkState("obs") !== "ok")
            return "Do this after step 2."
        if (checkState("extension") !== "ok")
            return "Quit OBS after step 3."
        return checkDetail("obsRunning")
    }

    function cameraActions() {
        if (checkState("camera") === "warning")
            return [{ "text": "Allow camera", "name": "requestCamera" }]
        return [{ "text": "Open camera privacy settings", "name": "cameraPrivacy" }]
    }

    function extensionActions() {
        if (checkState("extension") === "warning")
            return [{ "text": "Open Login Items & Extensions", "name": "extensions" }]
        return [{ "text": "Open OBS", "name": "openObs" }]
    }

    function extensionLines() {
        const lines = [
            "Open OBS and click Start Virtual Camera.",
            "If macOS asks, allow it in System Settings > General > Login Items & Extensions.",
            "Click Stop Virtual Camera, then quit OBS."
        ]
        if (checkState("extension") === "missing")
            lines.push("If OBS says it could not find the virtual camera system process, restart your Mac and try again.")
        return lines
    }

    function summary() {
        if (!hasChecks)
            return "Checking your setup…"
        if (isAllSet)
            return "All set. Step 5 is up to you in your meeting app."
        return `${doneCount} of ${countedTotal} checks pass. The ticks update by themselves as you go.`
    }

    function act(name) {
        if (name === "requestCamera")
            bridge.requestCameraAccess()
        else
            bridge.openLink(name)
    }

    function focusFirstStep() {
        const steps = [cameraStep, obsStep, extensionStep, obsClosedStep]
        const firstOpen = steps.find((step) => step.hasCheck && !step.isDone)
        if (firstOpen)
            firstOpen.focusFirstAction()
        else
            cameraStep.forceActiveFocus(Qt.TabFocusReason)
    }

    RowLayout {
        id: heading
        x: Theme.spacingLarge
        y: Theme.pageTopMargin
        width: Math.min(page.width - Theme.spacingLarge * 2, Theme.contentMaximumWidth)
        spacing: Theme.spacing

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.spacingSmall

            Text {
                text: "Setup"
                color: Theme.text
                font.pixelSize: Theme.titleSize
                font.weight: Font.Bold
                Accessible.role: Accessible.Heading
            }
            Text {
                Layout.fillWidth: true
                text: page.summary()
                color: page.isAllSet ? Theme.ok : Theme.mutedText
                font.pixelSize: Theme.bodySize
                wrapMode: Text.Wrap
            }
        }
        SecondaryButton {
            visible: page.isAllSet
            text: "Go to Studio"
            onClicked: page.studioRequested()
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
                id: cameraStep
                Layout.fillWidth: true
                number: 1
                title: "Allow camera access"
                body: "snap-vanish needs the camera to see your hand and cut you out of the background."
                linkState: page.checkState("camera")
                detail: page.checkDetail("camera")
                actions: page.cameraActions()
                onActionTriggered: (name) => page.act(name)
            }

            SetupStep {
                id: obsStep
                Layout.fillWidth: true
                number: 2
                title: "Install OBS"
                body: "Meeting apps see snap-vanish through OBS's virtual camera. OBS is free. You need version 30 or newer."
                linkState: page.checkState("obs")
                detail: page.checkDetail("obs")
                actions: [{ "text": "Download OBS", "name": "obsDownload" }]
                onActionTriggered: (name) => page.act(name)
            }

            SetupStep {
                id: extensionStep
                Layout.fillWidth: true
                number: 3
                title: "Turn on the OBS Virtual Camera once"
                lines: page.extensionLines()
                linkState: page.checkState("extension")
                detail: page.checkDetail("extension")
                actions: page.extensionActions()
                onActionTriggered: (name) => page.act(name)
            }

            SetupStep {
                id: obsClosedStep
                Layout.fillWidth: true
                number: 4
                title: "Quit OBS while you use snap-vanish"
                body: "OBS's own virtual camera fights snap-vanish for the same output."
                linkState: page.obsClosedState()
                detail: page.obsClosedDetail()
            }

            SetupStep {
                Layout.fillWidth: true
                number: 5
                title: "Pick the camera in your meeting app"
                isNumbered: false
                body: "Keep snap-vanish open with Send to meetings on, then choose OBS Virtual Camera as the camera. If it is not in the list, quit and reopen the meeting app (or the browser, for Meet). macOS does not tell other apps whether a meeting app is using the camera, so this step has no tick."
                lines: [
                    "Meet: Settings > Video > Camera",
                    "Teams: Settings > Devices > Camera",
                    "Discord: User Settings > Voice & Video > Camera",
                    "Zoom: Settings > Video > Camera"
                ]
            }

            Item { Layout.preferredHeight: Theme.spacingLarge }
        }
    }
}
