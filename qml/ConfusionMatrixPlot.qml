import QtQuick

Rectangle {
    id: root
    property string title: "Matriks klasifikasi · semua fold uji"
    property string subtitle: ""
    property string modelLabel: "LDA"
    property var labels: []
    property var values: []

    property int hoverRow: -1
    property int hoverCol: -1

    color: "#ffffff"
    border.color: "#cbd5e1"
    border.width: 1
    radius: 6

    onTitleChanged: canvas.requestPaint()
    onSubtitleChanged: canvas.requestPaint()
    onModelLabelChanged: canvas.requestPaint()
    onLabelsChanged: { hoverRow = -1; hoverCol = -1; canvas.requestPaint(); }
    onValuesChanged: { hoverRow = -1; hoverCol = -1; canvas.requestPaint(); }

    function _cellColor(t) {
        // Multi-stop Blues ramp matching clean statistical confusion matrix styling
        var stops = [
            [0.00, 245, 249, 254],
            [0.22, 214, 229, 245],
            [0.50, 140, 187, 226],
            [0.78,  43, 120, 185],
            [1.00,   8,  72, 145]
        ];
        var clamped = Math.max(0.0, Math.min(1.0, t));
        for (var i = 0; i < stops.length - 1; i++) {
            var a = stops[i], b = stops[i + 1];
            if (clamped >= a[0] && clamped <= b[0]) {
                var u = (clamped - a[0]) / Math.max(1e-6, b[0] - a[0]);
                var r = Math.round(a[1] + (b[1] - a[1]) * u);
                var g = Math.round(a[2] + (b[2] - a[2]) * u);
                var bl = Math.round(a[3] + (b[3] - a[3]) * u);
                return "rgb(" + r + "," + g + "," + bl + ")";
            }
        }
        return "rgb(8,72,145)";
    }

    Canvas {
        id: canvas
        anchors.fill: parent
        anchors.margins: 8

        property real lastPadL: 64
        property real lastPadT: 40
        property real lastGw: 100
        property real lastGh: 100
        property int lastN: 0

        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()

        onPaint: {
            var ctx = getContext("2d");
            var W = width, H = height;
            ctx.clearRect(0, 0, W, H);
            ctx.fillStyle = "#ffffff";
            ctx.fillRect(0, 0, W, H);

            var n = root.labels ? root.labels.length : 0;
            var hasData = n > 0 && root.values && root.values.length === n * n;
            lastN = n;

            // Header title
            var headerText = root.subtitle && root.subtitle.length > 0
                ? ("Matriks klasifikasi · " + root.subtitle)
                : root.title;
            ctx.fillStyle = "#0f172a";
            ctx.font = "bold 13px Segoe UI, sans-serif";
            ctx.textAlign = "left";
            ctx.fillText(headerText, 12, 18);

            if (!hasData) {
                ctx.fillStyle = "#64748b";
                ctx.font = "12px Segoe UI, sans-serif";
                ctx.textAlign = "center";
                var emptyMsg = root.subtitle && root.subtitle.length > 0
                    ? root.subtitle
                    : "Belum ada data matriks klasifikasi — klik \"Jalankan Evaluasi PCA & ML\".";
                ctx.fillText(emptyMsg, W / 2, H / 2);
                return;
            }

            // Compute summary accuracy & color ceiling
            var total = 0, diag = 0, vmax = 0;
            var rowSums = [];
            var maxLblLen = 1;
            for (var r = 0; r < n; r++) {
                var rsum = 0;
                var sl = String(root.labels[r]);
                if (sl.length > maxLblLen) maxLblLen = sl.length;
                for (var c = 0; c < n; c++) {
                    var v = Number(root.values[r * n + c] || 0);
                    total += v;
                    rsum += v;
                    if (r === c) diag += v;
                    if (v > vmax) vmax = v;
                }
                rowSums.push(rsum);
            }
            if (vmax <= 0) vmax = 1;

            // Top-right accuracy summary badge
            var accPct = total > 0 ? (100.0 * diag / total).toFixed(1) : "0.0";
            var badgeText = root.modelLabel + " · Akurasi " + accPct + "% (" + Math.round(diag) + "/" + Math.round(total) + ")";
            ctx.fillStyle = "#0369a1";
            ctx.font = "bold 11px Segoe UI, sans-serif";
            ctx.textAlign = "right";
            ctx.fillText(badgeText, W - 10, 18);

            // Responsive margins for Y labels & (possibly rotated) X labels
            var padL = Math.min(138, Math.max(56, maxLblLen * 6.5 + 36));
            var padR = 16;
            var padT = 36;
            var rotateX = n >= 7 || (n >= 5 && maxLblLen > 6);
            var padB = rotateX ? Math.min(114, Math.max(78, maxLblLen * 5.2 + 36)) : 46;

            var gw = Math.max(40, W - padL - padR);
            var gh = Math.max(40, H - padT - padB);
            lastPadL = padL;
            lastPadT = padT;
            lastGw = gw;
            lastGh = gh;

            var cw = gw / n;
            var ch = gh / n;
            var cellFontSize = Math.max(8, Math.min(14, Math.floor(Math.min(cw, ch) * 0.34)));

            // Draw heatmap cells + counts
            for (var rr = 0; rr < n; rr++) {
                for (var cc = 0; cc < n; cc++) {
                    var val = Number(root.values[rr * n + cc] || 0);
                    var frac = vmax > 0 ? (val / vmax) : 0;
                    var x0 = padL + cc * cw;
                    var y0 = padT + rr * ch;

                    ctx.fillStyle = root._cellColor(frac);
                    ctx.fillRect(x0, y0, cw, ch);

                    // Crisp white cell grid border
                    ctx.strokeStyle = "#ffffff";
                    ctx.lineWidth = 1.5;
                    ctx.strokeRect(x0, y0, cw, ch);

                    // Centered count label with automatic foreground contrast
                    ctx.fillStyle = frac > 0.56 ? "#ffffff" : "#1e293b";
                    ctx.font = (val > 0 ? "600 " : "") + cellFontSize + "px Segoe UI, sans-serif";
                    ctx.textAlign = "center";
                    ctx.textBaseline = "middle";
                    ctx.fillText(String(Math.round(val)), x0 + cw * 0.5, y0 + ch * 0.5);
                }
            }
            ctx.textBaseline = "alphabetic";

            // Hovered cell highlight outline
            if (root.hoverRow >= 0 && root.hoverRow < n && root.hoverCol >= 0 && root.hoverCol < n) {
                var hx = padL + root.hoverCol * cw;
                var hy = padT + root.hoverRow * ch;
                ctx.strokeStyle = "#0284c7";
                ctx.lineWidth = 2.5;
                ctx.strokeRect(hx + 1, hy + 1, Math.max(2, cw - 2), Math.max(2, ch - 2));
            }

            // Outer frame hairline
            ctx.strokeStyle = "#cbd5e1";
            ctx.lineWidth = 1;
            ctx.strokeRect(padL, padT, gw, gh);

            // Row & column tick labels
            var tickFont = n > 10 ? 9 : 11;
            ctx.fillStyle = "#475569";
            ctx.font = tickFont + "px Segoe UI, sans-serif";

            // Row labels (Kelas asli)
            ctx.textAlign = "right";
            ctx.textBaseline = "middle";
            for (var r2 = 0; r2 < n; r2++) {
                var rl = String(root.labels[r2]).slice(0, 16);
                ctx.fillText(rl, padL - 8, padT + (r2 + 0.5) * ch);
            }
            ctx.textBaseline = "alphabetic";

            // Column labels (Kelas prediksi)
            for (var c2 = 0; c2 < n; c2++) {
                var cl = String(root.labels[c2]).slice(0, 14);
                var tx = padL + (c2 + 0.5) * cw;
                var ty = padT + gh + 16;
                if (rotateX) {
                    ctx.save();
                    ctx.translate(tx, padT + gh + 10);
                    ctx.rotate(-Math.PI / 5.5);
                    ctx.textAlign = "right";
                    ctx.fillText(cl, 0, 0);
                    ctx.restore();
                } else {
                    ctx.textAlign = "center";
                    ctx.fillText(cl, tx, ty);
                }
            }

            // Axis titles
            ctx.fillStyle = "#334155";
            ctx.font = "bold 11px Segoe UI, sans-serif";
            ctx.textAlign = "center";
            ctx.fillText("Kelas prediksi", padL + gw * 0.5, H - 4);

            ctx.save();
            ctx.translate(14, padT + gh * 0.5);
            ctx.rotate(-Math.PI / 2);
            ctx.textAlign = "center";
            ctx.fillText("Kelas asli", 0, 0);
            ctx.restore();
        }

        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            onPositionChanged: function(mouse) {
                var n = canvas.lastN;
                if (n <= 0) { root.hoverRow = -1; root.hoverCol = -1; return; }
                var gx = mouse.x - canvas.lastPadL;
                var gy = mouse.y - canvas.lastPadT;
                if (gx >= 0 && gx < canvas.lastGw && gy >= 0 && gy < canvas.lastGh) {
                    var col = Math.min(n - 1, Math.max(0, Math.floor((gx / canvas.lastGw) * n)));
                    var row = Math.min(n - 1, Math.max(0, Math.floor((gy / canvas.lastGh) * n)));
                    if (root.hoverRow !== row || root.hoverCol !== col) {
                        root.hoverRow = row;
                        root.hoverCol = col;
                        canvas.requestPaint();
                    }
                } else if (root.hoverRow !== -1 || root.hoverCol !== -1) {
                    root.hoverRow = -1;
                    root.hoverCol = -1;
                    canvas.requestPaint();
                }
            }
            onExited: {
                if (root.hoverRow !== -1 || root.hoverCol !== -1) {
                    root.hoverRow = -1;
                    root.hoverCol = -1;
                    canvas.requestPaint();
                }
            }
        }
    }

    // Floating cell breakdown pill on hover
    Rectangle {
        visible: root.hoverRow >= 0 && root.hoverCol >= 0 && root.labels && root.hoverRow < root.labels.length && root.hoverCol < root.labels.length && root.values && root.values.length === root.labels.length * root.labels.length
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        anchors.bottomMargin: 10
        anchors.rightMargin: 12
        height: 24
        width: hoverTxt.implicitWidth + 18
        radius: 6
        color: "#0f172a"
        opacity: 0.9

        Text {
            id: hoverTxt
            anchors.centerIn: parent
            color: "#ffffff"
            font.pixelSize: 11
            text: {
                if (!parent.visible) return "";
                var n = root.labels.length;
                var val = Number(root.values[root.hoverRow * n + root.hoverCol] || 0);
                var rsum = 0;
                for (var c = 0; c < n; c++) rsum += Number(root.values[root.hoverRow * n + c] || 0);
                var pct = rsum > 0 ? (100.0 * val / rsum).toFixed(1) : "0.0";
                return "Asli: " + root.labels[root.hoverRow] + " → Prediksi: " + root.labels[root.hoverCol] + " | " + Math.round(val) + " (" + pct + "%)";
            }
        }
    }
}
