import QtQuick
import QtQuick.Layouts

Rectangle {
    id: step

    property int number
    property string title
    property string body
    property string linkState
    property string detail
    property var actions: []
    signal actionTriggered(string name)

    readonly property bool isDone: linkState === "ok"
    readonly property bool hasCheck: linkState.length > 0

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

    implicitHeight: row.implicitHeight + Theme.sectionPadding * 2
    radius: Theme.radiusLarge
    color: Theme.surface
    border.color: isDone ? Theme.tint(Theme.ok, Theme.tintBorderAlpha) : Theme.border
    border.width: Theme.borderWidth
    Accessible.role: Accessible.Grouping
    Accessible.name: [`Step ${number}: ${title}`, hasCheck ? (Theme.stateWords[linkState] || "checking") : "", detail]
        .filter((part) => part.length > 0).join(". ")
    Behavior on border.color { ColorAnimation { duration: Theme.duration(Theme.normal) } }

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
                Accessible.role: Accessible.Heading
            }
            Text {
                Layout.fillWidth: true
                visible: step.body.length > 0
                text: step.body
                color: Theme.mutedText
                font.pixelSize: Theme.bodySize
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            Text {
                Layout.fillWidth: true
                visible: step.detail.length > 0
                text: step.detail
                color: step.isDone ? Theme.ok : Theme.stateColor(step.linkState)
                font.pixelSize: Theme.labelSize
                font.weight: Font.Medium
                wrapMode: Text.Wrap
            }
            Flow {
                Layout.fillWidth: true
                visible: step.actions.length > 0 && !step.isDone
                spacing: Theme.spacingSmall

                Repeater {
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
