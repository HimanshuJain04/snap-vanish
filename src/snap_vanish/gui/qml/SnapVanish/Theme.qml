pragma Singleton
import QtQuick

QtObject {
    property bool isReducedMotion: false

    readonly property color background: "#0B0D10"
    readonly property color surface: "#14171C"
    readonly property color raised: "#1C2027"
    readonly property color raisedHover: "#232832"
    readonly property color border: "#262B33"
    readonly property color switchOffBorder: "#59606B"
    readonly property color text: "#F2F4F7"
    readonly property color mutedText: "#9AA3AF"
    readonly property color faintText: "#8A929E"
    readonly property color accent: "#FF7A3D"
    readonly property color accentHover: "#FF8B55"
    readonly property color accentPressed: "#E5652B"
    readonly property color accentSoft: Qt.rgba(1, 0.478, 0.239, 0.16)
    readonly property color textOnAccent: "#1A0E07"
    readonly property color focusRing: "#6CB4FF"
    readonly property color sliderTrack: switchOffBorder
    readonly property color ok: "#3DD68C"
    readonly property color warning: "#F5B53D"
    readonly property color danger: "#FF5C5C"
    readonly property color scrim: Qt.rgba(0.043, 0.051, 0.063, 0.72)
    readonly property color lightScrim: Qt.rgba(0.043, 0.051, 0.063, 0.4)
    readonly property var stateColors: ({ "ok": ok, "warning": warning, "missing": danger, "off": faintText })
    readonly property var stateGlyphs: ({ "ok": "✓", "warning": "!", "missing": "×", "off": "" })
    readonly property var stateWords: ({ "ok": "working", "warning": "needs attention", "missing": "not working", "off": "off" })

    readonly property int radiusLarge: 16
    readonly property int radiusMedium: 10
    readonly property int radiusSmall: 6

    readonly property int spacingTiny: 4
    readonly property int spacingSmall: 8
    readonly property int spacing: 16
    readonly property int spacingLarge: 24
    readonly property int pageTopMargin: 36

    readonly property int titleSize: 28
    readonly property int overlayTitleSize: 20
    readonly property int headingSize: 17
    readonly property int bodySize: 14
    readonly property int labelSize: 13
    readonly property int captionSize: 12
    readonly property int sidebarLabelSize: 11
    readonly property int glyphSize: 10

    readonly property int fast: 150
    readonly property int normal: 250
    readonly property int pulse: 1200
    readonly property int ripple: 400
    readonly property int tooltipDelay: 350
    readonly property int pageSlide: 12
    readonly property real pulseScale: 2.4
    readonly property real pulseOpacity: 0.6
    readonly property real rippleScale: 1.35
    readonly property real rippleOpacity: 0.9
    readonly property real pressScale: 0.97
    readonly property real disabledOpacity: 0.4
    readonly property real tintAlpha: 0.12
    readonly property real tintBorderAlpha: 0.4

    readonly property int windowWidth: 1200
    readonly property int windowHeight: 760
    readonly property int minimumWindowWidth: 960
    readonly property int minimumWindowHeight: 640
    readonly property int sidebarWidth: 88
    readonly property int sidebarButtonWidth: 76
    readonly property int sidebarButtonHeight: 58
    readonly property int logoSize: 34
    readonly property int iconSize: 22
    readonly property real iconLineWidth: 1.8
    readonly property int handIconSize: 26
    readonly property int statusDotSize: 14
    readonly property int pillHeight: 32
    readonly property int pillPadding: 12
    readonly property int chipHeight: 34
    readonly property int chipPadding: 12
    readonly property int chipGap: 6
    readonly property int vanishWidth: 156
    readonly property int vanishHeight: 48
    readonly property int switchTrackWidth: 44
    readonly property int switchTrackHeight: 26
    readonly property int switchKnobSize: 20
    readonly property int switchKnobInset: 3
    readonly property int switchCaptionWidth: 240
    readonly property int bannerPadding: 14
    readonly property int bannerDotSize: 8
    readonly property int bannerVerticalPadding: 10
    readonly property int bannerGap: 10
    readonly property int overlayChipGap: 6
    readonly property int switchGap: 12
    readonly property int switchHeight: 48
    readonly property int textLineGap: 2
    readonly property int thumbnailWidth: 224
    readonly property int thumbnailHeight: 126
    readonly property int thumbnailGap: 16
    readonly property int thumbnailBadgeSize: 26
    readonly property int sliderTrackHeight: 4
    readonly property int sliderHandleSize: 18
    readonly property int sliderHeight: 28
    readonly property int sectionPadding: 20
    readonly property int contentMaximumWidth: 720
    readonly property int toastMargin: 24
    readonly property int toastVisibleMilliseconds: 4000
    readonly property int dropOutlineWidth: 2
    readonly property int sliderCommitDelay: 400
    readonly property int secondsDecimals: 1
    readonly property int thumbnailSourceScale: 2
    readonly property real maskThreshold: 0.5
    readonly property real maskSpread: 1.0
    readonly property int toastMillisecondsPerCharacter: 60
    readonly property int addTileIconSize: 28
    readonly property string removeGlyph: "×"
    readonly property string addGlyph: "+"
    readonly property string bulletGlyph: "•"
    readonly property int stepBadgeSize: 32
    readonly property int stepBadgeTextSize: 15
    readonly property int overlayChipHeight: 28
    readonly property int overlayChipPadding: 11
    readonly property int overlayDotSize: 7
    readonly property int overlayMaximumWidth: 420
    readonly property int secondaryButtonHeight: 36
    readonly property int secondaryButtonPadding: 16
    readonly property int borderWidth: 1
    readonly property int rippleWidth: 2
    readonly property int focusRingWidth: 2
    readonly property int focusRingGap: 3

    readonly property int pageSlideDistance: isReducedMotion ? 0 : pageSlide

    function stateColor(linkState) {
        return stateColors[linkState] || faintText
    }

    function duration(milliseconds) {
        return isReducedMotion ? 0 : milliseconds
    }

    function tint(color, alpha) {
        return Qt.rgba(color.r, color.g, color.b, alpha)
    }
}
