import QtQuick

Rectangle {
    id: root
    property string title: "Metrics / Comparison"
    property string yLabel: "value"
    property var labels: []
    property var values: []
    property color barColor: "#2563eb"

    color: "#ffffff"
    border.color: "#cbd5e1"
    border.width: 1
    radius: 4

    onLabelsChanged: canvas.requestPaint()
    onValuesChanged: canvas.requestPaint()

    Canvas {
        id: canvas
        anchors.fill: parent
        anchors.margins: 6

        onPaint: {
            var ctx = getContext("2d");
            var W = width, H = height;
            ctx.clearRect(0, 0, W, H);
            ctx.fillStyle = "#ffffff";
            ctx.fillRect(0, 0, W, H);

            var padL = 115, padR = 24, padT = 24, padB = 26;
            var pw = Math.max(10, W - padL - padR);
            var ph = Math.max(10, H - padT - padB);

            ctx.fillStyle = "#0f172a";
            ctx.font = "bold 11px Segoe UI, sans-serif";
            ctx.textAlign = "left";
            ctx.fillText(root.title, 14, 14);

            if (!root.values || root.values.length === 0) {
                ctx.fillStyle = "#94a3b8";
                ctx.font = "11px Segoe UI, sans-serif";
                ctx.textAlign = "center";
                ctx.fillText("No values", padL + pw / 2, padT + ph / 2);
                return;
            }

            var vmax = 0;
            for (var i = 0; i < root.values.length; i++) {
                if (isFinite(root.values[i]) && root.values[i] > vmax) vmax = root.values[i];
            }
            if (vmax <= 0) vmax = 1.0;

            var n = root.values.length;
            var rowH = ph / n;
            var bh = Math.max(6, rowH * 0.62);

            ctx.strokeStyle = "#e2e8f0";
            for (var t = 0; t <= 4; t++) {
                var gx = padL + (t / 4) * pw;
                ctx.beginPath(); ctx.moveTo(gx, padT); ctx.lineTo(gx, padT + ph); ctx.stroke();
            }

            for (var r = 0; r < n; r++) {
                var val = Math.max(0, root.values[r]);
                var bw = (val / vmax) * pw;
                var by = padT + r * rowH + (rowH - bh) * 0.5;
                ctx.fillStyle = root.barColor;
                ctx.fillRect(padL, by, bw, bh);

                ctx.fillStyle = "#334155";
                ctx.font = "9px Segoe UI, sans-serif";
                ctx.textAlign = "right";
                var lbl = r < root.labels.length ? String(root.labels[r]) : String(r);
                ctx.fillText(lbl.slice(0, 18), padL - 6, by + bh * 0.72);
                ctx.textAlign = "left";
                ctx.fillText(val < 10 ? val.toFixed(3) : val.toFixed(1), padL + bw + 4, by + bh * 0.72);
            }

            ctx.strokeStyle = "#94a3b8";
            ctx.strokeRect(padL, padT, pw, ph);
        }
    }
}
