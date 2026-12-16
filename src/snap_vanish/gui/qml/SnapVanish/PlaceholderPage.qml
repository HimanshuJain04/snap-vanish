import QtQuick

Item {
    id: page

    property string title

    Column {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.margins: Theme.spacingLarge
        anchors.topMargin: Theme.spacingLarge + 12
        spacing: Theme.spacingSmall

        Text {
            text: page.title
            color: Theme.text
            font.pixelSize: Theme.titleSize
            font.weight: Font.Bold
        }
        Text {
            text: "This page arrives in the next update."
            color: Theme.mutedText
            font.pixelSize: Theme.bodySize
        }
    }
}
