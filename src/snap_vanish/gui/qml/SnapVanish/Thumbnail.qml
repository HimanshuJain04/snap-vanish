import QtQuick
import QtQuick.Controls
import QtQuick.Effects

AbstractButton {
    id: tile

    property string source
    property bool isSelected: false
    property bool isRemovable: false
    signal removeRequested()

    implicitWidth: Theme.thumbnailWidth
    implicitHeight: Theme.thumbnailHeight + Theme.spacingSmall + caption.implicitHeight
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: isSelected ? `${text}, in use` : text
    Accessible.role: Accessible.RadioButton
    Accessible.checkable: true
    Accessible.checked: isSelected
    Accessible.description: isRemovable ? "Press Delete to remove" : ""
    ToolTip.visible: hovered && caption.truncated
    ToolTip.delay: Theme.tooltipDelay
    ToolTip.text: text
    Keys.onPressed: (event) => {
        const isRemoveKey = event.key === Qt.Key_Delete || event.key === Qt.Key_Backspace
        if (isRemoveKey && isRemovable) {
            removeRequested()
            event.accepted = true
        }
    }

    function borderColor() {
        if (isSelected)
            return Theme.accent
        if (hovered)
            return Theme.switchOffBorder
        return Theme.border
    }

    contentItem: Item {
        Item {
            id: frame
            width: parent.width
            height: Theme.thumbnailHeight

            Rectangle {
                anchors.fill: parent
                radius: Theme.radiusMedium
                color: Theme.surface
            }

            Image {
                id: picture
                anchors.fill: parent
                source: tile.source
                sourceSize.width: Theme.thumbnailWidth * Theme.thumbnailSourceScale
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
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
                anchors.fill: parent
                layer.enabled: true
                visible: false
                Rectangle { anchors.fill: parent; radius: Theme.radiusMedium }
            }

            BusyIndicator {
                anchors.centerIn: parent
                running: picture.status === Image.Loading
                visible: running
            }

            Text {
                anchors.centerIn: parent
                visible: picture.status === Image.Error
                text: "Can't open this picture"
                color: Theme.mutedText
                font.pixelSize: Theme.labelSize
            }

            Rectangle {
                anchors.fill: parent
                radius: Theme.radiusMedium
                color: "transparent"
                border.color: tile.borderColor()
                border.width: tile.isSelected ? Theme.focusRingWidth : Theme.borderWidth
                Behavior on border.color { ColorAnimation { duration: Theme.duration(Theme.fast) } }
            }

            FocusRing { visible: tile.visualFocus; cornerRadius: Theme.radiusMedium }

            Rectangle {
                visible: tile.isSelected
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                anchors.margins: Theme.spacingSmall
                width: Theme.thumbnailBadgeSize
                height: Theme.thumbnailBadgeSize
                radius: width / 2
                color: Theme.accent

                Text {
                    anchors.centerIn: parent
                    text: Theme.stateGlyphs["ok"]
                    color: Theme.textOnAccent
                    font.pixelSize: Theme.labelSize
                    font.weight: Font.Black
                }
            }

            AbstractButton {
                id: removeButton
                visible: tile.isRemovable && (tile.hovered || hovered || tile.visualFocus)
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: Theme.spacingSmall
                width: Theme.thumbnailBadgeSize
                height: Theme.thumbnailBadgeSize
                hoverEnabled: true
                focusPolicy: Qt.NoFocus
                Accessible.name: `Remove ${tile.text}`
                onClicked: tile.removeRequested()

                background: Rectangle {
                    radius: width / 2
                    color: removeButton.hovered ? Theme.danger : Theme.scrim
                    Behavior on color { ColorAnimation { duration: Theme.duration(Theme.fast) } }
                }
                contentItem: Text {
                    text: Theme.removeGlyph
                    color: Theme.text
                    font.pixelSize: Theme.bodySize
                    font.weight: Font.Bold
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }

        Text {
            id: caption
            anchors.top: frame.bottom
            anchors.topMargin: Theme.spacingSmall
            width: parent.width
            text: tile.text
            color: tile.isSelected ? Theme.text : Theme.mutedText
            font.pixelSize: Theme.labelSize
            elide: Text.ElideMiddle
        }
    }
}
