import QtQuick

Rectangle {
    id: root
    property string title: "PCA 2D Projection"
    property string xLabel: "PC1"
    property string yLabel: "PC2"
    property var xs: []
    property var ys: []
    property var labels: []

    property bool isZoomed: false
    property real viewXMin: -1
    property real viewXMax: 1
    property real viewYMin: -1
    property real viewYMax: 1
    property real autoXMin: -1
    property real autoXMax: 1
    property real autoYMin: -1
    property real autoYMax: 1
    property string _lastTitle: ""
    property real _prevAutoXMin: NaN
    property real _prevAutoXMax: NaN
    property string dragTool: "auto"

    color: "#ffffff"
    border.color: "#cbd5e1"
    border.width: 1
    radius: 4

    function resetZoom() {
        isZoomed = false;
        _syncAutoBounds(true);
        canvas.requestPaint();
    }

    function _syncAutoBounds(forceReset) {
        if (!xs || xs.length === 0) {
            autoXMin = -1; autoXMax = 1; autoYMin = -1; autoYMax = 1;
            isZoomed = false;
            return;
        }
        var xmin = Infinity, xmax = -Infinity, ymin = Infinity, ymax = -Infinity;
        for (var i = 0; i < xs.length; i++) {
            var xv = xs[i], yv = ys[i];
            if (isFinite(xv) && isFinite(yv)) {
                if (xv < xmin) xmin = xv; if (xv > xmax) xmax = xv;
                if (yv < ymin) ymin = yv; if (yv > ymax) ymax = yv;
            }
        }
        if (!isFinite(xmin) || xmax <= xmin) { xmin = -1; xmax = 1; }
        if (!isFinite(ymin) || ymax <= ymin) { ymin = -1; ymax = 1; }
        var dx = 0.08 * (xmax - xmin), dy = 0.08 * (ymax - ymin);
        xmin -= dx; xmax += dx; ymin -= dy; ymax += dy;

        var xSpan = Math.max(1e-9, xmax - xmin);
        var sameView = !forceReset && isZoomed && title === _lastTitle
            && isFinite(_prevAutoXMin) && isFinite(_prevAutoXMax)
            && Math.abs(xmin - _prevAutoXMin) <= 1e-5 * xSpan
            && Math.abs(xmax - _prevAutoXMax) <= 1e-5 * xSpan;

        autoXMin = xmin; autoXMax = xmax; autoYMin = ymin; autoYMax = ymax;
        _lastTitle = title; _prevAutoXMin = xmin; _prevAutoXMax = xmax;
        if (!sameView) {
            isZoomed = false;
            viewXMin = xmin; viewXMax = xmax; viewYMin = ymin; viewYMax = ymax;
        }
    }

    function zoomBy(factor, cxFrac, cyFrac, lockX, lockY) {
        if (!xs || xs.length === 0) return;
        if (!isZoomed) _syncAutoBounds(false);
        var curW = Math.max(1e-12, viewXMax - viewXMin);
        var curH = Math.max(1e-12, viewYMax - viewYMin);
        var baseW = Math.max(1e-12, autoXMax - autoXMin);
        var baseH = Math.max(1e-12, autoYMax - autoYMin);
        var anchorX = viewXMin + cxFrac * curW;
        var anchorY = viewYMax - cyFrac * curH;

        if (!lockX) {
            var newW = Math.max(baseW * 1e-5, Math.min(baseW * 2.0, curW * factor));
            viewXMin = anchorX - cxFrac * newW;
            viewXMax = viewXMin + newW;
        }
        if (!lockY) {
            var newH = Math.max(baseH * 1e-5, Math.min(baseH * 2.0, curH * factor));
            viewYMax = anchorY + cyFrac * newH;
            viewYMin = viewYMax - newH;
        }
        if (Math.abs((viewXMax - viewXMin) - baseW) <= baseW * 1e-3 &&
            Math.abs((viewYMax - viewYMin) - baseH) <= baseH * 1e-3 &&
            Math.abs(viewXMin - autoXMin) <= baseW * 1e-3) {
            resetZoom();
            return;
        }
        isZoomed = true;
        canvas.requestPaint();
    }

    onXsChanged: { _syncAutoBounds(false); canvas.requestPaint(); }
    onYsChanged: { _syncAutoBounds(false); canvas.requestPaint(); }
    onLabelsChanged: canvas.requestPaint()
    onTitleChanged: { _syncAutoBounds(false); canvas.requestPaint(); }

    Canvas {
        id: canvas
        anchors.fill: parent
        anchors.margins: 6

        readonly property real padL: 54
        readonly property real padR: 110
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
        property real hoverX: -1
        property real hoverY: -1
        property bool hoverInside: false

        function fmtTick(v, span) {
            if (Math.abs(v) >= 10000 || (Math.abs(v) > 0 && Math.abs(v) < 0.001)) {
                return v.toExponential(1);
            }
            if (span < 0.05) return v.toFixed(3);
            if (span < 0.5) return v.toFixed(2);
            if (span < 10.0) return v.toFixed(1);
            return v.toFixed(0);
        }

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

            if (!root.xs || root.xs.length === 0) {
                ctx.fillStyle = "#94a3b8";
                ctx.font = "11px Segoe UI, sans-serif";
                ctx.textAlign = "center";
                ctx.fillText("Click Run PCA & Evaluation", padL + pw / 2, padT + ph / 2);
                return;
            }

            if (!root.isZoomed && (!isFinite(root._prevAutoXMin) || !isFinite(root._prevAutoXMax))) {
                root._syncAutoBounds(false);
            }
            var xmin = root.isZoomed ? root.viewXMin : root.autoXMin;
            var xmax = root.isZoomed ? root.viewXMax : root.autoXMax;
            var ymin = root.isZoomed ? root.viewYMin : root.autoYMin;
            var ymax = root.isZoomed ? root.viewYMax : root.autoYMax;
            if (!isFinite(xmin) || xmax <= xmin) { xmin = -1; xmax = 1; }
            if (!isFinite(ymin) || ymax <= ymin) { ymin = -1; ymax = 1; }

            var spanX = xmax - xmin;
            var spanY = ymax - ymin;
            function toX(v) { return padL + ((v - xmin) / spanX) * pw; }
            function toY(v) { return padT + ph - ((v - ymin) / spanY) * ph; }

            ctx.strokeStyle = "#e2e8f0";
            ctx.lineWidth = 1;
            ctx.font = "9px Segoe UI, sans-serif";
            ctx.fillStyle = "#475569";
            for (var t = 0; t <= 4; t++) {
                var valY = ymin + (t / 4) * spanY;
                var py = toY(valY);
                ctx.beginPath(); ctx.moveTo(padL, py); ctx.lineTo(padL + pw, py); ctx.stroke();
                ctx.textAlign = "right";
                ctx.fillText(fmtTick(valY, spanY), padL - 4, py + 3);

                var valX = xmin + (t / 4) * spanX;
                var px = toX(valX);
                ctx.beginPath(); ctx.moveTo(px, padT); ctx.lineTo(px, padT + ph); ctx.stroke();
                ctx.textAlign = "center";
                ctx.fillText(fmtTick(valX, spanX), px, padT + ph + 12);
            }
            ctx.strokeStyle = "#94a3b8";
            ctx.strokeRect(padL, padT, pw, ph);

            var palette = [
                "#2563eb", "#dc2626", "#16a34a", "#d97706", "#7c3aed",
                "#0891b2", "#db2777", "#65a30d", "#ea580c", "#4f46e5",
                "#0d9488", "#9333ea", "#b45309", "#0284c7"
            ];
            var classMap = {};
            var classList = [];
            var ptRadius = root.isZoomed ? 4.2 : 3.5;

            ctx.save();
            ctx.beginPath(); ctx.rect(padL, padT, pw, ph); ctx.clip();
            for (var j = 0; j < root.xs.length; j++) {
                var lbl = root.labels && j < root.labels.length ? String(root.labels[j]) : "data";
                if (!(lbl in classMap)) {
                    classMap[lbl] = classList.length;
                    classList.push(lbl);
                }
                var pxPt = toX(root.xs[j]), pyPt = toY(root.ys[j]);
                if (!isFinite(pxPt) || !isFinite(pyPt)) continue;
                var col = palette[classMap[lbl] % palette.length];
                ctx.fillStyle = col;
                ctx.beginPath();
                ctx.arc(pxPt, pyPt, ptRadius, 0, Math.PI * 2);
                ctx.fill();
                if (root.isZoomed) {
                    ctx.strokeStyle = "#ffffff";
                    ctx.lineWidth = 0.8;
                    ctx.stroke();
                }
            }
            ctx.restore();

            // Legend right
            ctx.font = "9px Segoe UI, sans-serif";
            ctx.textAlign = "left";
            var maxShow = Math.min(14, classList.length);
            for (var c = 0; c < maxShow; c++) {
                var ly = padT + 10 + c * 14;
                ctx.fillStyle = palette[c % palette.length];
                ctx.beginPath(); ctx.arc(padL + pw + 10, ly - 3, 3.5, 0, Math.PI * 2); ctx.fill();
                ctx.fillStyle = "#334155";
                ctx.fillText(classList[c].slice(0, 14), padL + pw + 18, ly);
            }

            ctx.fillStyle = "#334155";
            ctx.font = "10px Segoe UI, sans-serif";
            ctx.textAlign = "center";
            ctx.fillText(root.xLabel, padL + pw / 2, H - 3);
            ctx.save();
            ctx.translate(12, padT + ph / 2);
            ctx.rotate(-Math.PI / 2);
            ctx.fillText(root.yLabel, 0, 0);
            ctx.restore();

            // Box-zoom rectangle overlay
            if (boxActive) {
                var bx = Math.min(boxStartX, boxEndX);
                var by = Math.min(boxStartY, boxEndY);
                var bw = Math.abs(boxEndX - boxStartX);
                var bh = Math.abs(boxEndY - boxStartY);
                ctx.save();
                ctx.fillStyle = "rgba(2, 132, 199, 0.14)";
                ctx.strokeStyle = "#0284c7";
                ctx.lineWidth = 1.4;
                ctx.setLineDash([4, 3]);
                ctx.fillRect(bx, by, bw, bh);
                ctx.strokeRect(bx, by, bw, bh);
                ctx.restore();
            }

            // Hover nearest point inspector
            if (hoverInside && !boxActive && !panActive) {
                var bestJ = -1, bestD2 = 16 * 16;
                for (var k = 0; k < root.xs.length; k++) {
                    var sx = toX(root.xs[k]), sy = toY(root.ys[k]);
                    if (sx < padL || sx > padL + pw || sy < padT || sy > padT + ph) continue;
                    var d2 = (sx - hoverX) * (sx - hoverX) + (sy - hoverY) * (sy - hoverY);
                    if (d2 < bestD2) { bestD2 = d2; bestJ = k; }
                }
                if (bestJ >= 0) {
                    var hx = toX(root.xs[bestJ]), hy = toY(root.ys[bestJ]);
                    var hLbl = root.labels && bestJ < root.labels.length ? String(root.labels[bestJ]) : "point";
                    ctx.save();
                    ctx.strokeStyle = "#0f172a";
                    ctx.lineWidth = 1.8;
                    ctx.beginPath(); ctx.arc(hx, hy, ptRadius + 2.5, 0, Math.PI * 2); ctx.stroke();
                    var tip = hLbl + " (" + fmtTick(root.xs[bestJ], spanX * 0.1) + ", " + fmtTick(root.ys[bestJ], spanY * 0.1) + ")";
                    ctx.font = "10px Consolas, monospace";
                    var tw = ctx.measureText(tip).width + 10;
                    var txBox = Math.min(padL + pw - tw - 4, Math.max(padL + 4, hx + 8));
                    var tyBox = Math.max(padT + 4, hy - 22);
                    ctx.fillStyle = "rgba(15, 23, 42, 0.88)";
                    ctx.fillRect(txBox, tyBox, tw, 17);
                    ctx.fillStyle = "#ffffff";
                    ctx.textAlign = "left";
                    ctx.fillText(tip, txBox + 5, tyBox + 12);
                    ctx.restore();
                }
            }
        }

        MouseArea {
            id: mouseArea
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            cursorShape: canvas.panActive ? Qt.ClosedHandCursor : ((root.dragTool === "pan" || (root.dragTool === "auto" && root.isZoomed)) ? Qt.OpenHandCursor : Qt.CrossCursor)

            property real startX: 0
            property real startY: 0
            property real panStartXMin: -1
            property real panStartXMax: 1
            property real panStartYMin: -1
            property real panStartYMax: 1

            function clampPlotX(x) { return Math.max(canvas.padL, Math.min(canvas.padL + canvas.pw, x)); }
            function clampPlotY(y) { return Math.max(canvas.padT, Math.min(canvas.padT + canvas.ph, y)); }

            onWheel: function(wheel) {
                if (!root.xs || root.xs.length === 0) return;
                if (mouseX < canvas.padL || mouseX > canvas.padL + canvas.pw || mouseY < canvas.padT || mouseY > canvas.padT + canvas.ph) {
                    return;
                }
                var fx = (mouseX - canvas.padL) / canvas.pw;
                var fy = (mouseY - canvas.padT) / canvas.ph;
                var factor = wheel.angleDelta.y > 0 ? 0.78 : 1.28;
                var lockX = (wheel.modifiers & Qt.ControlModifier) !== 0;
                var lockY = (wheel.modifiers & Qt.ShiftModifier) !== 0;
                root.zoomBy(factor, fx, fy, lockX, lockY);
                wheel.accepted = true;
            }

            onPressed: function(mouse) {
                if (!root.xs || root.xs.length === 0) return;
                if (mouse.x < canvas.padL || mouse.x > canvas.padL + canvas.pw || mouse.y < canvas.padT || mouse.y > canvas.padT + canvas.ph) {
                    return;
                }
                if (!root.isZoomed) root._syncAutoBounds(false);
                startX = mouse.x;
                startY = mouse.y;
                var wantBox = (mouse.button === Qt.RightButton)
                    || ((mouse.modifiers & Qt.ShiftModifier) !== 0)
                    || (root.dragTool === "box")
                    || (root.dragTool === "auto" && !root.isZoomed);
                if (wantBox) {
                    canvas.boxActive = true;
                    canvas.boxStartX = mouse.x;
                    canvas.boxStartY = mouse.y;
                    canvas.boxEndX = mouse.x;
                    canvas.boxEndY = mouse.y;
                } else {
                    canvas.panActive = true;
                    panStartXMin = root.viewXMin; panStartXMax = root.viewXMax;
                    panStartYMin = root.viewYMin; panStartYMax = root.viewYMax;
                }
                canvas.requestPaint();
            }

            onPositionChanged: function(mouse) {
                canvas.hoverX = mouse.x;
                canvas.hoverY = mouse.y;
                canvas.hoverInside = (mouse.x >= canvas.padL && mouse.x <= canvas.padL + canvas.pw && mouse.y >= canvas.padT && mouse.y <= canvas.padT + canvas.ph);
                if (canvas.boxActive) {
                    canvas.boxEndX = clampPlotX(mouse.x);
                    canvas.boxEndY = clampPlotY(mouse.y);
                } else if (canvas.panActive) {
                    var dxFrac = (mouse.x - startX) / canvas.pw;
                    var dyFrac = (mouse.y - startY) / canvas.ph;
                    var spanX = panStartXMax - panStartXMin;
                    var spanY = panStartYMax - panStartYMin;
                    root.viewXMin = panStartXMin - dxFrac * spanX;
                    root.viewXMax = panStartXMax - dxFrac * spanX;
                    root.viewYMin = panStartYMin + dyFrac * spanY;
                    root.viewYMax = panStartYMax + dyFrac * spanY;
                    root.isZoomed = true;
                }
                canvas.requestPaint();
            }

            onReleased: function(mouse) {
                if (canvas.boxActive) {
                    var x1 = Math.min(canvas.boxStartX, canvas.boxEndX);
                    var x2 = Math.max(canvas.boxStartX, canvas.boxEndX);
                    var y1 = Math.min(canvas.boxStartY, canvas.boxEndY);
                    var y2 = Math.max(canvas.boxStartY, canvas.boxEndY);
                    canvas.boxActive = false;
                    if ((x2 - x1) >= 8 && (y2 - y1) >= 8) {
                        var curXMin = root.isZoomed ? root.viewXMin : root.autoXMin;
                        var curXMax = root.isZoomed ? root.viewXMax : root.autoXMax;
                        var curYMin = root.isZoomed ? root.viewYMin : root.autoYMin;
                        var curYMax = root.isZoomed ? root.viewYMax : root.autoYMax;
                        var sX = curXMax - curXMin;
                        var sY = curYMax - curYMin;
                        root.viewXMin = curXMin + ((x1 - canvas.padL) / canvas.pw) * sX;
                        root.viewXMax = curXMin + ((x2 - canvas.padL) / canvas.pw) * sX;
                        root.viewYMax = curYMax - ((y1 - canvas.padT) / canvas.ph) * sY;
                        root.viewYMin = curYMax - ((y2 - canvas.padT) / canvas.ph) * sY;
                        root.isZoomed = true;
                    }
                }
                canvas.panActive = false;
                canvas.requestPaint();
            }

            onExited: {
                canvas.hoverInside = false;
                canvas.requestPaint();
            }

            onDoubleClicked: root.resetZoom()
        }

        Row {
            x: canvas.padL + 6
            y: canvas.padT + 6
            spacing: 3
            readonly property bool anyHovered: mouseArea.containsMouse || plusMa.containsMouse || minusMa.containsMouse || toolMa.containsMouse || resetMa.containsMouse
            visible: root.xs && root.xs.length > 0 && (anyHovered || root.isZoomed)
            opacity: anyHovered ? 0.96 : 0.78

            Rectangle {
                width: 20; height: 18; radius: 3
                color: "#f8fafc"; border.color: "#cbd5e1"
                Text { anchors.centerIn: parent; text: "+"; font.pixelSize: 11; font.bold: true; color: "#0f172a" }
                MouseArea { id: plusMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.zoomBy(0.7, 0.5, 0.5, false, false) }
            }
            Rectangle {
                width: 20; height: 18; radius: 3
                color: "#f8fafc"; border.color: "#cbd5e1"
                Text { anchors.centerIn: parent; text: "-"; font.pixelSize: 11; font.bold: true; color: "#0f172a" }
                MouseArea { id: minusMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.zoomBy(1.4, 0.5, 0.5, false, false) }
            }
            Rectangle {
                width: 34; height: 18; radius: 3
                color: root.dragTool === "box" ? "#0284c7" : "#f8fafc"
                border.color: root.dragTool === "box" ? "#0284c7" : "#cbd5e1"
                Text {
                    anchors.centerIn: parent
                    text: root.dragTool === "pan" ? "Pan" : (root.dragTool === "box" ? "Box" : (root.isZoomed ? "Pan" : "Box"))
                    font.pixelSize: 9; font.bold: true
                    color: root.dragTool === "box" ? "#ffffff" : "#0f172a"
                }
                MouseArea {
                    id: toolMa
                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        if (root.dragTool === "auto") root.dragTool = root.isZoomed ? "box" : "pan";
                        else if (root.dragTool === "box") root.dragTool = "pan";
                        else root.dragTool = "auto";
                    }
                }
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
