import QtQuick
import QtQuick.Layouts

Rectangle {
    id: step

    property int number
    property string title
    property string body
    property var lines: []
    property bool isNumbered: true
    property string linkState
    property string detail
    property var actions: []
    signal actionTriggered(string name)

    readonly property bool isDone: linkState === "ok"
    readonly property bool hasCheck: linkState.length > 0
    property bool hasHadState: false

    function badgeColor() {
        if (!hasCheck)
            return Theme.raised
        return Theme.stateColor(linkState)
    }

    function badgeText() {
        if (isDone)
            return Theme.stateGlyphs["ok"]
        return `${number}`
    }

    function stateWord() {
        if (!hasCheck)
            return ""
        return Theme.stateWords[linkState] || ""
    }

    function focusFirstAction() {
        const button = actionRepeater.itemAt(0)
        if (button && button.visible)
            button.forceActiveFocus(Qt.TabFocusReason)
        else
            step.forceActiveFocus(Qt.TabFocusReason)
    }

    onLinkStateChanged: {
        if (hasHadState && hasCheck)
            Accessible.announce([`Step ${number}: ${stateWord()}`, detail].filter((part) => part.length > 0).join(". "))
        hasHadState = hasCheck
    }

    implicitHeight: row.implicitHeight + Theme.sectionPadding * 2
    radius: Theme.radiusLarge
    color: Theme.surface
    border.color: isDone ? Theme.tint(Theme.ok, Theme.tintBorderAlpha) : Theme.border
    border.width: Theme.borderWidth
    activeFocusOnTab: true
    Accessible.role: Accessible.Grouping
    Accessible.name: [`Step ${number}: ${title}`, stateWord(), detail].filter((part) => part.length > 0).join(". ")
    Accessible.description: [body, ...lines].filter((part) => part.length > 0).join(" ")
    Behavior on border.color { ColorAnimation { duration: Theme.duration(Theme.normal) } }

    FocusRing { visible: step.activeFocus; cornerRadius: step.radius }

    RowLayout {
        id: row
        anchors.fill: parent
        anchors.margins: Theme.sectionPadding
        spacing: Theme.spacing

        Rectangle {
            Layout.alignment: Qt.AlignTop
            implicitWidth: Theme.stepBadgeSize
            implicitHeight: Theme.stepBadgeSize
            radius: width / 2
            color: step.badgeColor()
            border.color: step.hasCheck ? "transparent" : Theme.switchOffBorder
            border.width: Theme.borderWidth
            Accessible.ignored: true
            Behavior on color { ColorAnimation { duration: Theme.duration(Theme.normal) } }

            Text {
                anchors.centerIn: parent
                text: step.badgeText()
                color: step.hasCheck ? Theme.background : Theme.text
                font.pixelSize: Theme.stepBadgeTextSize
                font.weight: Font.Bold
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.spacingSmall

            Text {
                Layout.fillWidth: true
                text: step.title
                color: Theme.text
                font.pixelSize: Theme.headingSize
                font.weight: Font.DemiBold
                wrapMode: Text.Wrap
                Accessible.ignored: true
            }
            Text {
                Layout.fillWidth: true
                visible: step.body.length > 0
                text: step.body
                color: Theme.mutedText
                font.pixelSize: Theme.bodySize
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                Accessible.ignored: true
            }
            Repeater {
                model: step.lines
                Text {
                    required property int index
                    required property string modelData
                    Layout.fillWidth: true
                    leftPadding: Theme.spacing
                    text: step.isNumbered ? `${index + 1}. ${modelData}` : `${Theme.bulletGlyph} ${modelData}`
                    color: Theme.mutedText
                    font.pixelSize: Theme.bodySize
                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                    Accessible.ignored: true
                }
            }
            Text {
                Layout.fillWidth: true
                visible: step.detail.length > 0
                text: step.detail
                color: Theme.stateColor(step.linkState)
                font.pixelSize: Theme.labelSize
                font.weight: Font.Medium
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                Accessible.ignored: true
            }
            Flow {
                Layout.fillWidth: true
                visible: step.actions.length > 0 && !step.isDone
                spacing: Theme.spacingSmall

                Repeater {
                    id: actionRepeater
                    model: step.actions
                    SecondaryButton {
                        required property var modelData
                        text: modelData.text
                        onClicked: step.actionTriggered(modelData.name)
                    }
                }
            }
        }
    }
}
