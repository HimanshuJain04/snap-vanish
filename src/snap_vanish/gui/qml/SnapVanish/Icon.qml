import QtQuick

Canvas {
    id: icon

    property string name
    property color color: Theme.mutedText
    property real lineWidth: Theme.iconLineWidth

    implicitWidth: Theme.iconSize
    implicitHeight: Theme.iconSize

    onColorChanged: requestPaint()
    onNameChanged: requestPaint()

    function roundedRect(context, x, y, width, height, radius) {
        context.beginPath()
        context.roundedRect(x, y, width, height, radius, radius)
        context.stroke()
    }

    function drawStudio(context, size) {
        roundedRect(context, size * 0.08, size * 0.28, size * 0.6, size * 0.44, size * 0.1)
        context.beginPath()
        context.moveTo(size * 0.68, size * 0.44)
        context.lineTo(size * 0.92, size * 0.3)
        context.lineTo(size * 0.92, size * 0.7)
        context.lineTo(size * 0.68, size * 0.56)
        context.closePath()
        context.stroke()
    }

    function drawBackgrounds(context, size) {
        roundedRect(context, size * 0.08, size * 0.16, size * 0.84, size * 0.68, size * 0.1)
        context.beginPath()
        context.moveTo(size * 0.14, size * 0.76)
        context.lineTo(size * 0.4, size * 0.48)
        context.lineTo(size * 0.58, size * 0.64)
        context.lineTo(size * 0.7, size * 0.54)
        context.lineTo(size * 0.86, size * 0.72)
        context.stroke()
        context.beginPath()
        context.arc(size * 0.68, size * 0.34, size * 0.07, 0, Math.PI * 2)
        context.stroke()
    }

    function drawSettings(context, size) {
        const rows = [0.28, 0.5, 0.72]
        const knobs = [0.66, 0.34, 0.56]
        for (let index = 0; index < rows.length; index++) {
            context.beginPath()
            context.moveTo(size * 0.12, size * rows[index])
            context.lineTo(size * 0.88, size * rows[index])
            context.stroke()
            context.beginPath()
            context.arc(size * knobs[index], size * rows[index], size * 0.08, 0, Math.PI * 2)
            context.fill()
        }
    }

    function drawSetup(context, size) {
        const rows = [0.28, 0.5, 0.72]
        for (let index = 0; index < rows.length; index++) {
            context.beginPath()
            context.moveTo(size * 0.12, size * rows[index])
            context.lineTo(size * 0.2, size * (rows[index] + 0.07))
            context.lineTo(size * 0.34, size * (rows[index] - 0.08))
            context.stroke()
            context.beginPath()
            context.moveTo(size * 0.46, size * rows[index])
            context.lineTo(size * 0.88, size * rows[index])
            context.stroke()
        }
    }

    function drawHand(context, size) {
        const fingers = [[0.3, 0.2], [0.43, 0.12], [0.56, 0.14], [0.69, 0.22]]
        for (const finger of fingers) {
            roundedRect(context, size * finger[0], size * finger[1], size * 0.1, size * 0.46, size * 0.05)
        }
        roundedRect(context, size * 0.28, size * 0.48, size * 0.52, size * 0.4, size * 0.16)
        context.beginPath()
        context.moveTo(size * 0.3, size * 0.62)
        context.lineTo(size * 0.14, size * 0.46)
        context.stroke()
    }

    onPaint: {
        const context = getContext("2d")
        const size = Math.min(width, height)
        context.reset()
        context.strokeStyle = color
        context.fillStyle = color
        context.lineWidth = lineWidth
        context.lineCap = "round"
        context.lineJoin = "round"
        const painters = {
            "studio": drawStudio,
            "backgrounds": drawBackgrounds,
            "settings": drawSettings,
            "setup": drawSetup,
            "hand": drawHand
        }
        const painter = painters[name]
        if (painter)
            painter(context, size)
    }
}
