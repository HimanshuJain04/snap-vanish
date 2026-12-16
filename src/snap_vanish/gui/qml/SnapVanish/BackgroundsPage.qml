import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

Item {
    id: page

    required property var bridge
    required property var preferences
    property string editingProfile: bridge.status.profile || "meet"
    readonly property string editingTitle: titleOf(editingProfile)

    function titleOf(profile) {
        const option = bridge.profiles.find((candidate) => candidate.value === profile)
        return option ? option.title : profile
    }

    function importUrls(urls) {
        preferences.importPictures(editingProfile, urls.map((url) => url.toString()))
    }

    FileDialog {
        id: fileDialog
        title: "Add pictures"
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Pictures (*.png *.jpg *.jpeg)"]
        onAccepted: page.importUrls(selectedFiles)
    }

    DropArea {
        id: dropArea
        anchors.fill: parent
        keys: ["text/uri-list"]
        onDropped: (drop) => page.importUrls(drop.urls)
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.spacingLarge
        anchors.topMargin: Theme.pageTopMargin
        spacing: Theme.spacing

        RowLayout {
            Layout.fillWidth: true

            Text {
                text: "Backgrounds"
                color: Theme.text
                font.pixelSize: Theme.titleSize
                font.weight: Font.Bold
                Accessible.role: Accessible.Heading
            }
            Item { Layout.fillWidth: true }
            SecondaryButton {
                text: "Add pictures"
                onClicked: fileDialog.open()
            }
        }

        ChoiceChips {
            Layout.fillWidth: true
            label: "Use for"
            options: page.bridge.profiles
            current: page.editingProfile
            onChosen: (profile) => page.editingProfile = profile
        }

        Text {
            Layout.fillWidth: true
            text: `Pick the picture people see behind you in ${page.editingTitle}. Drop PNG or JPEG files here to add them.`
            color: Theme.mutedText
            font.pixelSize: Theme.bodySize
            wrapMode: Text.Wrap
        }

        ScrollView {
            id: scroller
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth

            Flow {
                width: scroller.availableWidth
                spacing: Theme.thumbnailGap

                Repeater {
                    model: page.preferences.pictures

                    Thumbnail {
                        required property var modelData
                        text: modelData.name
                        source: modelData.url
                        isRemovable: modelData.isRemovable
                        isSelected: modelData.url === page.preferences.backgroundByProfile[page.editingProfile]
                        onClicked: page.preferences.setBackground(page.editingProfile, modelData.url)
                        onRemoveRequested: page.preferences.removePicture(modelData.url)
                    }
                }
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: Theme.spacing
        visible: dropArea.containsDrag
        radius: Theme.radiusLarge
        color: Theme.accentSoft
        border.color: Theme.accent
        border.width: Theme.dropOutlineWidth

        Text {
            anchors.centerIn: parent
            text: `Drop to use for ${page.editingTitle}`
            color: Theme.text
            font.pixelSize: Theme.overlayTitleSize
            font.weight: Font.DemiBold
        }
    }
}
