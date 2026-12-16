import QtQml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: window

    required property var bridge
    required property var preferences
    property int currentPage: studioPage
    readonly property int studioPage: 0
    readonly property int backgroundsPage: 1
    readonly property int settingsPage: 2
    readonly property int setupPage: 3
    readonly property var pages: [
        { "title": "Studio", "icon": "studio" },
        { "title": "Backgrounds", "icon": "backgrounds" },
        { "title": "Settings", "icon": "settings" },
        { "title": "Setup", "icon": "setup" }
    ]

    width: Theme.windowWidth
    height: Theme.windowHeight
    minimumWidth: Theme.minimumWindowWidth
    minimumHeight: Theme.minimumWindowHeight
    visible: true
    title: "snap-vanish"
    color: Theme.background

    Binding {
        target: Theme
        property: "isReducedMotion"
        value: window.bridge.isReducedMotion
    }

    component PageSlot: Item {
        id: slot
        required property int pageIndex
        readonly property bool isShown: window.currentPage === pageIndex
        anchors.fill: parent
        opacity: isShown ? 1 : 0
        visible: opacity > 0
        transform: Translate {
            y: slot.isShown ? 0 : Theme.pageSlideDistance
            Behavior on y { NumberAnimation { duration: Theme.duration(Theme.normal); easing.type: Easing.OutCubic } }
        }
        Behavior on opacity { NumberAnimation { duration: Theme.duration(Theme.normal); easing.type: Easing.OutCubic } }
    }

    Instantiator {
        model: window.pages.length
        delegate: Shortcut {
            required property int index
            sequence: `Ctrl+${index + 1}`
            onActivated: window.currentPage = index
        }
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

            PageSlot {
                pageIndex: window.studioPage
                StudioPage {
                    anchors.fill: parent
                    bridge: window.bridge
                    onSetupRequested: window.currentPage = window.setupPage
                }
            }
            PageSlot {
                pageIndex: window.backgroundsPage
                BackgroundsPage { anchors.fill: parent; bridge: window.bridge; preferences: window.preferences }
            }
            PageSlot {
                pageIndex: window.settingsPage
                SettingsPage { anchors.fill: parent; preferences: window.preferences }
            }
            PageSlot {
                pageIndex: window.setupPage
                SetupPage { anchors.fill: parent; bridge: window.bridge }
            }

            Toast {
                id: toast
                onUndoRequested: window.preferences.undoRemoval()
                onDismissed: (wasUndoable) => { if (wasUndoable) window.preferences.finishRemoval() }
            }
        }
    }

    property bool hasChosenLaunchPage: false

    Connections {
        target: window.bridge
        enabled: !window.hasChosenLaunchPage
        function onChecksChanged() {
            window.hasChosenLaunchPage = true
            if (window.bridge.isSetupNeeded)
                window.currentPage = window.setupPage
        }
    }

    Connections {
        target: window.preferences
        function onToast(message, canUndo) { toast.show(message, canUndo) }
    }
}
