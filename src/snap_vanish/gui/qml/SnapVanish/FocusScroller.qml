import QtQuick

QtObject {
    id: follower

    property Flickable flickable
    property var window: null

    function ensureVisible(item) {
        if (!item || !flickable)
            return
        let ancestor = item.parent
        while (ancestor && ancestor !== flickable.contentItem)
            ancestor = ancestor.parent
        if (!ancestor)
            return
        const area = item.mapToItem(flickable.contentItem, 0, 0, item.width, item.height)
        const top = area.y - Theme.spacing
        const bottom = area.y + area.height + Theme.spacing
        if (top < flickable.contentY)
            flickable.contentY = Math.max(0, top)
        else if (bottom > flickable.contentY + flickable.height)
            flickable.contentY = bottom - flickable.height
    }

    property Connections watcher: Connections {
        target: follower.window
        function onActiveFocusItemChanged() { follower.ensureVisible(follower.window.activeFocusItem) }
    }
}
