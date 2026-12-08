import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import com.its.enose 1.0

ApplicationWindow {
    id: win
    visible: true
    width: 1380
    height: 880
    title: "E-Nose Signal Lab — Dashboard Analisis Sinyal (" + backend.backendName + ")"
    color: "#f1f5f9"
    palette.window: "#f1f5f9"
    palette.windowText: "#0f172a"
    palette.base: "#ffffff"
    palette.alternateBase: "#f8fafc"
    palette.text: "#0f172a"
    palette.button: "#ffffff"
    palette.buttonText: "#0f172a"
    palette.highlight: "#0284c7"
    palette.highlightedText: "#ffffff"

    property int activePage: 0
    property string _b5LastDataset: ""
    property bool b5Expanded: false
    property string b5ViewMode: "pca"
    property string b5CmModel: "lda"

    // --- Inline Modern Reusable Components ---
    component CleanCombo: ComboBox {
        id: control
        implicitHeight: 34
        font.pixelSize: 12
        leftPadding: 10
        rightPadding: 26

        contentItem: Text {
            text: control.displayText
            font: control.font
            color: control.enabled ? "#0f172a" : "#94a3b8"
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            leftPadding: 2
            rightPadding: 4
        }

        indicator: Canvas {
            x: control.width - width - 10
            y: (control.height - height) / 2
            width: 10
            height: 6
            onPaint: {
                var ctx = getContext("2d");
                ctx.clearRect(0, 0, width, height);
                ctx.strokeStyle = control.hovered || control.activeFocus ? "#0284c7" : "#475569";
                ctx.lineWidth = 1.6;
                ctx.lineCap = "round";
                ctx.lineJoin = "round";
                ctx.beginPath();
                ctx.moveTo(1, 1);
                ctx.lineTo(width / 2, height - 1);
                ctx.lineTo(width - 1, 1);
                ctx.stroke();
            }
            Connections {
                target: control
                function onHoveredChanged() { parent.requestPaint(); }
                function onActiveFocusChanged() { parent.requestPaint(); }
            }
        }

        background: Rectangle {
            radius: 8
            color: control.enabled ? "#ffffff" : "#f8fafc"
            border.width: (control.activeFocus || control.pressed || control.popup.visible) ? 1.5 : 1
            border.color: (control.activeFocus || control.pressed || control.popup.visible)
                ? "#0284c7" : (control.hovered ? "#94a3b8" : "#cbd5e1")
        }

        delegate: ItemDelegate {
            id: delItem
            width: control.popup.width - 8
            height: 32
            highlighted: control.highlightedIndex === index
            contentItem: Text {
                text: modelData
                color: (control.currentIndex === index) ? "#0369a1" : "#0f172a"
                font.pixelSize: 12
                font.bold: control.currentIndex === index
                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter
            }
            background: Rectangle {
                radius: 6
                color: (delItem.hovered || delItem.highlighted)
                    ? "#e0f2fe" : (control.currentIndex === index ? "#eff6ff" : "transparent")
            }
        }

        popup: Popup {
            y: control.height + 4
            width: Math.max(control.width, 190)
            implicitHeight: Math.min(340, contentItem.implicitHeight + 10)
            padding: 4
            contentItem: ListView {
                clip: true
                implicitHeight: contentHeight
                model: control.popup.visible ? control.delegateModel : null
                currentIndex: control.highlightedIndex
                ScrollIndicator.vertical: ScrollIndicator { }
            }
            background: Rectangle {
                color: "#ffffff"
                border.color: "#cbd5e1"
                border.width: 1
                radius: 8
            }
        }
    }

    component ActionButton: Button {
        id: abtn
        implicitHeight: 33
        leftPadding: 14
        rightPadding: 14
        font.pixelSize: 12
        font.bold: abtn.highlighted
        contentItem: Text {
            text: abtn.text
            font: abtn.font
            color: !abtn.enabled ? "#94a3b8" : (abtn.highlighted ? "#ffffff" : "#0f172a")
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        background: Rectangle {
            radius: 8
            color: !abtn.enabled
                ? "#f1f5f9"
                : (abtn.highlighted
                    ? (abtn.down ? "#0369a1" : (abtn.hovered ? "#0284c7" : "#0f4c81"))
                    : (abtn.down ? "#e2e8f0" : (abtn.hovered ? "#f1f5f9" : "#ffffff")))
            border.width: 1
            border.color: abtn.highlighted ? "#0f4c81" : (abtn.hovered ? "#94a3b8" : "#cbd5e1")
        }
    }

    component CardPanel: GroupBox {
        id: card
        topPadding: card.title.length > 0 ? 34 : 12
        leftPadding: 12
        rightPadding: 12
        bottomPadding: 12
        label: Text {
            x: 12
            y: 9
            text: card.title
            font.bold: true
            font.pixelSize: 12
            color: "#0f172a"
            visible: card.title.length > 0
        }
        background: Rectangle {
            color: "#ffffff"
            border.color: "#e2e8f0"
            border.width: 1
            radius: 10
        }
    }

    component NavStepButton: Rectangle {
        id: navBtn
        property int pageIndex: 0
        property string stepNumber: "1"
        property string stepTitle: ""
        property string stepSubtitle: ""
        readonly property bool isActive: win.activePage === navBtn.pageIndex

        Layout.fillWidth: true
        height: 54
        radius: 10
        color: isActive ? "#1e4976" : (navMouse.containsMouse ? "#173556" : "transparent")
        border.width: isActive ? 1 : 0
        border.color: isActive ? "#38bdf8" : "transparent"

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 10
            anchors.rightMargin: 10
            spacing: 10

            Rectangle {
                width: 26
                height: 26
                radius: 7
                color: navBtn.isActive ? "#2b6cb0" : "#1a365d"
                Text {
                    anchors.centerIn: parent
                    text: navBtn.stepNumber
                    font.pixelSize: 12
                    font.bold: true
                    color: navBtn.isActive ? "#ffffff" : "#93c5fd"
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Text {
                    Layout.fillWidth: true
                    text: navBtn.stepTitle
                    font.pixelSize: 12
                    font.bold: true
                    color: navBtn.isActive ? "#ffffff" : "#e2e8f0"
                    elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    text: navBtn.stepSubtitle
                    font.pixelSize: 10
                    color: navBtn.isActive ? "#bae6fd" : "#94a3b8"
                    elide: Text.ElideRight
                }
            }
        }

        MouseArea {
            id: navMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: win.activePage = navBtn.pageIndex
        }
    }

    Backend {
        id: backend
    }

    Connections {
        target: backend
        function onDataChanged() { win.syncSelectors(); }
    }

    readonly property var b1DespikeKeys: ["hampel", "median", "none"]
    readonly property var b1DespikeLabels: ["Hampel (outlier MAD)", "Filter Median", "Tanpa despike"]
    readonly property var b1BaseKeys: ["none", "difference", "relative", "fractional"]
    readonly property var b1BaseLabels: ["Tanpa koreksi baseline", "Selisih (difference)", "Relatif (ratio)", "Fraksional ((y-b)/b)"]
    readonly property var b1SmoothKeys: ["none", "savgol", "moving_average", "butter_lowpass"]
    readonly property var b1SmoothLabels: ["Tanpa pemulusan", "Savitzky–Golay", "Rerata bergerak (MA)", "Butterworth Low-pass"]

    readonly property var bab4FilterKeys: [
        "none", "moving_average", "gaussian", "savgol",
        "fir_lowpass", "fir_highpass", "fir_bandpass", "fir_bandstop",
        "butter_lowpass", "butter_highpass", "median", "hampel"
    ]
    readonly property var bab4FilterLabels: [
        "Tanpa filter (baseline saja)", "Rerata bergerak (MA)", "Pemulus Gaussian", "Savitzky–Golay",
        "FIR Hamming Low-pass", "FIR Hamming High-pass", "FIR Hamming Band-pass", "FIR Hamming Band-stop",
        "Butterworth IIR Low-pass", "Butterworth IIR High-pass", "Filter Median (non-linear)", "Filter Hampel (outlier MAD)"
    ]

    function syncSelectors() {
        if (backend.datasets && backend.datasets.length > 0) {
            var di = backend.datasets.indexOf(backend.currentDatasetLabel);
            if (di >= 0 && dsBox.currentIndex !== di) dsBox.currentIndex = di;
        }
        if (backend.recordings && backend.recordings.length > 0) {
            var ri = backend.recordings.indexOf(backend.currentRecordingLabel);
            if (ri >= 0 && recBox.currentIndex !== ri) recBox.currentIndex = ri;
        }
    }

    function refreshActivePlots() {
        var ch = Math.max(0, chanBox.currentIndex);
        backend.inspectActive(ch);
        if (activePage === 1) triggerBab2();
        else if (activePage === 2) triggerBab3();
        else if (activePage === 3) triggerBab4();
        else if (activePage === 4) {
            win._b5LastDataset = backend.currentDataset;
            backend.runBab5(backend.currentDataset, b5Preproc.currentText, b5Feat.currentText);
        }
        else if (activePage === 5) backend.runProject(backend.pActiveId);
    }

    function triggerBab2() {
        backend.runBab2(
            Math.max(0, chanBox.currentIndex),
            b2MaBox.value, b2GaussSlider.value, b2SgWin.value, b2SgPoly.value,
            b2MadSlider.value, b2TplStart.value, b2TplLen.value, b2TauSlider.value,
            b2UseClean.checked
        );
    }

    function triggerBab3() {
        var nfftVal = 0;
        if (b3NfftBox.currentText !== "Otomatis (2^n)") nfftVal = parseInt(b3NfftBox.currentText);
        backend.runBab3(
            Math.max(0, chanBox.currentIndex),
            nfftVal, b3WinBox.currentText, b3Detrend.checked, b3GoertzelK.value,
            b3WelchSeg.value, b3WelchOv.value, b3StftSeg.value, b3StftOv.value,
            b3UseClean.checked
        );
    }

    function triggerBab4() {
        var fk = bab4FilterKeys[b4FilterBox.currentIndex >= 0 ? b4FilterBox.currentIndex : 8];
        var bk = b1BaseKeys[b4BaseBox.currentIndex >= 0 ? b4BaseBox.currentIndex : 0];
        backend.runBab4(
            Math.max(0, chanBox.currentIndex),
            bk, fk, b4SizeBox.value,
            b4Cut1Slider.value, b4Cut2Slider.value, b4OrderBox.value,
            b4SigmaSlider.value, b4PhaseBox.checked, b4WinBox.currentText,
            b4UseClean.checked
        );
    }

    onActivePageChanged: {
        if (activePage === 1) triggerBab2();
        else if (activePage === 2) triggerBab3();
        else if (activePage === 3) triggerBab4();
        else if (activePage === 4 && (backend.b5PcaX.length === 0 || win._b5LastDataset !== backend.currentDataset)) {
            win._b5LastDataset = backend.currentDataset;
            backend.runBab5(backend.currentDataset, b5Preproc.currentText, b5Feat.currentText);
        } else if (activePage === 5 && backend.pLeftXs.length === 0 && backend.pLeftBarValues.length === 0) {
            backend.runProject(backend.pActiveId);
        }
    }

    // Dialogs
    FileDialog {
        id: openCsvDialog
        title: "Buka File CSV Terpadu E-Nose"
        nameFilters: ["File CSV (*.csv)", "Semua file (*)"]
        onAccepted: {
            if (backend.openFile(selectedFile)) {
                syncSelectors();
                chanBox.currentIndex = 0;
                refreshActivePlots();
            }
        }
    }

    FileDialog {
        id: exportCleanOneDialog
        title: "Ekspor Lembar Bersih (CSV)"
        fileMode: FileDialog.SaveFile
        nameFilters: ["File CSV (*.csv)"]
        onAccepted: backend.exportCleanCurrentCsv(selectedFile)
    }

    FolderDialog {
        id: exportCleanBatchDialog
        title: "Pilih Folder Output untuk Ekspor Batch Dataset Bersih"
        onAccepted: {
            backend.exportCleanDatasetBatch(
                selectedFolder,
                b1ExcludeSat.checked,
                b1RemSat.checked,
                b1DespikeKeys[b1DespikeBox.currentIndex >= 0 ? b1DespikeBox.currentIndex : 0],
                b1DespikeK.value,
                b1DespikeSig.value,
                b1BaseKeys[b1BaseBox.currentIndex >= 0 ? b1BaseBox.currentIndex : 0],
                b1BaseN.value,
                b1SmoothKeys[b1SmoothBox.currentIndex >= 0 ? b1SmoothBox.currentIndex : 0],
                b1SmoothK.value,
                b1Resample.checked
            );
        }
    }

    FileDialog {
        id: exportFftDialog
        title: "Ekspor Spektrum FFT (CSV)"
        fileMode: FileDialog.SaveFile
        nameFilters: ["File CSV (*.csv)"]
        onAccepted: backend.exportFftCsv(selectedFile)
    }

    FileDialog {
        id: exportFiltDialog
        title: "Ekspor Sinyal Terfilter (CSV)"
        fileMode: FileDialog.SaveFile
        nameFilters: ["File CSV (*.csv)"]
        onAccepted: backend.saveCsv(selectedFile)
    }

    FileDialog {
        id: exportFeatDialog
        title: "Ekspor Matriks Fitur (CSV)"
        fileMode: FileDialog.SaveFile
        nameFilters: ["File CSV (*.csv)"]
        onAccepted: backend.exportFeaturesCsv(selectedFile)
    }

    FileDialog {
        id: exportProjDialog
        title: "Ekspor Laporan Studi Kasus (JSON)"
        fileMode: FileDialog.SaveFile
        nameFilters: ["File JSON (*.json)"]
        onAccepted: backend.exportProjectJson(selectedFile)
    }

    Component.onCompleted: {
        b4FilterBox.currentIndex = 8; // Butterworth IIR Low-pass
        var init = backend.initialFile();
        if (init && init.length > 0) backend.openFile(init);
        else if (backend.datasets && backend.datasets.length > 0) backend.selectDataset(backend.datasets[0]);
        syncSelectors();
        backend.inspectActive(0);
        triggerBab2();
        triggerBab3();
        triggerBab4();
        var tabIdx = backend.initialTab();
        if (tabIdx >= 0 && tabIdx < 6) {
            activePage = tabIdx;
            if (tabIdx === 4) backend.runBab5(backend.currentDataset, b5Preproc.currentText, b5Feat.currentText);
            if (tabIdx === 5) backend.runProject(backend.initialProject());
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // ==================== LEFT NAVY SIDEBAR ====================
        Rectangle {
            Layout.preferredWidth: 230
            Layout.minimumWidth: 220
            Layout.maximumWidth: 245
            Layout.fillHeight: true
            color: "#0f233c"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 8

                // Brand Title
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Text {
                        text: "E-Nose Signal Lab"
                        font.pixelSize: 16
                        font.bold: true
                        color: "#ffffff"
                    }
                    Text {
                        text: "Pengolahan Sinyal Electronic Nose"
                        font.pixelSize: 10
                        color: "#93c5fd"
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: "#1e3a5f" }

                NavStepButton {
                    pageIndex: 0
                    stepNumber: "1"
                    stepTitle: "Data & Pembersihan"
                    stepSubtitle: "Inspeksi, despike & ekspor"
                }
                NavStepButton {
                    pageIndex: 1
                    stepNumber: "2"
                    stepTitle: "Konvolusi"
                    stepSubtitle: "Kernel dan dinamika"
                }
                NavStepButton {
                    pageIndex: 2
                    stepNumber: "3"
                    stepTitle: "DFT / Spektral"
                    stepSubtitle: "FFT, Welch, STFT & Goertzel"
                }
                NavStepButton {
                    pageIndex: 3
                    stepNumber: "4"
                    stepTitle: "Filter Digital"
                    stepSubtitle: "FIR, Butterworth & fase-nol"
                }
                NavStepButton {
                    pageIndex: 4
                    stepNumber: "5"
                    stepTitle: "Keputusan & ML"
                    stepSubtitle: "PCA, k-NN/LDA, regresi & drift"
                }
                NavStepButton {
                    pageIndex: 5
                    stepNumber: "6"
                    stepTitle: "Proyek P1–P8"
                    stepSubtitle: "Validasi studi kasus lengkap"
                }

                Item { Layout.fillHeight: true }

                Rectangle {
                    Layout.fillWidth: true
                    height: 68
                    radius: 8
                    color: "#152d4b"
                    border.color: "#1e3a5f"
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 9
                        spacing: 2
                        Text {
                            text: "Navigasi Grafik"
                            font.pixelSize: 10
                            font.bold: true
                            color: "#e2e8f0"
                        }
                        Text {
                            Layout.fillWidth: true
                            text: "Scroll: Zoom • Seret: Box/Pan\nKlik kanan: Box • Klik 2x: Reset"
                            font.pixelSize: 10
                            color: "#94a3b8"
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }

        // ==================== MAIN WORKSPACE AREA ====================
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // Top Dataset / Rekaman / Kanal Card
            Rectangle {
                Layout.fillWidth: true
                Layout.margins: 10
                Layout.bottomMargin: 4
                height: 70
                radius: 10
                color: "#ffffff"
                border.color: "#e2e8f0"
                border.width: 1

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    spacing: 10

                    ColumnLayout {
                        spacing: 3
                        Layout.preferredWidth: 132
                        Text { text: "Sumber data"; font.pixelSize: 11; color: "#475569" }
                        CleanCombo {
                            id: srcBox
                            Layout.fillWidth: true
                            model: ["Sampel (110)", "Dataset Lengkap"]
                            onActivated: {
                                if (backend.setSourceMode(currentText)) {
                                    win.syncSelectors();
                                    chanBox.currentIndex = 0;
                                    win.refreshActivePlots();
                                }
                            }
                        }
                    }

                    ColumnLayout {
                        spacing: 3
                        Layout.preferredWidth: 190
                        Text { text: "Dataset"; font.pixelSize: 11; color: "#475569" }
                        CleanCombo {
                            id: dsBox
                            Layout.fillWidth: true
                            model: backend.datasets
                            onActivated: {
                                if (backend.selectDataset(currentText)) {
                                    win.syncSelectors();
                                    chanBox.currentIndex = 0;
                                    win.refreshActivePlots();
                                }
                            }
                        }
                    }

                    ColumnLayout {
                        spacing: 3
                        Layout.fillWidth: true
                        Layout.minimumWidth: 180
                        Text { text: "Rekaman"; font.pixelSize: 11; color: "#475569" }
                        CleanCombo {
                            id: recBox
                            Layout.fillWidth: true
                            model: backend.recordings
                            onActivated: {
                                if (backend.selectRecording(currentText)) {
                                    chanBox.currentIndex = 0;
                                    win.refreshActivePlots();
                                }
                            }
                        }
                    }

                    ColumnLayout {
                        spacing: 3
                        Layout.preferredWidth: 112
                        Text { text: "Kanal"; font.pixelSize: 11; color: "#475569" }
                        CleanCombo {
                            id: chanBox
                            Layout.fillWidth: true
                            model: backend.channels
                            onActivated: win.refreshActivePlots()
                        }
                    }

                    ColumnLayout {
                        spacing: 3
                        Layout.preferredWidth: 145
                        Text { text: "Komputasi"; font.pixelSize: 11; color: "#475569" }
                        CleanCombo {
                            id: engineBox
                            Layout.fillWidth: true
                            model: backend.engines
                            onActivated: {
                                backend.setEngine(currentText);
                                win.refreshActivePlots();
                            }
                        }
                    }

                    ColumnLayout {
                        spacing: 3
                        Text { text: "File lain"; font.pixelSize: 11; color: "#475569" }
                        ActionButton {
                            text: "Buka CSV..."
                            implicitWidth: 96
                            implicitHeight: 34
                            onClicked: openCsvDialog.open()
                        }
                    }
                }
            }

            // Stacked Pages
            StackLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.margins: 10
                Layout.topMargin: 4
                currentIndex: win.activePage

                // ==================== PAGE 1: DATA & PEMBERSIHAN ====================
                RowLayout {
                    spacing: 10
                    ScrollView {
                        Layout.preferredWidth: 365
                        Layout.minimumWidth: 345
                        Layout.maximumWidth: 380
                        Layout.fillHeight: true
                        clip: true
                        ColumnLayout {
                            width: 345
                            spacing: 10

                            CardPanel {
                                title: "Diagnostik Dataset & Anomali"
                                Layout.fillWidth: true
                                Layout.preferredHeight: 185
                                TextArea {
                                    anchors.fill: parent
                                    readOnly: true
                                    color: "#0f172a"
                                    text: backend.cleanSummary
                                    font.family: "Consolas, monospace"
                                    font.pixelSize: 11
                                    background: Rectangle { color: "#f8fafc"; border.color: "#e2e8f0"; radius: 6 }
                                }
                            }

                            CardPanel {
                                title: "Parameter Pembersihan Data"
                                Layout.fillWidth: true
                                ColumnLayout {
                                    anchors.fill: parent
                                    spacing: 7
                                    CheckBox { id: b1RemSat; text: "Interpolasi titik saturasi (< -1000)"; checked: true }
                                    CheckBox { id: b1ExcludeSat; text: "Keluarkan file saturasi >1% saat ekspor batch"; checked: true }
                                    CheckBox { id: b1Resample; text: "Resampling stempel waktu ke grid seragam"; checked: false }

                                    GridLayout {
                                        columns: 2
                                        Layout.fillWidth: true
                                        rowSpacing: 6
                                        columnSpacing: 8
                                        Label { text: "Despike:"; color: "#334155" }
                                        CleanCombo { id: b1DespikeBox; model: win.b1DespikeLabels; Layout.fillWidth: true }
                                        Label { text: "Jendela k / nσ:"; color: "#334155" }
                                        RowLayout {
                                            SpinBox { id: b1DespikeK; from: 3; to: 51; stepSize: 2; value: 9 }
                                            Label { text: "/"; color: "#64748b" }
                                            SpinBox { id: b1DespikeSig; from: 1; to: 10; value: 3 }
                                        }
                                        Label { text: "Baseline:"; color: "#334155" }
                                        CleanCombo { id: b1BaseBox; model: win.b1BaseLabels; Layout.fillWidth: true }
                                        Label { text: "Sampel baseline:"; color: "#334155" }
                                        SpinBox { id: b1BaseN; from: 1; to: 300; value: 10; Layout.fillWidth: true }
                                        Label { text: "Pemulusan:"; color: "#334155" }
                                        CleanCombo { id: b1SmoothBox; model: win.b1SmoothLabels; Layout.fillWidth: true }
                                        Label { text: "Ukuran jendela:"; color: "#334155" }
                                        SpinBox { id: b1SmoothK; from: 3; to: 101; stepSize: 2; value: 11; Layout.fillWidth: true }
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        ActionButton {
                                            text: "Periksa Data Mentah"
                                            Layout.fillWidth: true
                                            onClicked: backend.inspectActive(Math.max(0, chanBox.currentIndex))
                                        }
                                        ActionButton {
                                            text: "Bersihkan Lembar"
                                            highlighted: true
                                            Layout.fillWidth: true
                                            onClicked: backend.cleanCurrentRecording(
                                                Math.max(0, chanBox.currentIndex),
                                                b1RemSat.checked,
                                                win.b1DespikeKeys[b1DespikeBox.currentIndex >= 0 ? b1DespikeBox.currentIndex : 0],
                                                b1DespikeK.value,
                                                b1DespikeSig.value,
                                                win.b1BaseKeys[b1BaseBox.currentIndex >= 0 ? b1BaseBox.currentIndex : 0],
                                                b1BaseN.value,
                                                win.b1SmoothKeys[b1SmoothBox.currentIndex >= 0 ? b1SmoothBox.currentIndex : 0],
                                                b1SmoothK.value,
                                                b1Resample.checked
                                            )
                                        }
                                    }
                                    ActionButton {
                                        text: "Ekspor Lembar Bersih (CSV)"
                                        Layout.fillWidth: true
                                        onClicked: exportCleanOneDialog.open()
                                    }
                                    ActionButton {
                                        text: "Bersihkan & Ekspor Semua Rekaman..."
                                        Layout.fillWidth: true
                                        onClicked: exportCleanBatchDialog.open()
                                    }
                                }
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 400
                        spacing: 10
                        Plot {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.preferredHeight: 280
                            title: "Sinyal Mentah vs Bersih (" + (chanBox.currentText || "kanal") + ")"
                            xLabel: "waktu (s)"
                            yLabel: "nilai"
                            label1: "mentah"
                            label2: "bersih"
                            xs: backend.cleanTime
                            ys1: backend.cleanRawCh
                            ys2: backend.cleanNewCh
                        }
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.preferredHeight: 260
                            spacing: 10
                            CardPanel {
                                title: "Statistik & Anomali per Kanal"
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.preferredWidth: 355
                                Layout.minimumWidth: 280
                                TextArea {
                                    anchors.fill: parent
                                    readOnly: true
                                    color: "#0f172a"
                                    text: backend.cleanTable
                                    font.family: "Consolas, monospace"
                                    font.pixelSize: 11
                                    background: Rectangle { color: "#f8fafc"; border.color: "#e2e8f0"; radius: 6 }
                                }
                            }
                            Plot {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.preferredWidth: 380
                                Layout.minimumWidth: 280
                                title: "Ikhtisar Multi-Kanal [0, 1]"
                                xLabel: "waktu (s)"
                                yLabel: "ternormalisasi"
                                label1: backend.channels.length > 0 ? backend.channels[0] : "ch0"
                                label2: backend.channels.length > 1 ? backend.channels[1] : "ch1"
                                label3: backend.channels.length > 2 ? backend.channels[2] : "ch2"
                                showSeries3: true
                                xs: backend.multiX
                                ys1: backend.multiY1
                                ys2: backend.multiY2
                                ys3: backend.multiY3
                            }
                        }
                    }
                }

                // ==================== PAGE 2: KONVOLUSI ====================
                RowLayout {
                    spacing: 10
                    ScrollView {
                        Layout.preferredWidth: 365
                        Layout.minimumWidth: 345
                        Layout.maximumWidth: 380
                        Layout.fillHeight: true
                        clip: true
                        ColumnLayout {
                            width: 345
                            spacing: 10

                            CardPanel {
                                title: "Parameter"
                                Layout.fillWidth: true
                                ColumnLayout {
                                    anchors.fill: parent
                                    spacing: 8

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 3
                                        Label { text: "Metode"; font.pixelSize: 11; color: "#475569" }
                                        CleanCombo {
                                            id: b2MethodBox
                                            Layout.fillWidth: true
                                            model: [
                                                "Savitzky–Golay",
                                                "Rerata bergerak",
                                                "Kernel Gaussian",
                                                "Turunan Savitzky–Golay",
                                                "Korelasi silang",
                                                "Kompensasi orde satu"
                                            ]
                                            onActivated: {
                                                if (currentText === "Korelasi silang") b2RightMode.checked = true;
                                                else if (currentText === "Kompensasi orde satu") b2RightMode.checked = false;
                                                win.triggerBab2();
                                            }
                                        }
                                    }

                                    CheckBox { id: b2UseClean; text: "Gunakan sinyal hasil pembersihan"; checked: true; enabled: backend.hasCleaned }
                                    CheckBox { id: b2ShowAll; text: "Tampilkan semua parameter lanjutan"; checked: false }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        visible: b2ShowAll.checked || b2MethodBox.currentIndex === 1
                                        GridLayout {
                                            columns: 2; Layout.fillWidth: true
                                            Label { text: "Panjang MA (M):"; color: "#334155" }
                                            SpinBox { id: b2MaBox; from: 3; to: 151; stepSize: 2; value: 15; Layout.fillWidth: true }
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        visible: b2ShowAll.checked || b2MethodBox.currentIndex === 2
                                        Label { text: "Sigma Gaussian: " + b2GaussSlider.value.toFixed(1); font.pixelSize: 11; color: "#334155" }
                                        Slider { id: b2GaussSlider; from: 0.5; to: 20.0; stepSize: 0.5; value: 4.0; Layout.fillWidth: true }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        visible: b2ShowAll.checked || b2MethodBox.currentIndex === 0 || b2MethodBox.currentIndex === 3
                                        GridLayout {
                                            columns: 2; Layout.fillWidth: true
                                            Label { text: "Jendela / orde SG:"; color: "#334155" }
                                            RowLayout {
                                                SpinBox { id: b2SgWin; from: 5; to: 101; stepSize: 2; value: 11 }
                                                SpinBox { id: b2SgPoly; from: 1; to: 5; value: 2 }
                                            }
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        visible: b2ShowAll.checked || b2MethodBox.currentIndex === 3
                                        Label { text: "Ambang deteksi onset = " + b2MadSlider.value.toFixed(1) + " × MAD"; font.pixelSize: 11; color: "#334155" }
                                        Slider { id: b2MadSlider; from: 1.5; to: 10.0; stepSize: 0.5; value: 4.0; Layout.fillWidth: true }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        visible: b2ShowAll.checked || b2MethodBox.currentIndex === 4
                                        GridLayout {
                                            columns: 2; Layout.fillWidth: true
                                            Label { text: "Awal / panjang template:"; color: "#334155" }
                                            RowLayout {
                                                SpinBox { id: b2TplStart; from: 0; to: 3500; value: 0 }
                                                SpinBox { id: b2TplLen; from: 5; to: 400; value: 40 }
                                            }
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        visible: b2ShowAll.checked || b2MethodBox.currentIndex === 5
                                        Label { text: "Konstanta waktu sensor τ: " + b2TauSlider.value.toFixed(1) + " s"; font.pixelSize: 11; color: "#334155" }
                                        Slider { id: b2TauSlider; from: 0.5; to: 30.0; stepSize: 0.5; value: 6.0; Layout.fillWidth: true }
                                    }

                                    ActionButton {
                                        text: "Hitung " + b2MethodBox.currentText
                                        highlighted: true
                                        Layout.fillWidth: true
                                        onClicked: win.triggerBab2()
                                    }
                                }
                            }

                            CardPanel {
                                title: "Ringkasan Konvolusi & Deteksi"
                                Layout.fillWidth: true
                                Layout.preferredHeight: 165
                                TextArea {
                                    anchors.fill: parent
                                    readOnly: true
                                    color: "#0f172a"
                                    text: backend.b2Summary
                                    font.family: "Consolas, monospace"
                                    font.pixelSize: 11
                                    background: Rectangle { color: "#f8fafc"; border.color: "#e2e8f0"; radius: 6 }
                                }
                            }
                        }
                    }

                    GridLayout {
                        columns: 2
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        rowSpacing: 10
                        columnSpacing: 10

                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Pemulusan (" + b2MethodBox.currentText + ")"
                            xLabel: "waktu (s)"; yLabel: "sinyal"
                            label1: "mentah"; label2: b2MethodBox.currentIndex === 2 ? "Gaussian" : (b2MethodBox.currentIndex === 1 ? "MA" : "SG"); label3: "MA"
                            showSeries3: b2MethodBox.currentIndex !== 1
                            xs: backend.b2Time
                            ys1: backend.b2Raw
                            ys2: b2MethodBox.currentIndex === 2 ? backend.b2Gauss : (b2MethodBox.currentIndex === 1 ? backend.b2Ma : backend.b2Sg)
                            ys3: b2MethodBox.currentIndex === 1 ? [] : backend.b2Ma
                            markerXs: backend.b2OnsetX; markerYs: backend.b2OnsetY
                        }
                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Respons Frekuensi Kernel |H(f)|"
                            xLabel: "frekuensi (Hz)"; yLabel: "|H| (dB)"
                            label1: "MA"; label2: "Gaussian"; label3: "SG"
                            showSeries3: true
                            xs: backend.b2Fk; ys1: backend.b2Hma; ys2: backend.b2Hg; ys3: backend.b2Hsg
                        }
                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Turunan & Ambang MAD"
                            xLabel: "waktu (s)"; yLabel: "dy/dt"
                            label1: "beda pusat"; label2: "turunan SG"
                            xs: backend.b2Time; ys1: backend.b2Dcd; ys2: backend.b2Dsg
                            thresholdY: backend.b2MadThresh
                        }
                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: b2RightMode.checked ? "Korelasi Silang Ternormalisasi (xcorr)" : "Kompensasi Dinamik Orde Satu (ĉ)"
                            xLabel: b2RightMode.checked ? "lag (s)" : "waktu (s)"
                            yLabel: b2RightMode.checked ? "r_xy" : "sinyal"
                            label1: b2RightMode.checked ? "" : "terukur"
                            label2: b2RightMode.checked ? "r_xy" : "kompensasi ĉ"
                            showSeries1: !b2RightMode.checked
                            xs: b2RightMode.checked ? backend.b2XcorrT : backend.b2Time
                            ys1: b2RightMode.checked ? [] : backend.b2Raw
                            ys2: b2RightMode.checked ? backend.b2XcorrR : backend.b2Chat
                            Switch {
                                id: b2RightMode
                                anchors.bottom: parent.bottom; anchors.right: parent.right; anchors.margins: 4
                                text: checked ? "xcorr" : "orde-1"
                                checked: true
                                scale: 0.78
                            }
                        }
                    }
                }

                // ==================== PAGE 3: DFT / SPEKTRAL ====================
                RowLayout {
                    spacing: 10
                    ScrollView {
                        Layout.preferredWidth: 365
                        Layout.minimumWidth: 345
                        Layout.maximumWidth: 380
                        Layout.fillHeight: true
                        clip: true
                        ColumnLayout {
                            width: 345
                            spacing: 10
                            CheckBox { id: b3UseClean; text: "Gunakan sinyal hasil pembersihan"; checked: true; enabled: backend.hasCleaned }

                            CardPanel {
                                title: "1. FFT Radix-2, Zero Padding & Jendela"
                                Layout.fillWidth: true
                                ColumnLayout {
                                    anchors.fill: parent
                                    spacing: 6
                                    GridLayout {
                                        columns: 2
                                        Layout.fillWidth: true
                                        rowSpacing: 6
                                        columnSpacing: 8
                                        Label { text: "Ukuran FFT:"; color: "#334155" }
                                        CleanCombo { id: b3NfftBox; model: ["Otomatis (2^n)", "64", "128", "256", "512", "1024", "2048", "4096"]; Layout.fillWidth: true }
                                        Label { text: "Fungsi jendela:"; color: "#334155" }
                                        CleanCombo { id: b3WinBox; model: ["hann", "hamming", "blackman", "rect"]; Layout.fillWidth: true }
                                    }
                                    CheckBox { id: b3Detrend; text: "Kurangi komponen DC rata-rata sebelum FFT"; checked: true }
                                    CheckBox { id: b3MultiCh; text: "Bandingkan 3 kanal sensor di grafik FFT"; checked: true }
                                    ActionButton { text: "Hitung Spektrum FFT"; highlighted: true; Layout.fillWidth: true; onClicked: win.triggerBab3() }
                                }
                            }

                            CardPanel {
                                title: "2. Goertzel, Welch PSD & STFT"
                                Layout.fillWidth: true
                                ColumnLayout {
                                    anchors.fill: parent
                                    spacing: 6
                                    GridLayout {
                                        columns: 2
                                        Layout.fillWidth: true
                                        rowSpacing: 6
                                        columnSpacing: 8
                                        Label { text: "Bin Goertzel (k):"; color: "#334155" }
                                        SpinBox { id: b3GoertzelK; from: 1; to: 500; value: 2; Layout.fillWidth: true }
                                        Label { text: "Welch seg / ov%:"; color: "#334155" }
                                        RowLayout {
                                            SpinBox { id: b3WelchSeg; from: 16; to: 1024; stepSize: 16; value: 128 }
                                            SpinBox { id: b3WelchOv; from: 0; to: 85; stepSize: 5; value: 50 }
                                        }
                                        Label { text: "STFT seg / ov%:"; color: "#334155" }
                                        RowLayout {
                                            SpinBox { id: b3StftSeg; from: 16; to: 512; stepSize: 16; value: 64 }
                                            SpinBox { id: b3StftOv; from: 0; to: 90; stepSize: 5; value: 75 }
                                        }
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        ActionButton { text: "Goertzel & Welch"; Layout.fillWidth: true; onClicked: win.triggerBab3() }
                                        ActionButton { text: "Hitung STFT"; Layout.fillWidth: true; onClicked: win.triggerBab3() }
                                    }
                                    ActionButton { text: "Ekspor Spektrum FFT (CSV)"; Layout.fillWidth: true; onClicked: exportFftDialog.open() }
                                }
                            }

                            CardPanel {
                                title: "Pembacaan Spektral & Goertzel"
                                Layout.fillWidth: true
                                Layout.preferredHeight: 160
                                TextArea {
                                    anchors.fill: parent
                                    readOnly: true
                                    color: "#0f172a"
                                    text: backend.b3Summary
                                    font.family: "Consolas, monospace"
                                    font.pixelSize: 11
                                    background: Rectangle { color: "#f8fafc"; border.color: "#e2e8f0"; radius: 6 }
                                }
                            }
                        }
                    }

                    GridLayout {
                        columns: 2
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        rowSpacing: 10
                        columnSpacing: 10

                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Spektrum Magnitudo FFT (jendela " + b3WinBox.currentText + ")"
                            xLabel: "frekuensi (Hz)"; yLabel: "|X(f)| (dB)"
                            label1: backend.b3FftLabel2; label2: backend.b3FftLabel1; label3: backend.b3FftLabel3
                            showSeries1: b3MultiCh.checked && backend.b3FftDb2.length > 0
                            showSeries3: b3MultiCh.checked && backend.b3FftDb3.length > 0
                            xs: backend.b3FftF; ys1: backend.b3FftDb2; ys2: backend.b3FftDb1; ys3: backend.b3FftDb3
                        }
                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "PSD: Periodogram vs Welch"
                            xLabel: "frekuensi (Hz)"; yLabel: "PSD (dB)"
                            label1: "Periodogram"; label2: "Welch"
                            xs: backend.b3PsdFPer; ys1: backend.b3PsdPer; ys2: backend.b3PsdWel
                        }
                        HeatmapPlot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Spektrogram Waktu–Frekuensi (STFT)"
                            xLabel: "waktu (s)"; yLabel: "frekuensi (Hz)"
                            valuesFlat: backend.b3StftFlat
                            nRows: backend.b3StftRows
                            nCols: backend.b3StftCols
                            xMin: backend.b3StftTmin; xMax: backend.b3StftTmax
                            yMin: 0; yMax: backend.b3StftFmax
                        }
                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Deskriptor Fourier (32 Bin DFT Pertama)"
                            xLabel: "bin k"; yLabel: "|X[k]|"
                            showSeries1: false; label2: "|X[k]|"
                            xs: backend.b3DescBins; ys2: backend.b3DescMags
                        }
                    }
                }

                // ==================== PAGE 4: FILTER DIGITAL ====================
                RowLayout {
                    spacing: 10
                    ScrollView {
                        Layout.preferredWidth: 365
                        Layout.minimumWidth: 345
                        Layout.maximumWidth: 380
                        Layout.fillHeight: true
                        clip: true
                        ColumnLayout {
                            width: 345
                            spacing: 10
                            CheckBox { id: b4UseClean; text: "Gunakan sinyal hasil pembersihan"; checked: false; enabled: backend.hasCleaned }

                            CardPanel {
                                title: "Desain Filter Digital & Baseline"
                                Layout.fillWidth: true
                                ColumnLayout {
                                    anchors.fill: parent
                                    spacing: 6
                                    Label { text: "Baseline:"; font.pixelSize: 11; color: "#475569" }
                                    CleanCombo { id: b4BaseBox; model: win.b1BaseLabels; Layout.fillWidth: true }
                                    Label { text: "Jenis filter:"; font.pixelSize: 11; color: "#475569" }
                                    CleanCombo { id: b4FilterBox; model: win.bab4FilterLabels; Layout.fillWidth: true }
                                    Label {
                                        text: "Frekuensi potong 1: " + b4Cut1Slider.value.toFixed(2) + " × Nyq = " + (b4Cut1Slider.value * backend.fs * 0.5).toFixed(4) + " Hz"
                                        font.pixelSize: 11; color: "#334155"
                                    }
                                    Slider { id: b4Cut1Slider; from: 0.02; to: 0.90; stepSize: 0.01; value: 0.10; Layout.fillWidth: true }
                                    Label {
                                        text: "Frekuensi potong 2 (BP/BS): " + b4Cut2Slider.value.toFixed(2) + " × Nyq = " + (b4Cut2Slider.value * backend.fs * 0.5).toFixed(4) + " Hz"
                                        font.pixelSize: 11; color: "#334155"
                                    }
                                    Slider { id: b4Cut2Slider; from: 0.05; to: 0.95; stepSize: 0.01; value: 0.35; Layout.fillWidth: true }

                                    GridLayout {
                                        columns: 2; Layout.fillWidth: true; rowSpacing: 6; columnSpacing: 8
                                        Label { text: "Tap / jendela:"; color: "#334155" }
                                        SpinBox { id: b4SizeBox; from: 3; to: 201; stepSize: 2; value: 21; Layout.fillWidth: true }
                                        Label { text: "Orde Butterworth:"; color: "#334155" }
                                        SpinBox { id: b4OrderBox; from: 1; to: 8; value: 4; Layout.fillWidth: true }
                                        Label { text: "Jendela spektrum:"; color: "#334155" }
                                        CleanCombo { id: b4WinBox; model: ["hann", "hamming", "blackman", "rect"]; Layout.fillWidth: true }
                                    }
                                    Label { text: "Sigma / n-sigma Hampel: " + b4SigmaSlider.value.toFixed(1); font.pixelSize: 11; color: "#334155" }
                                    Slider { id: b4SigmaSlider; from: 0.5; to: 15.0; stepSize: 0.5; value: 3.0; Layout.fillWidth: true }
                                    CheckBox { id: b4PhaseBox; text: "Gunakan fase-nol (filtfilt) sebagai keluaran aktif"; checked: true }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        ActionButton { text: "Terapkan Filter"; highlighted: true; Layout.fillWidth: true; onClicked: win.triggerBab4() }
                                        ActionButton { text: "Ekspor CSV"; Layout.fillWidth: true; onClicked: exportFiltDialog.open() }
                                    }
                                }
                            }

                            CardPanel {
                                title: "Fitur Sinyal & Pergeseran Fase"
                                Layout.fillWidth: true
                                Layout.preferredHeight: 235
                                TextArea {
                                    anchors.fill: parent
                                    readOnly: true
                                    color: "#0f172a"
                                    text: backend.featureText
                                    font.family: "Consolas, monospace"
                                    font.pixelSize: 11
                                    background: Rectangle { color: "#f8fafc"; border.color: "#e2e8f0"; radius: 6 }
                                }
                            }
                        }
                    }

                    GridLayout {
                        columns: 2
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        rowSpacing: 10
                        columnSpacing: 10

                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Domain Waktu (Asli vs Fase-Nol vs Kausal)"
                            xLabel: "waktu (s)"; yLabel: "sinyal"
                            label1: "dasar"; label2: "filtfilt"; label3: "lfilter"
                            showSeries3: true
                            xs: backend.timeAxis; ys1: backend.rawData; ys2: backend.filtData; ys3: backend.causalData
                        }
                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Spektrum Amplitudo Sebelum vs Sesudah"
                            xLabel: "frekuensi (Hz)"; yLabel: "|X| (dB)"
                            label1: "sebelum"; label2: "sesudah"
                            xs: backend.specF; ys1: backend.specX; ys2: backend.specY
                        }
                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Respons Magnitudo Filter |H(f)|"
                            xLabel: "frekuensi (Hz)"; yLabel: "dB"
                            label1: "kausal |H|"; label2: "aktif |H|"
                            xs: backend.respF; ys1: backend.respDbCausal; ys2: backend.respDb
                        }
                        Plot {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            title: "Tunda Grup τ_g(f)"
                            xLabel: "frekuensi (Hz)"; yLabel: "sampel"
                            showSeries1: false; label2: "group delay"
                            xs: backend.respF; ys2: backend.groupDelay
                        }
                    }
                }

                // ==================== PAGE 5: KEPUTUSAN & ML ====================
                RowLayout {
                    spacing: 10
                    ColumnLayout {
                        visible: !win.b5Expanded
                        Layout.preferredWidth: 365
                        Layout.minimumWidth: 345
                        Layout.maximumWidth: 380
                        Layout.fillHeight: true
                        spacing: 10

                        CardPanel {
                            title: "Evaluasi PCA, Klasifikasi & Regresi"
                            Layout.fillWidth: true
                            ColumnLayout {
                                anchors.fill: parent
                                spacing: 7
                                Label { text: "Dataset aktif: " + (backend.currentDatasetLabel || backend.currentDataset); font.bold: true; color: "#0f172a" }
                                GridLayout {
                                    columns: 2; Layout.fillWidth: true; rowSpacing: 6; columnSpacing: 8
                                    Label { text: "Pra-pemrosesan:"; color: "#334155" }
                                    CleanCombo {
                                        id: b5Preproc
                                        model: ["Savitzky–Golay", "Hampel + Savitzky–Golay", "Butterworth Low-pass", "Tanpa filter (Mentah)"]
                                        Layout.fillWidth: true
                                        onActivated: {
                                            win._b5LastDataset = backend.currentDataset;
                                            backend.runBab5(backend.currentDataset, currentText, b5Feat.currentText);
                                        }
                                    }
                                    Label { text: "Ekstraksi fitur:"; color: "#334155" }
                                    CleanCombo {
                                        id: b5Feat
                                        model: ["5 Fitur Domain Waktu", "16 Bin Deskriptor DFT"]
                                        Layout.fillWidth: true
                                        onActivated: {
                                            win._b5LastDataset = backend.currentDataset;
                                            backend.runBab5(backend.currentDataset, b5Preproc.currentText, currentText);
                                        }
                                    }
                                }
                                ActionButton {
                                    text: "Jalankan Evaluasi PCA & ML"
                                    highlighted: true
                                    Layout.fillWidth: true
                                    onClicked: backend.runBab5(backend.currentDataset, b5Preproc.currentText, b5Feat.currentText)
                                }
                                ActionButton {
                                    text: "Ekspor Matriks Fitur (CSV)"
                                    Layout.fillWidth: true
                                    onClicked: exportFeatDialog.open()
                                }
                            }
                        }

                        CardPanel {
                            title: "Hasil Validasi Silang / Regresi / Drift"
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            TextArea {
                                anchors.fill: parent
                                readOnly: true
                                color: "#0f172a"
                                text: backend.b5Summary
                                font.family: "Consolas, monospace"
                                font.pixelSize: 11
                                background: Rectangle { color: "#f8fafc"; border.color: "#e2e8f0"; radius: 6 }
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 400
                        spacing: 8

                        // Header bar: View toggle (PCA & Skor vs Matriks klasifikasi), model toggle, Perbesar grafik
                        Rectangle {
                            Layout.fillWidth: true
                            height: 42
                            radius: 8
                            color: "#ffffff"
                            border.color: "#e2e8f0"
                            border.width: 1

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 8
                                anchors.rightMargin: 8
                                spacing: 6

                                ActionButton {
                                    text: "PCA & Skor"
                                    highlighted: win.b5ViewMode === "pca"
                                    implicitHeight: 28
                                    leftPadding: 11
                                    rightPadding: 11
                                    font.pixelSize: 11
                                    onClicked: win.b5ViewMode = "pca"
                                }
                                ActionButton {
                                    text: "Matriks klasifikasi"
                                    highlighted: win.b5ViewMode === "cm"
                                    implicitHeight: 28
                                    leftPadding: 11
                                    rightPadding: 11
                                    font.pixelSize: 11
                                    onClicked: win.b5ViewMode = "cm"
                                }

                                Rectangle {
                                    visible: win.b5ViewMode === "cm" && backend.b5CmLabels.length > 0
                                    width: 1; height: 20; color: "#cbd5e1"
                                }
                                Label {
                                    visible: win.b5ViewMode === "cm" && backend.b5CmLabels.length > 0
                                    text: "Model:"
                                    font.pixelSize: 11
                                    color: "#475569"
                                }
                                ActionButton {
                                    visible: win.b5ViewMode === "cm" && backend.b5CmLabels.length > 0
                                    text: "LDA"
                                    highlighted: win.b5CmModel === "lda"
                                    implicitHeight: 26
                                    leftPadding: 10
                                    rightPadding: 10
                                    font.pixelSize: 11
                                    onClicked: win.b5CmModel = "lda"
                                }
                                ActionButton {
                                    visible: win.b5ViewMode === "cm" && backend.b5CmLabels.length > 0
                                    text: "k-NN"
                                    highlighted: win.b5CmModel === "knn"
                                    implicitHeight: 26
                                    leftPadding: 10
                                    rightPadding: 10
                                    font.pixelSize: 11
                                    onClicked: win.b5CmModel = "knn"
                                }

                                Item { Layout.fillWidth: true }

                                ActionButton {
                                    text: win.b5Expanded ? "Tampilan normal" : "Perbesar grafik"
                                    implicitHeight: 28
                                    leftPadding: 11
                                    rightPadding: 11
                                    font.pixelSize: 11
                                    onClicked: win.b5Expanded = !win.b5Expanded
                                }
                            }
                        }

                        StackLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            currentIndex: win.b5ViewMode === "cm" ? 1 : 0

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                spacing: 10

                                ScatterPlot {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.preferredWidth: 440
                                    Layout.minimumWidth: 260
                                    title: "Proyeksi PCA 2D (" + (backend.currentDatasetLabel || backend.currentDataset) + ")"
                                    xs: backend.b5PcaX
                                    ys: backend.b5PcaY
                                    labels: backend.b5PcaLabels
                                }
                                BarPlot {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.preferredWidth: 440
                                    Layout.minimumWidth: 260
                                    title: backend.currentDataset === "calibration" ? "Silhouette Drift Antar-Batch per Kimia" : "Akurasi Model / R² (%)"
                                    labels: backend.b5BarLabels
                                    values: backend.b5BarValues
                                }
                            }

                            ConfusionMatrixPlot {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                subtitle: backend.b5CmSubtitle
                                modelLabel: win.b5CmModel === "knn" ? "k-NN" : "LDA"
                                labels: backend.b5CmLabels
                                values: win.b5CmModel === "knn" ? backend.b5CmKnn : backend.b5CmLda
                            }
                        }
                    }
                }

                // ==================== PAGE 6: PROYEK P1-P8 ====================
                RowLayout {
                    spacing: 10
                    ColumnLayout {
                        Layout.preferredWidth: 385
                        Layout.minimumWidth: 360
                        Layout.maximumWidth: 400
                        Layout.fillHeight: true
                        spacing: 10

                        CardPanel {
                            title: "Paket Studi Kasus (P1 – P8)"
                            Layout.fillWidth: true
                            ColumnLayout {
                                anchors.fill: parent
                                spacing: 5
                                ActionButton { text: "P1. Penyaringan Pembusukan Daging"; highlighted: backend.pActiveId === "P1"; Layout.fillWidth: true; onClicked: backend.runProject("P1") }
                                ActionButton { text: "P2. Deteksi Pemalsuan & Dither"; highlighted: backend.pActiveId === "P2"; Layout.fillWidth: true; onClicked: backend.runProject("P2") }
                                ActionButton { text: "P3. Keputusan Cepat 30 dtk (Explosives)"; highlighted: backend.pActiveId === "P3"; Layout.fillWidth: true; onClicked: backend.runProject("P3") }
                                ActionButton { text: "P4. Siklus Paparan Larik Polimer"; highlighted: backend.pActiveId === "P4"; Layout.fillWidth: true; onClicked: backend.runProject("P4") }
                                ActionButton { text: "P5. Modulasi Termal sebagai Sinyal"; highlighted: backend.pActiveId === "P5"; Layout.fillWidth: true; onClicked: backend.runProject("P5") }
                                ActionButton { text: "P6. Kompensasi Drift Lintas-Batch"; highlighted: backend.pActiveId === "P6"; Layout.fillWidth: true; onClicked: backend.runProject("P6") }
                                ActionButton { text: "P7. Regresi & Ketahanan NH₃/H₂"; highlighted: backend.pActiveId === "P7"; Layout.fillWidth: true; onClicked: backend.runProject("P7") }
                                ActionButton { text: "P8. Fusi MOS + NIR Tidak Seragam"; highlighted: backend.pActiveId === "P8"; Layout.fillWidth: true; onClicked: backend.runProject("P8") }
                                ActionButton { text: "Ekspor Laporan Studi Kasus (JSON)"; Layout.fillWidth: true; onClicked: exportProjDialog.open() }
                            }
                        }

                        CardPanel {
                            title: "Ringkasan & Metrik " + backend.pActiveId
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            TextArea {
                                anchors.fill: parent
                                readOnly: true
                                color: "#0f172a"
                                text: backend.pSummary
                                font.family: "Consolas, monospace"
                                font.pixelSize: 11
                                background: Rectangle { color: "#f8fafc"; border.color: "#e2e8f0"; radius: 6 }
                            }
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 420
                        spacing: 10

                        StackLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            currentIndex: backend.pLeftIsBar ? 1 : 0

                            Plot {
                                title: backend.pLeftTitle
                                xLabel: backend.pLeftXLabel
                                yLabel: backend.pLeftYLabel
                                label1: backend.pLeftLabel1
                                label2: backend.pLeftLabel2
                                label3: backend.pLeftLabel3
                                showSeries1: backend.pLeftYs1.length > 0
                                showSeries3: backend.pLeftYs3.length > 0
                                xs: backend.pLeftXs
                                ys1: backend.pLeftYs1
                                ys2: backend.pLeftYs2
                                ys3: backend.pLeftYs3
                                markerXs: backend.pLeftMx
                                markerYs: backend.pLeftMy
                            }

                            BarPlot {
                                title: backend.pLeftTitle
                                labels: backend.pLeftBarLabels
                                values: backend.pLeftBarValues
                            }
                        }

                        StackLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            currentIndex: backend.pRightMode === "bar" ? 0 : (backend.pRightMode === "line" ? 1 : 2)

                            BarPlot {
                                title: backend.pRightTitle
                                labels: backend.pRightBarLabels
                                values: backend.pRightBarValues
                                barColor: "#0284c7"
                            }

                            Plot {
                                title: backend.pRightTitle
                                xLabel: backend.pRightXLabel
                                yLabel: backend.pRightYLabel
                                label1: backend.pRightLabel1
                                label2: backend.pRightLabel2
                                showSeries1: backend.pRightYs1.length > 0
                                xs: backend.pRightXs
                                ys1: backend.pRightYs1
                                ys2: backend.pRightYs2
                            }

                            ScatterPlot {
                                title: backend.pRightTitle
                                xLabel: backend.pRightXLabel
                                yLabel: backend.pRightYLabel
                                xs: backend.pRightXs
                                ys: backend.pRightYs1
                                labels: backend.pRightScatLabels
                            }
                        }
                    }
                }
            }

            // Bottom Status Bar
            Rectangle {
                Layout.fillWidth: true
                height: 26
                color: "#e2e8f0"
                Rectangle { anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right; height: 1; color: "#cbd5e1" }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 12
                    text: backend.status
                    font.pixelSize: 11
                    color: "#334155"
                    elide: Text.ElideRight
                }
            }
        }
    }
}
