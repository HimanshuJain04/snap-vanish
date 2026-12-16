import QtQuick
import QtQuick.Controls

Rectangle {
    id: toast

    property string message
    property bool canUndo: false
    property bool isShown: false
    property bool isPaused: false
    property int minimumVisibleMilliseconds: Theme.toastVisibleMilliseconds
    property int millisecondsPerCharacter: Theme.toastMillisecondsPerCharacter
    signal undoRequested()
    signal dismissed(bool wasUndoable)

    function show(text, isUndoable) {
        if (isShown && canUndo && !isUndoable)
            dismissed(true)
        message = text
        canUndo = isUndoable
        hideTimer.interval = minimumVisibleMilliseconds + text.length * millisecondsPerCharacter
        isShown = true
        if (!isPaused)
            hideTimer.restart()
        Accessible.announce(text)
    }

    function undo() {
        canUndo = false
        close()
        undoRequested()
    }

    function close() {
        hideTimer.stop()
        isShown = false
        dismissed(canUndo)
    }

    onIsPausedChanged: {
        if (isPaused)
            hideTimer.stop()
        else if (isShown)
            hideTimer.restart()
    }

    anchors.horizontalCenter: parent.horizontalCenter
    anchors.bottom: parent.bottom
    anchors.bottomMargin: Theme.toastMargin
    width: Math.min(row.implicitWidth + Theme.bannerPadding * 2, parent.width - Theme.toastMargin * 2)
    height: row.implicitHeight + Theme.bannerVerticalPadding * 2
    radius: Theme.radiusMedium
    color: Theme.raised
    border.color: canUndo ? Theme.border : Theme.tint(Theme.danger, Theme.tintBorderAlpha)
    border.width: Theme.borderWidth
    opacity: isShown ? 1 : 0
    visible: opacity > 0
    Accessible.role: Accessible.AlertMessage
    Accessible.name: message
    Behavior on opacity { NumberAnimation { duration: Theme.duration(Theme.normal) } }

    Timer {
        id: hideTimer
        interval: Theme.toastVisibleMilliseconds
        onTriggered: toast.close()
    }

    readonly property bool isHeld: hoverHandler.hovered || undoButton.activeFocus || dismissButton.activeFocus
    onIsHeldChanged: isPaused = isHeld

    HoverHandler { id: hoverHandler }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: Theme.spacing

        Text {
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, Theme.overlayMaximumWidth)
            text: toast.message
            color: Theme.text
            font.pixelSize: Theme.bodySize
            wrapMode: Text.Wrap
        }
        SecondaryButton {
            id: undoButton
            anchors.verticalCenter: parent.verticalCenter
            visible: toast.canUndo
            text: "Undo"
            onClicked: toast.undo()
        }
        SecondaryButton {
            id: dismissButton
            anchors.verticalCenter: parent.verticalCenter
            text: Theme.removeGlyph
            Accessible.name: "Dismiss"
            onClicked: toast.close()
        }
    }
}
