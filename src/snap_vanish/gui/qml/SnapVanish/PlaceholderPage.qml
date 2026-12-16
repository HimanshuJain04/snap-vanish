import QtQuick

Item {
    id: page

    property string title

    Column {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.margins: Theme.spacingLarge
        anchors.topMargin: Theme.pageTopMargin
        spacing: Theme.spacingSmall

        Text {
            text: page.title
            color: Theme.text
            font.pixelSize: Theme.titleSize
            font.weight: Font.Bold
            Accessible.role: Accessible.Heading
        }
        Text {
            text: "This page arrives in the next update."
            color: Theme.mutedText
            font.pixelSize: Theme.bodySize
        }
    }
}
