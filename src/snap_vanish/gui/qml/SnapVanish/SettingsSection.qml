import QtQuick
import QtQuick.Layouts

Rectangle {
    id: section

    property string title
    default property alias content: body.data

    implicitHeight: column.implicitHeight + Theme.sectionPadding * 2
    radius: Theme.radiusLarge
    color: Theme.surface
    border.color: Theme.border
    border.width: Theme.borderWidth
    Accessible.role: Accessible.Grouping
    Accessible.name: title

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: Theme.sectionPadding
        spacing: Theme.spacing

        Text {
            text: section.title
            color: Theme.text
            font.pixelSize: Theme.headingSize
            font.weight: Font.DemiBold
            Accessible.role: Accessible.Heading
        }

        ColumnLayout {
            id: body
            Layout.fillWidth: true
            spacing: Theme.spacingLarge
        }
    }
}
