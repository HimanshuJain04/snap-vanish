import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: window

    required property var bridge
    property int currentPage: 0
    readonly property int setupPage: 3
    readonly property var pages: [
        { "title": "Studio", "icon": "studio" },
        { "title": "Backgrounds", "icon": "backgrounds" },
        { "title": "Settings", "icon": "settings" },
        { "title": "Setup guide", "icon": "setup" }
    ]

    width: 1200
    height: 760
    minimumWidth: 960
    minimumHeight: 640
    visible: true
    title: "snap-vanish"
    color: Theme.background

    component Page: Item {
        id: pageItem
        required property int pageIndex
        readonly property bool isShown: window.currentPage === pageIndex
        opacity: isShown ? 1 : 0
        visible: opacity > 0
        transform: Translate {
            y: pageItem.isShown ? 0 : Theme.pageSlide
            Behavior on y { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
        }
        Behavior on opacity { NumberAnimation { duration: Theme.normal; easing.type: Easing.OutCubic } }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Sidebar {
            Layout.fillHeight: true
            pages: window.pages
            currentPage: window.currentPage
            onPageChosen: (index) => window.currentPage = index
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Page {
                pageIndex: 0
                anchors.fill: parent
                StudioPage {
                    anchors.fill: parent
                    bridge: window.bridge
                    onSetupRequested: window.currentPage = window.setupPage
                }
            }
            Page {
                pageIndex: 1
                anchors.fill: parent
                PlaceholderPage { anchors.fill: parent; title: "Backgrounds" }
            }
            Page {
                pageIndex: 2
                anchors.fill: parent
                PlaceholderPage { anchors.fill: parent; title: "Settings" }
            }
            Page {
                pageIndex: 3
                anchors.fill: parent
                PlaceholderPage { anchors.fill: parent; title: "Setup guide" }
            }
        }
    }
}
