import QtQuick

Rectangle {
    id: root
    property string title: ""
    property string xLabel: ""
    property string yLabel: ""
    property string label1: "series 1"
    property string label2: "series 2"
    property string label3: "series 3"
    property color color1: "#94a3b8"
    property color color2: "#1f77b4"
    property color color3: "#ea580c"
    property bool showSeries1: true
    property bool showSeries2: true
    property bool showSeries3: false
    property var xs: []
    property var ys1: []
    property var ys2: []
    property var ys3: []
    property var markerXs: []
    property var markerYs: []
    property color markerColor: "#dc2626"
    property real thresholdY: NaN

    // Interactive zoom & pan viewport state
    property bool isZoomed: false
    property real viewXMin: 0
    property real viewXMax: 1
    property real viewYMin: -1
    property real viewYMax: 1
    property real autoXMin: 0
    property real autoXMax: 1
    property real autoYMin: -1
    property real autoYMax: 1
    property string _lastTitle: ""
    property real _prevAutoXMin: NaN
    property real _prevAutoXMax: NaN
    property string dragTool: "auto" // "auto" (box when unzoomed, pan when zoomed), "box", or "pan"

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
            autoXMin = 0; autoXMax = 1; autoYMin = -1; autoYMax = 1;
            isZoomed = false;
            return;
        }
        var xmin = Infinity, xmax = -Infinity;
        var ymin = Infinity, ymax = -Infinity;
        for (var i = 0; i < xs.length; i++) {
            var xv = xs[i];
            if (isFinite(xv)) {
                if (xv < xmin) xmin = xv;
                if (xv > xmax) xmax = xv;
            }
        }
        function scanY(arr) {
            if (!arr) return;
            for (var j = 0; j < arr.length; j++) {
                var yv = arr[j];
                if (isFinite(yv)) {
                    if (yv < ymin) ymin = yv;
                    if (yv > ymax) ymax = yv;
                }
            }
        }
        if (showSeries1) scanY(ys1);
        if (showSeries2) scanY(ys2);
        if (showSeries3) scanY(ys3);
        if (isFinite(thresholdY)) {
            if (thresholdY < ymin) ymin = thresholdY;
            if (thresholdY > ymax) ymax = thresholdY;
        }
        if (!isFinite(xmin) || !isFinite(xmax) || xmax <= xmin) { xmin = 0; xmax = 1; }
        if (!isFinite(ymin) || !isFinite(ymax)) { ymin = -1; ymax = 1; }
        if (Math.abs(ymax - ymin) < 1e-9) {
            ymin -= 1.0; ymax += 1.0;
        } else {
            var padY = 0.06 * (ymax - ymin);
            ymin -= padY; ymax += padY;
        }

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
    onYs1Changed: { _syncAutoBounds(false); canvas.requestPaint(); }
    onYs2Changed: { _syncAutoBounds(false); canvas.requestPaint(); }
    onYs3Changed: { _syncAutoBounds(false); canvas.requestPaint(); }
    onMarkerXsChanged: canvas.requestPaint()
    onMarkerYsChanged: canvas.requestPaint()
    onThresholdYChanged: { _syncAutoBounds(false); canvas.requestPaint(); }
    onTitleChanged: { _syncAutoBounds(false); canvas.requestPaint(); }

    Canvas {
        id: canvas
        anchors.fill: parent
        anchors.margins: 6

        readonly property real padL: 56
        readonly property real padR: 14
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
            if (span < 0.05) return v.toFixed(4);
            if (span < 0.5) return v.toFixed(3);
            if (span < 5.0) return v.toFixed(2);
            if (span < 50.0) return v.toFixed(1);
            return v.toFixed(0);
        }

        onPaint: {
            var ctx = getContext("2d");
            var W = width;
            var H = height;
            ctx.clearRect(0, 0, W, H);
            ctx.fillStyle = "#ffffff";
            ctx.fillRect(0, 0, W, H);

            ctx.fillStyle = "#0f172a";
            ctx.font = "bold 11px Segoe UI, sans-serif";
            ctx.textAlign = "left";
            ctx.fillText(root.title, padL, 14);

            // Legend top-right
            ctx.font = "10px Segoe UI, sans-serif";
            var lx = W - padR;
            function drawLegendItem(labelTxt, col, dashed) {
                var wTxt = ctx.measureText(labelTxt).width;
                ctx.fillStyle = "#334155";
                ctx.textAlign = "right";
                ctx.fillText(labelTxt, lx, 14);
                ctx.strokeStyle = col;
                ctx.lineWidth = dashed ? 1.4 : 2.0;
                ctx.setLineDash(dashed ? [4, 3] : []);
                ctx.beginPath();
                ctx.moveTo(lx - wTxt - 20, 10);
                ctx.lineTo(lx - wTxt - 4, 10);
                ctx.stroke();
                ctx.setLineDash([]);
                lx = lx - wTxt - 28;
            }
            if (root.showSeries3 && root.ys3 && root.ys3.length > 0) drawLegendItem(root.label3, root.color3, false);
            if (root.showSeries2 && root.ys2 && root.ys2.length > 0) drawLegendItem(root.label2, root.color2, false);
            if (root.showSeries1 && root.ys1 && root.ys1.length > 0) drawLegendItem(root.label1, root.color1, true);

            if (!root.xs || root.xs.length === 0) {
                ctx.fillStyle = "#94a3b8";
                ctx.font = "11px Segoe UI, sans-serif";
                ctx.textAlign = "center";
                ctx.fillText("Click Compute / Apply to render", padL + pw / 2, padT + ph / 2);
                return;
            }

            if (!root.isZoomed && (!isFinite(root._prevAutoXMin) || !isFinite(root._prevAutoXMax))) {
                root._syncAutoBounds(false);
            }
            var xmin = root.isZoomed ? root.viewXMin : root.autoXMin;
            var xmax = root.isZoomed ? root.viewXMax : root.autoXMax;
            var ymin = root.isZoomed ? root.viewYMin : root.autoYMin;
            var ymax = root.isZoomed ? root.viewYMax : root.autoYMax;
            if (!isFinite(xmin) || !isFinite(xmax) || xmax <= xmin) { xmin = 0; xmax = 1; }
            if (!isFinite(ymin) || !isFinite(ymax) || ymax <= ymin) { ymin = -1; ymax = 1; }

            var spanX = xmax - xmin;
            var spanY = ymax - ymin;
            function toX(v) { return padL + ((v - xmin) / spanX) * pw; }
            function toY(v) { return padT + ph - ((v - ymin) / spanY) * ph; }

            ctx.strokeStyle = "#e2e8f0";
            ctx.lineWidth = 1;
            ctx.font = "9px Segoe UI, sans-serif";
            ctx.fillStyle = "#475569";

            for (var ty = 0; ty <= 4; ty++) {
                var valY = ymin + (ty / 4) * spanY;
                var py = toY(valY);
                ctx.beginPath(); ctx.moveTo(padL, py); ctx.lineTo(padL + pw, py); ctx.stroke();
                ctx.textAlign = "right";
                ctx.fillText(fmtTick(valY, spanY), padL - 4, py + 3);
            }
            for (var tx = 0; tx <= 5; tx++) {
                var valX = xmin + (tx / 5) * spanX;
                var px = toX(valX);
                ctx.beginPath(); ctx.moveTo(px, padT); ctx.lineTo(px, padT + ph); ctx.stroke();
                ctx.textAlign = "center";
                ctx.fillText(fmtTick(valX, spanX), px, padT + ph + 12);
            }

            ctx.strokeStyle = "#94a3b8";
            ctx.strokeRect(padL, padT, pw, ph);

            ctx.fillStyle = "#334155";
            ctx.font = "10px Segoe UI, sans-serif";
            ctx.textAlign = "center";
            ctx.fillText(root.xLabel, padL + pw / 2, H - 3);
            ctx.save();
            ctx.translate(11, padT + ph / 2);
            ctx.rotate(-Math.PI / 2);
            ctx.fillText(root.yLabel, 0, 0);
            ctx.restore();

            function drawLine(arr, strokeCol, widthPx, dashed) {
                if (!arr || arr.length === 0) return;
                var len = Math.min(root.xs.length, arr.length);
                // Count visible points inside [xmin, xmax] so zoomed views show full sample resolution
                var visIdxs = [];
                for (var i = 0; i < len; i++) {
                    var xv = root.xs[i];
                    if (xv >= xmin - 0.05 * spanX && xv <= xmax + 0.05 * spanX) {
                        visIdxs.push(i);
                    }
                }
                if (visIdxs.length === 0) return;
                if (visIdxs[0] > 0) visIdxs.unshift(visIdxs[0] - 1);
                if (visIdxs[visIdxs.length - 1] < len - 1) visIdxs.push(visIdxs[visIdxs.length - 1] + 1);

                var stride = Math.max(1, Math.floor(visIdxs.length / 1500));
                ctx.save();
                ctx.beginPath(); ctx.rect(padL, padT, pw, ph); ctx.clip();
                ctx.strokeStyle = strokeCol;
                ctx.lineWidth = widthPx;
                ctx.setLineDash(dashed ? [4, 3] : []);
                ctx.beginPath();
                var started = false;
                for (var vi = 0; vi < visIdxs.length; vi += stride) {
                    var idx = visIdxs[vi];
                    var xv2 = root.xs[idx], yv = arr[idx];
                    if (!isFinite(xv2) || !isFinite(yv)) { started = false; continue; }
                    var sx = toX(xv2), sy = toY(yv);
                    if (!started) { ctx.moveTo(sx, sy); started = true; } else { ctx.lineTo(sx, sy); }
                }
                if (visIdxs.length > 1 && (visIdxs.length - 1) % stride !== 0) {
                    var lastIdx = visIdxs[visIdxs.length - 1];
                    var sxE = toX(root.xs[lastIdx]), syE = toY(arr[lastIdx]);
                    if (isFinite(sxE) && isFinite(syE)) ctx.lineTo(sxE, syE);
                }
                ctx.stroke();

                // When zoomed tightly (< 80 visible points), highlight individual sample vertices
                if (root.isZoomed && visIdxs.length <= 80 && !dashed) {
                    ctx.fillStyle = strokeCol;
                    for (var di = 0; di < visIdxs.length; di++) {
                        var idxD = visIdxs[di];
                        var xd = root.xs[idxD], yd = arr[idxD];
                        if (isFinite(xd) && isFinite(yd)) {
                            ctx.beginPath();
                            ctx.arc(toX(xd), toY(yd), 2.5, 0, Math.PI * 2);
                            ctx.fill();
                        }
                    }
                }
                ctx.restore();
            }

            if (root.showSeries1) drawLine(root.ys1, root.color1, 1.2, true);
            if (root.showSeries2) drawLine(root.ys2, root.color2, 1.7, false);
            if (root.showSeries3) drawLine(root.ys3, root.color3, 1.5, false);

            if (isFinite(root.thresholdY)) {
                var tyPx = toY(root.thresholdY);
                ctx.save();
                ctx.beginPath(); ctx.rect(padL, padT, pw, ph); ctx.clip();
                ctx.strokeStyle = "#dc2626";
                ctx.lineWidth = 1.2;
                ctx.setLineDash([5, 4]);
                ctx.beginPath(); ctx.moveTo(padL, tyPx); ctx.lineTo(padL + pw, tyPx); ctx.stroke();
                ctx.restore();
            }

            if (root.markerXs && root.markerYs && root.markerXs.length > 0) {
                ctx.save();
                ctx.beginPath(); ctx.rect(padL, padT, pw, ph); ctx.clip();
                ctx.strokeStyle = root.markerColor;
                ctx.lineWidth = 1.6;
                var ml = Math.min(root.markerXs.length, root.markerYs.length);
                for (var mi = 0; mi < ml; mi++) {
                    var mx = toX(root.markerXs[mi]), my = toY(root.markerYs[mi]);
                    if (isFinite(mx) && isFinite(my)) {
                        ctx.beginPath();
                        ctx.arc(mx, my, 4, 0, Math.PI * 2);
                        ctx.stroke();
                    }
                }
                ctx.restore();
            }

            // Box-zoom selection overlay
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

            // Nearest-sample hover crosshair readout
            if (hoverInside && !boxActive && !panActive) {
                var hx = xmin + ((hoverX - padL) / pw) * spanX;
                var bestIdx = -1, bestDist = Infinity;
                var primaryArr = (root.showSeries2 && root.ys2 && root.ys2.length > 0) ? root.ys2 :
                    ((root.showSeries1 && root.ys1 && root.ys1.length > 0) ? root.ys1 : root.ys3);
                if (primaryArr && primaryArr.length > 0) {
                    var maxN = Math.min(root.xs.length, primaryArr.length);
                    for (var si = 0; si < maxN; si++) {
                        var sx2 = toX(root.xs[si]), sy2 = toY(primaryArr[si]);
                        if (!isFinite(sx2) || !isFinite(sy2)) continue;
                        if (sx2 < padL || sx2 > padL + pw) continue;
                        var d2 = Math.abs(sx2 - hoverX);
                        if (d2 < bestDist) { bestDist = d2; bestIdx = si; }
                    }
                }
                if (bestIdx >= 0 && bestDist <= 18) {
                    var pxPt = toX(root.xs[bestIdx]), pyPt = toY(primaryArr[bestIdx]);
                    if (pyPt >= padT && pyPt <= padT + ph) {
                        ctx.save();
                        ctx.strokeStyle = "rgba(15, 23, 42, 0.25)";
                        ctx.setLineDash([3, 3]);
                        ctx.beginPath(); ctx.moveTo(pxPt, padT); ctx.lineTo(pxPt, padT + ph); ctx.stroke();
                        ctx.fillStyle = "#0284c7";
                        ctx.beginPath(); ctx.arc(pxPt, pyPt, 4, 0, Math.PI * 2); ctx.fill();
                        var txt = "(" + fmtTick(root.xs[bestIdx], spanX * 0.1) + ", " + fmtTick(primaryArr[bestIdx], spanY * 0.1) + ")";
                        ctx.font = "10px Consolas, monospace";
                        var tw = ctx.measureText(txt).width + 10;
                        var txBox = Math.min(padL + pw - tw - 4, Math.max(padL + 4, pxPt + 8));
                        var tyBox = Math.max(padT + 4, pyPt - 22);
                        ctx.fillStyle = "rgba(15, 23, 42, 0.86)";
                        ctx.fillRect(txBox, tyBox, tw, 17);
                        ctx.fillStyle = "#ffffff";
                        ctx.textAlign = "left";
                        ctx.fillText(txt, txBox + 5, tyBox + 12);
                        ctx.restore();
                    }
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
            property real panStartXMin: 0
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
            id: zoomControls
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
