# E-Nose Signal Lab — Pengolahan Sinyal Electronic Nose (SPS Lanjut)

Aplikasi desktop dan pustaka Python + Rust + QML untuk pengolahan sinyal sensor gas (*Electronic Nose*) serta evaluasi pola pada 8 dataset sensor gas publik (Bab 1–7).

## Fitur Utama Aplikasi (GUI PySide6 / QML)

Antarmuka **E-Nose Signal Lab** terdiri dari 6 modul berurutan:

1. **Data & Pembersihan**: Inspeksi metadata rekaman, statistik kanal, deteksi *saturation dropout* & *sample-hold*, *despike* (Hampel / Median), koreksi *baseline*, pemulusan (*smoothing*), resampling seragam, dan ekspor CSV.
2. **Konvolusi**: Pemulusan *Moving Average*, *Gaussian*, *Savitzky–Golay*, turunan orde-1 (*Central Difference* / SG), *Cross-Correlation*, dan kompensasi dinamika sensor orde-1.
3. **DFT / Spektral**: Analisis spektrum FFT (dengan pilihan *window* Hann/Hamming/Blackman/Rect), PSD Welch, spektrogram STFT, dan pemantauan frekuensi Goertzel.
4. **Filter Digital**: Perancangan & perbandingan filter IIR Butterworth, FIR *windowed* (*lowpass/highpass/bandpass/bandstop*), Median, Hampel, serta perbandingan pergeseran fase (*causal* vs *zero-phase `filtfilt`*) dan *group delay*.
5. **Keputusan & ML**:
   - Pilihan pra-pemrosesan (`Savitzky–Golay`, `Hampel + Savitzky–Golay`, `Butterworth Low-pass`, `Mentah`) & ekstraksi fitur (**5 Fitur Domain Waktu** atau **16 Bin Deskriptor DFT**).
   - Proyeksi **PCA 2D** interaktif, grafik perbandingan akurasi **k-NN / LDA / R² Regresi / Silhouette Drift Antar-Batch**.
   - Tampilan **Matriks klasifikasi** (*confusion matrix* seluruh fold validasi silang untuk model **LDA** & **k-NN**) serta tombol **`Perbesar grafik`** dan fitur **Zoom/Pan/Box-Zoom** di grafik.
6. **Proyek P1–P8**: Validasi studi kasus lengkap P1–P8 lintas 8 dataset (*Potongan daging sapi*, *Campuran daging*, *NH₃/H₂*, *Mixed Explosives*, *Larik polimer*, *Staircase OB*, *Kalibrasi bahan kimia*, dan *Buah & sayuran*).

---

## Struktur Direktori

```
.
├── python/
│   ├── enose_sps/          # Modul DSP, loader 8 dataset, workbench, & proyek P1–P8
│   ├── gui/                # Backend PySide6 (app.py) & ikon aplikasi
│   └── tests/              # Suite uji kesetaraan NumPy/SciPy & Rust/Python (pytest)
├── qml/                    # Komponen UI QML (Main.qml, Plot.qml, ConfusionMatrixPlot.qml, dll.)
├── rust/
│   ├── Cargo.toml
│   ├── enose-dsp/          # Crate DSP + ML murni Rust, CLI enose-cli, & binding PyO3
│   └── enose-gui/          # Referensi backend native cxx-qt (membutuhkan Qt 6 C++ SDK)
├── sample_data/            # 110 rekaman CSV terpadu lintas 8 dataset (~12,7 MB, siap pakai)
├── outputs/                # Grafik modul (PNG) & cache pratinjau Bab 5 / P1–P8 (JSON)
├── scripts/                # Skrip ekspor CSV, reproduksi figur, & build .exe PyInstaller
├── Jalankan_GUI.bat        # Peluncur cepat GUI di Windows
├── pyproject.toml
├── requirements.txt
└── README.md
```

---

## Cara Menjalankan Aplikasi (Untuk Dosen / Penilai)

### 1. Kloning Repositori & Pasang Dependensi Python
Prasyarat: **Python 3.10+**

```powershell
git clone <URL-REPOSITORI-ANDA>
cd <nama-folder-repo>
python -m pip install -r requirements.txt
python -m pip install -e .
```

### 2. Jalankan Aplikasi GUI
```powershell
python python/gui/app.py
```
*(Di Windows, dapat juga langsung klik dua kali **`Jalankan_GUI.bat`**.)*

> **Catatan tentang Dataset Penuh (`Datasets/`):**
> - Paket bawaan **`sample_data/` (110 rekaman CSV)** sudah tersedia langsung di repositori sehingga Halaman **1–4** berjalan penuh tanpa unduhan tambahan.
> - Folder data mentah lengkap `Datasets/` (~323 MB) tidak diunggah ke Git karena ukuran `Datasets.zip` melebihi batas 100 MB GitHub. Jika `Datasets/` belum terpasang, Halaman **5 (Keputusan & ML)** dan **6 (Proyek P1–P8)** otomatis berjalan dalam **Mode Pratinjau Cache** menggunakan hasil terhitung dari `outputs/`.
> - Untuk komputasi live penuh pada seluruh rekaman mentah di Halaman 5 & 6, letakkan folder `Datasets/` tepat di samping folder repositori (atau set environment variable `ENOSE_DATASETS_DIR` menuju lokasi `Datasets/`).

### 3. Jalankan Pengujian Otomatis (`pytest`)
```powershell
python -m pytest -v python/tests
```
- Jika modul akselerator Rust (`enose_dsp`) **belum** dikompilasi, seluruh uji kesetaraan **Python/NumPy vs SciPy** tetap berjalan penuh (dan uji komparasi Rust dilewati otomatis).
- Jika modul Rust `enose_dsp` sudah dikompilasi/terpasang, **seluruh 72 test** (termasuk uji paritas Python vs Rust) dijalankan.

### 4. Kompilasi Akselerator Rust PyO3 (Opsional)
Memerlukan Rust (`cargo` / `rustc`) dan `maturin`:
```powershell
python -m pip install maturin
python -m maturin build --release -F python --manifest-path rust/enose-dsp/Cargo.toml
python -m pip install --no-index --force-reinstall rust/target/wheels/*.whl
```
Untuk uji unit internal crate Rust:
```powershell
cargo test -p enose-dsp
```

### 5. Build Executable Windows Standalone `.exe` (Opsional)
```powershell
python -m pip install pyinstaller
python scripts/build_app.py --mode onedir
```
Hasil build tersedia di `dist/E-Nose Signal Lab/E-Nose Signal Lab.exe` (untuk dibagikan terpisah lewat **GitHub Releases** dalam bentuk arsip `.zip`).
