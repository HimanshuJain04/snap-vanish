import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page

    required property var preferences
    required property var updates
    readonly property var settings: preferences.settings
    readonly property var limits: preferences.limits
    readonly property var resolutionOptions: [
        { "value": 720, "title": "720p" },
        { "value": 1080, "title": "1080p" }
    ]
    readonly property var timingSliders: [
        { "key": "dissolveSeconds", "title": "Dissolve", "caption": "How long you take to turn to dust." },
        { "key": "goneSeconds", "title": "Gone", "caption": "How long the background shows before you come back." },
        { "key": "returnSeconds", "title": "Return", "caption": "How long you take to fade back in." }
    ]

    Text {
        id: heading
        x: Theme.spacingLarge
        y: Theme.pageTopMargin
        text: "Settings"
        color: Theme.text
        font.pixelSize: Theme.titleSize
        font.weight: Font.Bold
        Accessible.role: Accessible.Heading
    }

    onVisibleChanged: if (visible) preferences.refreshCameras()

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

            SettingsSection {
                Layout.fillWidth: true
                title: "Camera"

                ChoiceChips {
                    Layout.fillWidth: true
                    visible: page.preferences.cameraOptions.length > 0
                    isWrapping: true
                    accessibleName: "Camera"
                    options: page.preferences.cameraOptions
                    current: page.settings.cameraIndex
                    onChosen: (index) => page.preferences.updateSetting("cameraIndex", index)
                }
                Text {
                    Layout.fillWidth: true
                    visible: page.preferences.cameraOptions.length > 0
                        && !page.preferences.cameraOptions.some((option) => option.value === page.settings.cameraIndex)
                    text: "The camera you picked last time isn't connected. Pick one above."
                    color: Theme.warning
                    font.pixelSize: Theme.bodySize
                    wrapMode: Text.Wrap
                }
                Text {
                    Layout.fillWidth: true
                    visible: page.preferences.cameraOptions.length === 0
                    text: "No camera found. Plug one in, then reopen snap-vanish."
                    color: Theme.mutedText
                    font.pixelSize: Theme.bodySize
                    wrapMode: Text.Wrap
                }
            }

            SettingsSection {
                Layout.fillWidth: true
                title: "Resolution"

                ChoiceChips {
                    Layout.fillWidth: true
                    accessibleName: "Resolution"
                    options: page.resolutionOptions
                    current: page.settings.height
                    onChosen: (height) => page.preferences.updateSetting("height", height)
                }
                Text {
                    Layout.fillWidth: true
                    text: "1080p looks sharper but uses more processing, so older Macs may drop frames. Changing it restarts the camera for a moment."
                    color: Theme.mutedText
                    font.pixelSize: Theme.captionSize
                    wrapMode: Text.Wrap
                }
            }

            SettingsSection {
                Layout.fillWidth: true
                title: "Effect timings"

                Repeater {
                    model: page.timingSliders

                    LabeledSlider {
                        required property var modelData
                        Layout.fillWidth: true
                        title: modelData.title
                        caption: modelData.caption
                        value: page.settings[modelData.key]
                        minimum: page.limits[modelData.key].minimum
                        maximum: page.limits[modelData.key].maximum
                        step: page.limits[modelData.key].step
                        onCommitted: (seconds) => page.preferences.updateSetting(modelData.key, seconds)
                    }
                }
            }

            SettingsSection {
                Layout.fillWidth: true
                title: "Starting up"

                ToggleSwitch {
                    Layout.fillWidth: true
                    isFormRow: true
                    caption: "Starts sending to your meeting app as soon as snap-vanish opens."
                    text: "Send to meetings when snap-vanish opens"
                    isOn: page.settings.sendOnLaunch
                    onClicked: page.preferences.updateSetting("sendOnLaunch", !isOn)
                }
            }

            SettingsSection {
                Layout.fillWidth: true
                title: "Updates"

                Text {
                    Layout.fillWidth: true
                    text: `You have snap-vanish ${page.updates.currentVersion}. ${page.updates.status}`
                    color: page.updates.isUpdateShown ? Theme.accent : Theme.mutedText
                    font.pixelSize: Theme.bodySize
                    wrapMode: Text.Wrap
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: Theme.spacingSmall

                    SecondaryButton {
                        text: page.updates.isChecking ? "Checking…" : "Check for updates"
                        enabled: !page.updates.isChecking
                        onClicked: page.updates.check()
                    }
                    SecondaryButton {
                        visible: page.updates.newVersion.length > 0
                        text: `Download ${page.updates.newVersion}`
                        onClicked: page.updates.openDownload()
                    }
                }
            }

            Item { Layout.preferredHeight: Theme.spacingLarge }
        }
    }
}
