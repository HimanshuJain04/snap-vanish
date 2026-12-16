import QtQuick
import QtQuick.Controls

AbstractButton {
    id: pill

    property string label
    property string linkState
    property string detail
    property bool isActionable: false
    property string actionDescription: "Opens Setup"
    property bool hasHadState: false

    readonly property string stateWord: Theme.stateWords[linkState] || "checking"

    implicitHeight: Theme.pillHeight
    implicitWidth: row.implicitWidth + Theme.pillPadding * 2
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Accessible.name: [`${label}: ${stateWord}`, detail].filter((part) => part.length > 0).join(". ")
    Accessible.role: isActionable ? Accessible.Button : Accessible.StaticText
    Accessible.description: isActionable ? actionDescription : ""

    ToolTip.visible: (hovered || visualFocus) && detail.length > 0
    ToolTip.delay: Theme.tooltipDelay
    ToolTip.text: isActionable ? `${detail}. Click to ${actionDescription.toLowerCase()}.` : detail

    onLinkStateChanged: {
        if (hasHadState && !Theme.isReducedMotion)
            pulse.restart()
        hasHadState = linkState.length > 0
    }

    background: Rectangle {
        radius: height / 2
        color: pill.isActionable && pill.hovered ? Theme.raisedHover : Theme.raised
        border.color: Theme.border
        border.width: Theme.borderWidth
        Behavior on color { ColorAnimation { duration: Theme.duration(Theme.fast) } }
        FocusRing { visible: pill.visualFocus; cornerRadius: parent.radius }
    }

    contentItem: Item {
        Row {
            id: row
            anchors.centerIn: parent
            spacing: Theme.spacingSmall

            Item {
                width: Theme.statusDotSize
                height: Theme.statusDotSize
                anchors.verticalCenter: parent.verticalCenter

                Rectangle {
                    id: halo
                    anchors.fill: parent
                    radius: width / 2
                    color: Theme.stateColor(pill.linkState)
                    opacity: 0
                }
                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: pill.linkState === "off" ? "transparent" : Theme.stateColor(pill.linkState)
                    border.color: Theme.stateColor(pill.linkState)
                    border.width: Theme.focusRingWidth
                    Behavior on color { ColorAnimation { duration: Theme.duration(Theme.normal) } }

                    Text {
                        anchors.centerIn: parent
                        text: Theme.stateGlyphs[pill.linkState] || ""
                        color: Theme.background
                        font.pixelSize: Theme.glyphSize
                        font.weight: Font.Black
                    }
                }
            }

            Text {
                text: pill.label
                color: Theme.text
                font.pixelSize: Theme.labelSize
                font.weight: Font.Medium
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    ParallelAnimation {
        id: pulse
        NumberAnimation { target: halo; property: "scale"; from: 1; to: Theme.pulseScale; duration: Theme.pulse; easing.type: Easing.OutCubic }
        NumberAnimation { target: halo; property: "opacity"; from: Theme.pulseOpacity; to: 0; duration: Theme.pulse; easing.type: Easing.OutCubic }
    }
}
