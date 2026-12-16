import QtQuick

Rectangle {
    property real cornerRadius: 0

    anchors.fill: parent
    anchors.margins: -Theme.focusRingGap
    radius: cornerRadius + Theme.focusRingGap
    color: "transparent"
    border.color: Theme.focusRing
    border.width: Theme.focusRingWidth
}
