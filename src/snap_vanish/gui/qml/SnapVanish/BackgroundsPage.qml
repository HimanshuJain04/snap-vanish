import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import QtCore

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

    function isPictureUrl(url) {
        return /\.(png|jpe?g)$/i.test(url.toString())
    }

    function dropMessage(urls) {
        if (!urls.every(isPictureUrl))
            return "Only PNG and JPEG pictures can be added"
        if (urls.length > 1)
            return `Drop to add ${urls.length} pictures, the last one for ${editingTitle}`
        return `Drop to add and use for ${editingTitle}`
    }

    FileDialog {
        id: fileDialog
        title: "Add pictures"
        fileMode: FileDialog.OpenFiles
        currentFolder: StandardPaths.writableLocation(StandardPaths.PicturesLocation)
        nameFilters: ["Pictures (*.png *.jpg *.jpeg)"]
        onAccepted: page.importUrls(selectedFiles)
    }

    DropArea {
        id: dropArea
        property var draggedUrls: []
        readonly property bool isAcceptable: draggedUrls.length > 0 && draggedUrls.every(page.isPictureUrl)
        anchors.fill: parent
        keys: ["text/uri-list"]
        onEntered: (drag) => { draggedUrls = drag.urls }
        onExited: draggedUrls = []
        onDropped: (drop) => {
            draggedUrls = []
            page.importUrls(drop.urls)
        }
    }

    FocusScroller {
        flickable: scroller.contentItem
        window: page.Window.window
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
            label: "Background for"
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

                AddPictureTile {
                    onClicked: fileDialog.open()
                }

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
        color: dropArea.isAcceptable ? Theme.accentSoft : Theme.tint(Theme.danger, Theme.tintAlpha)
        border.color: dropArea.isAcceptable ? Theme.accent : Theme.danger
        border.width: Theme.dropOutlineWidth

        Text {
            anchors.centerIn: parent
            text: page.dropMessage(dropArea.draggedUrls)
            color: Theme.text
            font.pixelSize: Theme.overlayTitleSize
            font.weight: Font.DemiBold
        }
    }
}
