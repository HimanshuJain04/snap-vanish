import QtQuick
import QtQuick.Layouts

Rectangle {
    id: sidebar

    property int currentPage: 0
    property var pages: []
    signal pageChosen(int index)

    implicitWidth: Theme.sidebarWidth
    color: Theme.surface

    Rectangle {
        anchors.right: parent.right
        width: 1
        height: parent.height
        color: Theme.border
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: Theme.spacingLarge + 12
        anchors.bottomMargin: Theme.spacing
        spacing: Theme.spacingSmall

        Item {
            Layout.alignment: Qt.AlignHCenter
            Layout.bottomMargin: Theme.spacing
            implicitWidth: 34
            implicitHeight: 34

            Rectangle {
                anchors.fill: parent
                radius: Theme.radiusMedium
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Theme.accent }
                    GradientStop { position: 1.0; color: Theme.accentPressed }
                }
            }
            Repeater {
                model: 5
                Rectangle {
                    required property int index
                    width: 3 + (index % 2)
                    height: width
                    radius: width / 2
                    color: Theme.textOnAccent
                    opacity: 0.9 - index * 0.15
                    x: 9 + index * 4
                    y: 22 - index * 3
                }
            }
        }

        Repeater {
            model: sidebar.pages
            SidebarButton {
                required property int index
                required property var modelData
                Layout.alignment: Qt.AlignHCenter
                text: modelData.title
                iconName: modelData.icon
                isCurrent: sidebar.currentPage === index
                onClicked: sidebar.pageChosen(index)
            }
        }

        Item { Layout.fillHeight: true }
    }
}
