import QtQuick

Rectangle {
    id: root
    property string title: "STFT Spectrogram"
    property string xLabel: "time (s)"
    property string yLabel: "frequency (Hz)"
    property var valuesFlat: []
    property int nRows: 0
    property int nCols: 0
    property real xMin: 0
    property real xMax: 1
    property real yMin: 0
    property real yMax: 0.5

    property bool isZoomed: false
    property real viewXMin: 0
    property real viewXMax: 1
    property real viewYMin: 0
    property real viewYMax: 0.5
    property real _prevXMin: NaN
    property real _prevXMax: NaN
    property real _prevYMax: NaN

    color: "#ffffff"
    border.color: "#cbd5e1"
    border.width: 1
    radius: 4

    function resetZoom() {
        isZoomed = false;
        viewXMin = xMin; viewXMax = xMax;
        viewYMin = yMin; viewYMax = yMax;
        canvas.requestPaint();
    }

    function _syncBounds() {
        if (!isZoomed || _prevXMin !== xMin || _prevXMax !== xMax || _prevYMax !== yMax) {
            isZoomed = false;
            viewXMin = xMin; viewXMax = xMax;
            viewYMin = yMin; viewYMax = yMax;
        }
        _prevXMin = xMin; _prevXMax = xMax; _prevYMax = yMax;
    }

    function zoomBy(factor, cxFrac, cyFrac) {
        if (nRows <= 0 || nCols <= 0 || !valuesFlat || valuesFlat.length === 0) return;
        if (!isZoomed) _syncBounds();
        var baseW = Math.max(1e-9, xMax - xMin);
        var baseH = Math.max(1e-9, yMax - yMin);
        var curW = Math.max(1e-9, viewXMax - viewXMin);
        var curH = Math.max(1e-9, viewYMax - viewYMin);
        var ax = viewXMin + cxFrac * curW;
        var ay = viewYMax - cyFrac * curH;
        var newW = Math.max(baseW * 1e-4, Math.min(baseW, curW * factor));
        var newH = Math.max(baseH * 1e-4, Math.min(baseH, curH * factor));
        viewXMin = Math.max(xMin, Math.min(xMax - newW, ax - cxFrac * newW));
        viewXMax = viewXMin + newW;
        viewYMax = Math.min(yMax, Math.max(yMin + newH, ay + cyFrac * newH));
        viewYMin = viewYMax - newH;
        if (newW >= baseW * 0.99 && newH >= baseH * 0.99) { resetZoom(); return; }
        isZoomed = true;
        canvas.requestPaint();
    }

    onValuesFlatChanged: { _syncBounds(); canvas.requestPaint(); }

    Canvas {
        id: canvas
        anchors.fill: parent
        anchors.margins: 6

        readonly property real padL: 56
        readonly property real padR: 46
        readonly property real padT: 24
        readonly property real padB: 28
        readonly property real pw: Math.max(10, width - padL - padR)
        readonly property real ph: Math.max(10, height - padT - padB)

        property real boxStartX: -1
        property real boxStartY: -1
        property real boxEndX: -1
        property real boxEndY: -1
        property bool boxActive: false
        property bool panActive: false

        onPaint: {
            var ctx = getContext("2d");
            var W = width, H = height;
            ctx.clearRect(0, 0, W, H);
            ctx.fillStyle = "#ffffff";
            ctx.fillRect(0, 0, W, H);

            ctx.fillStyle = "#0f172a";
            ctx.font = "bold 11px Segoe UI, sans-serif";
            ctx.textAlign = "left";
            ctx.fillText(root.title, padL, 14);

            if (root.nRows <= 0 || root.nCols <= 0 || !root.valuesFlat || root.valuesFlat.length === 0) {
                ctx.fillStyle = "#94a3b8";
                ctx.font = "11px Segoe UI, sans-serif";
                ctx.textAlign = "center";
                ctx.fillText("No STFT data (signal shorter than nperseg or not computed)", padL + pw / 2, padT + ph / 2);
                return;
            }

            if (!root.isZoomed) root._syncBounds();
            var vxMin = root.isZoomed ? root.viewXMin : root.xMin;
            var vxMax = root.isZoomed ? root.viewXMax : root.xMax;
            var vyMin = root.isZoomed ? root.viewYMin : root.yMin;
            var vyMax = root.isZoomed ? root.viewYMax : root.yMax;
            var fullW = Math.max(1e-9, root.xMax - root.xMin);
            var fullH = Math.max(1e-9, root.yMax - root.yMin);
            var spanX = Math.max(1e-9, vxMax - vxMin);
            var spanY = Math.max(1e-9, vyMax - vyMin);

            var vmin = Infinity, vmax = -Infinity;
            for (var i = 0; i < root.valuesFlat.length; i++) {
                var v = root.valuesFlat[i];
                if (isFinite(v)) {
                    if (v < vmin) vmin = v;
                    if (v > vmax) vmax = v;
                }
            }
            if (!isFinite(vmin) || vmax <= vmin) { vmin = -60; vmax = 0; }

            function colorAt(norm) {
                var t = Math.max(0, Math.min(1, norm));
                var r = Math.round(240 * Math.pow(t, 1.5) + 15 * (1 - t));
                var g = Math.round(180 * t + 45 * (1 - t));
                var b = Math.round(255 * (1 - 0.5 * t));
                return "rgb(" + r + "," + g + "," + b + ")";
            }

            ctx.save();
            ctx.beginPath(); ctx.rect(padL, padT, pw, ph); ctx.clip();
            var cellDW = fullW / root.nCols;
            var cellDH = fullH / root.nRows;
            for (var row = 0; row < root.nRows; row++) {
                var y0 = root.yMin + row * cellDH;
                var y1 = y0 + cellDH;
                if (y1 < vyMin || y0 > vyMax) continue;
                var pyBottom = padT + ph - ((y0 - vyMin) / spanY) * ph;
                var pyTop = padT + ph - ((y1 - vyMin) / spanY) * ph;
                for (var col = 0; col < root.nCols; col++) {
                    var x0 = root.xMin + col * cellDW;
                    var x1 = x0 + cellDW;
                    if (x1 < vxMin || x0 > vxMax) continue;
                    var pxLeft = padL + ((x0 - vxMin) / spanX) * pw;
                    var pxRight = padL + ((x1 - vxMin) / spanX) * pw;
                    var val = root.valuesFlat[row * root.nCols + col];
                    var norm = (val - vmin) / (vmax - vmin);
                    ctx.fillStyle = colorAt(norm);
                    ctx.fillRect(pxLeft, pyTop, Math.ceil(pxRight - pxLeft), Math.ceil(pyBottom - pyTop));
                }
            }
            ctx.restore();

            // Colorbar
            var cbX = padL + pw + 8;
            for (var s = 0; s < ph; s++) {
                ctx.fillStyle = colorAt(1.0 - s / ph);
                ctx.fillRect(cbX, padT + s, 10, 2);
            }
            ctx.fillStyle = "#334155";
            ctx.font = "8px Segoe UI, sans-serif";
            ctx.textAlign = "left";
            ctx.fillText(vmax.toFixed(0) + " dB", cbX + 13, padT + 8);
            ctx.fillText(vmin.toFixed(0) + " dB", cbX + 13, padT + ph);

            // Axes
            ctx.strokeStyle = "#94a3b8";
            ctx.strokeRect(padL, padT, pw, ph);
            ctx.fillStyle = "#475569";
            ctx.font = "9px Segoe UI, sans-serif";
            for (var ty = 0; ty <= 4; ty++) {
                var valY = vyMin + (ty / 4) * spanY;
                var pyTick = padT + ph - (ty / 4) * ph;
                ctx.textAlign = "right";
                ctx.fillText(spanY < 0.05 ? valY.toFixed(4) : valY.toFixed(2), padL - 4, pyTick + 3);
            }
            for (var tx = 0; tx <= 4; tx++) {
                var valX = vxMin + (tx / 4) * spanX;
                var pxTick = padL + (tx / 4) * pw;
                ctx.textAlign = "center";
                ctx.fillText(spanX < 2.0 ? valX.toFixed(2) : valX.toFixed(0), pxTick, padT + ph + 12);
            }

            ctx.fillStyle = "#334155";
            ctx.font = "10px Segoe UI, sans-serif";
            ctx.fillText(root.xLabel, padL + pw / 2, H - 3);
            ctx.save();
            ctx.translate(11, padT + ph / 2);
            ctx.rotate(-Math.PI / 2);
            ctx.fillText(root.yLabel, 0, 0);
            ctx.restore();

            if (boxActive) {
                var bx = Math.min(boxStartX, boxEndX);
                var by = Math.min(boxStartY, boxEndY);
                ctx.save();
                ctx.fillStyle = "rgba(255, 255, 255, 0.18)";
                ctx.strokeStyle = "#ffffff";
                ctx.lineWidth = 1.4;
                ctx.setLineDash([4, 3]);
                ctx.fillRect(bx, by, Math.abs(boxEndX - boxStartX), Math.abs(boxEndY - boxStartY));
                ctx.strokeRect(bx, by, Math.abs(boxEndX - boxStartX), Math.abs(boxEndY - boxStartY));
                ctx.restore();
            }
        }

        MouseArea {
            id: mouseArea
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: canvas.panActive ? Qt.ClosedHandCursor : (root.isZoomed ? Qt.OpenHandCursor : Qt.CrossCursor)

            property real startX: 0
            property real startY: 0
            property real panXMin: 0
            property real panXMax: 1
            property real panYMin: 0
            property real panYMax: 0.5

            onWheel: function(wheel) {
                if (mouseX < canvas.padL || mouseX > canvas.padL + canvas.pw || mouseY < canvas.padT || mouseY > canvas.padT + canvas.ph) return;
                root.zoomBy(wheel.angleDelta.y > 0 ? 0.78 : 1.28, (mouseX - canvas.padL) / canvas.pw, (mouseY - canvas.padT) / canvas.ph);
                wheel.accepted = true;
            }
            onPressed: function(mouse) {
                if (root.nRows <= 0 || root.nCols <= 0) return;
                if (mouse.x < canvas.padL || mouse.x > canvas.padL + canvas.pw || mouse.y < canvas.padT || mouse.y > canvas.padT + canvas.ph) return;
                if (!root.isZoomed) root._syncBounds();
                startX = mouse.x; startY = mouse.y;
                if (mouse.button === Qt.RightButton || !root.isZoomed) {
                    canvas.boxActive = true;
                    canvas.boxStartX = mouse.x; canvas.boxStartY = mouse.y;
                    canvas.boxEndX = mouse.x; canvas.boxEndY = mouse.y;
                } else {
                    canvas.panActive = true;
                    panXMin = root.viewXMin; panXMax = root.viewXMax;
                    panYMin = root.viewYMin; panYMax = root.viewYMax;
                }
            }
            onPositionChanged: function(mouse) {
                if (canvas.boxActive) {
                    canvas.boxEndX = Math.max(canvas.padL, Math.min(canvas.padL + canvas.pw, mouse.x));
                    canvas.boxEndY = Math.max(canvas.padT, Math.min(canvas.padT + canvas.ph, mouse.y));
                    canvas.requestPaint();
                } else if (canvas.panActive) {
                    var w = panXMax - panXMin, h = panYMax - panYMin;
                    var nxMin = Math.max(root.xMin, Math.min(root.xMax - w, panXMin - ((mouse.x - startX) / canvas.pw) * w));
                    var nyMin = Math.max(root.yMin, Math.min(root.yMax - h, panYMin + ((mouse.y - startY) / canvas.ph) * h));
                    root.viewXMin = nxMin; root.viewXMax = nxMin + w;
                    root.viewYMin = nyMin; root.viewYMax = nyMin + h;
                    canvas.requestPaint();
                }
            }
            onReleased: {
                if (canvas.boxActive) {
                    var x1 = Math.min(canvas.boxStartX, canvas.boxEndX), x2 = Math.max(canvas.boxStartX, canvas.boxEndX);
                    var y1 = Math.min(canvas.boxStartY, canvas.boxEndY), y2 = Math.max(canvas.boxStartY, canvas.boxEndY);
                    canvas.boxActive = false;
                    if ((x2 - x1) >= 8 && (y2 - y1) >= 8) {
                        var sx = root.viewXMax - root.viewXMin, sy = root.viewYMax - root.viewYMin;
                        var cxMin = root.viewXMin, cyMax = root.viewYMax;
                        root.viewXMin = cxMin + ((x1 - canvas.padL) / canvas.pw) * sx;
                        root.viewXMax = cxMin + ((x2 - canvas.padL) / canvas.pw) * sx;
                        root.viewYMax = cyMax - ((y1 - canvas.padT) / canvas.ph) * sy;
                        root.viewYMin = cyMax - ((y2 - canvas.padT) / canvas.ph) * sy;
                        root.isZoomed = true;
                    }
                }
                canvas.panActive = false;
                canvas.requestPaint();
            }
            onDoubleClicked: root.resetZoom()
        }

        Row {
            x: canvas.padL + 6
            y: canvas.padT + 6
            spacing: 3
            readonly property bool anyHovered: mouseArea.containsMouse || plusMa.containsMouse || minusMa.containsMouse || resetMa.containsMouse
            visible: root.nRows > 0 && root.nCols > 0 && (anyHovered || root.isZoomed)
            opacity: anyHovered ? 0.96 : 0.78

            Rectangle {
                width: 20; height: 18; radius: 3
                color: "#f8fafc"; border.color: "#cbd5e1"
                Text { anchors.centerIn: parent; text: "+"; font.pixelSize: 11; font.bold: true; color: "#0f172a" }
                MouseArea { id: plusMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.zoomBy(0.7, 0.5, 0.5) }
            }
            Rectangle {
                width: 20; height: 18; radius: 3
                color: "#f8fafc"; border.color: "#cbd5e1"
                Text { anchors.centerIn: parent; text: "-"; font.pixelSize: 11; font.bold: true; color: "#0f172a" }
                MouseArea { id: minusMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.zoomBy(1.4, 0.5, 0.5) }
            }
            Rectangle {
                width: 38; height: 18; radius: 3
                visible: root.isZoomed
                color: "#eff6ff"; border.color: "#0284c7"
                Text { anchors.centerIn: parent; text: "Reset"; font.pixelSize: 9; font.bold: true; color: "#0369a1" }
                MouseArea { id: resetMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.resetZoom() }
            }
        }
    }
}
