import QtQuick
import QtQuick.Layouts

Rectangle {
    id: sidebar

    property int currentPage: 0
    property var pages: []
    signal pageChosen(int index)

    readonly property int logoParticleCount: 5
    readonly property int logoGridSteps: 8
    readonly property real logoParticleSizeRatio: 0.75
    readonly property int logoParticleStartStep: 2
    readonly property int logoParticleBaseStep: 3
    readonly property real logoParticleRiseRatio: 0.75

    implicitWidth: Theme.sidebarWidth
    color: Theme.surface
    Accessible.role: Accessible.PageTabList
    Accessible.name: "Pages"

    Rectangle {
        anchors.right: parent.right
        width: Theme.borderWidth
        height: parent.height
        color: Theme.border
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: Theme.pageTopMargin
        anchors.bottomMargin: Theme.spacing
        spacing: Theme.spacingSmall

        Item {
            Layout.alignment: Qt.AlignHCenter
            Layout.bottomMargin: Theme.spacing
            implicitWidth: Theme.logoSize
            implicitHeight: Theme.logoSize
            Accessible.ignored: true

            Rectangle {
                anchors.fill: parent
                radius: Theme.radiusMedium
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Theme.accent }
                    GradientStop { position: 1.0; color: Theme.accentPressed }
                }
            }
            Repeater {
                model: sidebar.logoParticleCount
                Rectangle {
                    required property int index
                    readonly property real step: Theme.logoSize / sidebar.logoGridSteps
                    width: step * sidebar.logoParticleSizeRatio + (index % 2)
                    height: width
                    radius: width / 2
                    color: Theme.textOnAccent
                    opacity: 1 - (index + 1) / (sidebar.logoParticleCount + 1)
                    x: step * (sidebar.logoParticleStartStep + index)
                    y: Theme.logoSize - step * (sidebar.logoParticleBaseStep + index * sidebar.logoParticleRiseRatio)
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
