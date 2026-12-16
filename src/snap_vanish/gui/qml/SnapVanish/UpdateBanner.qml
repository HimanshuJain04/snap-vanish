import QtQuick
import QtQuick.Layouts

Rectangle {
    id: banner

    required property var updates
    objectName: "updateBanner"

    visible: updates.isUpdateShown
    implicitHeight: visible ? row.implicitHeight + Theme.bannerVerticalPadding * 2 : 0
    color: Theme.tint(Theme.accent, Theme.tintAlpha)
    Accessible.role: Accessible.AlertMessage
    Accessible.name: `snap-vanish ${updates.newVersion} is out. You have ${updates.currentVersion}.`

    onVisibleChanged: if (visible) Accessible.announce(Accessible.name)

    Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: Theme.borderWidth
        color: Theme.tint(Theme.accent, Theme.tintBorderAlpha)
    }

    RowLayout {
        id: row
        anchors.fill: parent
        anchors.leftMargin: Theme.spacingLarge
        anchors.rightMargin: Theme.spacingLarge
        spacing: Theme.spacing

        Text {
            Layout.fillWidth: true
            text: `snap-vanish ${banner.updates.newVersion} is out. You have ${banner.updates.currentVersion}. Download it, then drag it to Applications to replace this version.`
            color: Theme.text
            font.pixelSize: Theme.bodySize
            wrapMode: Text.Wrap
            Accessible.ignored: true
        }
        SecondaryButton {
            text: "Download"
            onClicked: banner.updates.openDownload()
        }
        SecondaryButton {
            text: "Later"
            onClicked: banner.updates.dismiss()
        }
    }
}
