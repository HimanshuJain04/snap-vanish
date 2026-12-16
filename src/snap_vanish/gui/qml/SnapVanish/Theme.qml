pragma Singleton
import QtQuick

QtObject {
    readonly property color background: "#0B0D10"
    readonly property color surface: "#14171C"
    readonly property color raised: "#1C2027"
    readonly property color raisedHover: "#232832"
    readonly property color border: "#262B33"
    readonly property color text: "#F2F4F7"
    readonly property color mutedText: "#9AA3AF"
    readonly property color faintText: "#6B7380"
    readonly property color accent: "#FF7A3D"
    readonly property color accentPressed: "#E5652B"
    readonly property color accentSoft: Qt.rgba(1, 0.478, 0.239, 0.16)
    readonly property color textOnAccent: "#1A0E07"
    readonly property color ok: "#3DD68C"
    readonly property color warning: "#F5B53D"
    readonly property color danger: "#FF5C5C"
    readonly property color scrim: Qt.rgba(0.043, 0.051, 0.063, 0.72)
    readonly property var stateColors: ({ "ok": ok, "warning": warning, "missing": danger })

    readonly property int radiusLarge: 16
    readonly property int radiusMedium: 10
    readonly property int radiusSmall: 6

    readonly property int spacingSmall: 8
    readonly property int spacing: 16
    readonly property int spacingLarge: 24

    readonly property int titleSize: 28
    readonly property int headingSize: 17
    readonly property int bodySize: 14
    readonly property int captionSize: 12

    readonly property int fast: 150
    readonly property int normal: 250
    readonly property int pulse: 1200
    readonly property int ripple: 400

    readonly property int sidebarWidth: 76
    readonly property int controlHeight: 40
    readonly property int pageSlide: 12

    function stateColor(linkState) {
        return stateColors[linkState] || faintText
    }
}
