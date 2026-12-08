"""PySide6 QML backend and launcher for the multi-page E-Nose Signal Lab dashboard."""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlparse

import numpy as np
from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Property, Signal, Slot
from PySide6.QtGui import QColor, QFont, QGuiApplication, QIcon, QPalette
from PySide6.QtQml import QQmlApplicationEngine, QmlElement
from PySide6.QtQuick import QQuickWindow  # noqa: F401
from PySide6.QtQuickControls2 import QQuickStyle

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    ROOT_DIR = Path(sys._MEIPASS).resolve()
else:
    ROOT_DIR = Path(__file__).resolve().parents[2]

PYTHON_DIR = ROOT_DIR / "python"
if PYTHON_DIR.is_dir() and str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))


def _find_resource_dir(dirname: str, extra_candidates: list[Path] | None = None) -> Path:
    """Locate bundled or sibling asset/dataset folder across dev and frozen (.exe) runs."""
    candidates: list[Path] = []
    if extra_candidates:
        candidates.extend(extra_candidates)
    candidates.append(ROOT_DIR / dirname)
    anchors = [Path.cwd().resolve(), ROOT_DIR]
    if getattr(sys, "frozen", False):
        anchors.insert(0, Path(sys.executable).resolve().parent)
    for anchor in anchors:
        for base in [anchor, *anchor.parents]:
            candidates.append(base / dirname)
            candidates.append(base / "sps-enose ini file programnya" / dirname)
            candidates.append(base / "sps-enose" / dirname)
    for cand in candidates:
        if cand.is_dir():
            return cand
    return candidates[0]

from enose_sps import loaders, pipeline, projects, workbench  # noqa: E402

QML_IMPORT_NAME = "com.its.enose"
QML_IMPORT_MAJOR_VERSION = 1

DATASET_ORDER = [
    "beef",
    "pork",
    "nh3_h2",
    "explosives",
    "polymer",
    "ob",
    "calibration",
    "fruit",
]

DATASET_LABELS = {
    "beef": "Potongan daging sapi",
    "pork": "Campuran daging",
    "nh3_h2": "Campuran NH\u2083/H\u2082",
    "explosives": "Mixed Explosives",
    "polymer": "Larik polimer",
    "ob": "Staircase OB",
    "calibration": "Kalibrasi bahan kimia",
    "fruit": "Buah dan sayuran",
}
_DATASET_LABEL_TO_KEY = {v.lower(): k for k, v in DATASET_LABELS.items()}


def _resolve_dataset_key(name: str) -> str:
    txt = str(name).strip()
    if not txt:
        return ""
    low = txt.lower()
    if low in _DATASET_LABEL_TO_KEY:
        return _DATASET_LABEL_TO_KEY[low]
    return low if low in DATASET_LABELS else txt


def _natural_sort_key(text: str) -> list[int | str]:
    parts = re.split(r"(\d+)", str(text))
    return [int(p) if p.isdigit() else p.lower() for p in parts]


def _pretty_recording_label(raw_name: str, ds_key: str) -> str:
    stem = raw_name[:-4] if raw_name.lower().endswith(".csv") else raw_name
    if ds_key == "beef":
        # Sample CSVs use "1.Inside-Outside_1.Inside-Outside.csv"; full dataset uses "1.Inside-Outside"
        parts = stem.split("_")
        mid = len(parts) // 2
        if len(parts) >= 2 and len(parts) % 2 == 0 and parts[:mid] == parts[mid:]:
            return "_".join(parts[:mid])
        m = re.match(r"^(\d+\.[^_]+)_\1$", stem)
        if m:
            return m.group(1)
        # Fallback if cut name contains underscore (e.g. 3.Top_Sirloin_3.Top_Sirloin)
        half_len = (len(stem) - 1) // 2
        if len(stem) % 2 == 1 and stem[half_len] == "_" and stem[:half_len] == stem[half_len + 1 :]:
            return stem[:half_len]
        return stem
    if ds_key == "pork":
        # e.g. S000_10_S000 -> S000 · #10
        m = re.match(r"^(S\d+)_(\d+)_\1$", stem)
        if m:
            return f"{m.group(1)} · #{m.group(2)}"
    if ds_key == "explosives":
        m = re.match(r"^(expl_\d+)_(.+)$", stem)
        if m:
            return f"{m.group(1)} · {m.group(2).replace('_', ' ')}"
    if ds_key == "polymer":
        if "47_cycles" in stem:
            return "Larik polimer (47 siklus, 4 uap)"
    if ds_key == "nh3_h2":
        m = re.match(r"^(mix_\d+)_NH3_([^_]+)_H2_([^_]+)(?:_\d+)?$", stem)
        if m:
            return f"{m.group(1)} · NH\u2083 {m.group(2)} / H\u2082 {m.group(3)} ppm"
    if ds_key == "ob":
        m = re.match(r"^(ob_\d+)_class_(\d+)_(\d+)$", stem)
        if m:
            return f"{m.group(1)} · Kelas {m.group(2)} (#{m.group(3)})"
    if ds_key == "calibration":
        m = re.match(r"^(\d{8}-[^_]+)_(.+)$", stem)
        if m:
            return f"{m.group(2)} · {m.group(1)}"
    if ds_key == "fruit":
        m = re.match(r"^([^_]+)_([^_]+)_([^_]+)_(.+)$", stem)
        if m:
            return f"{m.group(3)} · {m.group(4)} ({m.group(2)})"
    return stem


def _has_rust_extension() -> bool:
    try:
        import enose_dsp  # noqa: F401
        return True
    except ImportError:
        return False


def _to_local_path(url_or_path: str) -> str:
    text = str(url_or_path).strip()
    if text.startswith("file://"):
        parsed = urlparse(text)
        p = unquote(parsed.path)
        if os.name == "nt" and p.startswith("/") and len(p) > 2 and p[2] == ":":
            p = p[1:]
        return p
    return text


@QmlElement
class Backend(QObject):
    dataChanged = Signal()
    cleaningChanged = Signal()
    bab2Changed = Signal()
    bab3Changed = Signal()
    bab4Changed = Signal()
    bab5Changed = Signal()
    bab6Changed = Signal()
    projectChanged = Signal()

    def __init__(self, initial_csv: str = "", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._initial_csv = initial_csv
        self._screenshot_path = os.environ.get("ENOSE_SCREENSHOT", "")
        self._initial_tab = int(os.environ.get("ENOSE_TAB", "0"))
        self._initial_project = os.environ.get("ENOSE_PROJECT", "P1")
        self._rust_ok = _has_rust_extension()
        self._engine = "python"
        self._backend_name = "PySide6"
        self._engines = ["Python (NumPy)"] + (["Rust (PyO3)"] if self._rust_ok else [])

        env_ds = os.environ.get("ENOSE_DATASETS_DIR", "").strip()
        ds_extra = [Path(env_ds)] if env_ds else []
        self._sample_root = _find_resource_dir("sample_data")
        self._datasets_root = _find_resource_dir("Datasets", ds_extra)
        self._outputs_root = _find_resource_dir("outputs")
        self._source_mode = "Sample (110)"
        self._raw_cache: dict[str, list[loaders.Recording]] = {}

        self._dataset_keys: list[str] = self._discover_datasets()
        self._datasets: list[str] = [DATASET_LABELS.get(k, k) for k in self._dataset_keys]
        self._current_dataset: str = "explosives" if "explosives" in self._dataset_keys else (self._dataset_keys[0] if self._dataset_keys else "")
        self._rec_display_to_raw: dict[str, str] = {}
        self._rec_raw_to_display: dict[str, str] = {}
        self._recordings_raw: list[str] = self._discover_recordings(self._current_dataset)
        self._recordings: list[str] = self._build_recording_labels(self._recordings_raw, self._current_dataset)
        self._current_recording: str = os.path.basename(initial_csv) if initial_csv else (self._recordings_raw[0] if self._recordings_raw else "")
        self._channels: list[str] = []
        self._fs: float = 1.0
        self._file_name: str = ""
        self._status: str = "Siap"

        # Current active recording (raw and optionally cleaned)
        self._raw_rec: loaders.Recording | None = None
        self._clean_rec: loaders.Recording | None = None
        self._use_cleaned_for_fft: bool = False
        self._last_ch: int = 0

        # Bab 1 Cleaning states
        self._clean_time: list[float] = []
        self._clean_raw_ch: list[float] = []
        self._clean_new_ch: list[float] = []
        self._clean_summary: str = ""
        self._clean_table: str = ""
        self._multi_x: list[float] = []
        self._multi_y1: list[float] = []
        self._multi_y2: list[float] = []
        self._multi_y3: list[float] = []

        # Bab 2 Convolution states
        self._b2_time: list[float] = []
        self._b2_raw: list[float] = []
        self._b2_ma: list[float] = []
        self._b2_gauss: list[float] = []
        self._b2_sg: list[float] = []
        self._b2_onset_x: list[float] = []
        self._b2_onset_y: list[float] = []
        self._b2_fk: list[float] = []
        self._b2_hma: list[float] = []
        self._b2_hg: list[float] = []
        self._b2_hsg: list[float] = []
        self._b2_dcd: list[float] = []
        self._b2_dsg: list[float] = []
        self._b2_mad_thresh: float = 0.0
        self._b2_xcorr_t: list[float] = []
        self._b2_xcorr_r: list[float] = []
        self._b2_chat: list[float] = []
        self._b2_summary: str = ""

        # Bab 3 Spectral / FFT states
        self._b3_fft_f: list[float] = []
        self._b3_fft_db1: list[float] = []
        self._b3_fft_db2: list[float] = []
        self._b3_fft_db3: list[float] = []
        self._b3_fft_label1: str = "ch0"
        self._b3_fft_label2: str = "ch1"
        self._b3_fft_label3: str = "ch2"
        self._b3_psd_f_per: list[float] = []
        self._b3_psd_per: list[float] = []
        self._b3_psd_f_wel: list[float] = []
        self._b3_psd_wel: list[float] = []
        self._b3_stft_flat: list[float] = []
        self._b3_stft_rows: int = 0
        self._b3_stft_cols: int = 0
        self._b3_stft_tmin: float = 0.0
        self._b3_stft_tmax: float = 1.0
        self._b3_stft_fmax: float = 0.5
        self._b3_desc_bins: list[float] = []
        self._b3_desc_mags: list[float] = []
        self._b3_summary: str = ""
        self._last_fft_freqs: list[float] = []
        self._last_fft_mags: list[float] = []
        self._last_fft_db: list[float] = []

        # Bab 4 Filter states (and backward-compatible Table 6.2 fields)
        self._feature_text: str = ""
        self._arr: dict[str, list[float]] = {
            "time": [],
            "raw": [],
            "causal": [],
            "filt": [],
            "spec_f": [],
            "spec_x": [],
            "spec_y": [],
            "resp_f": [],
            "resp_db": [],
            "resp_db_causal": [],
            "gd": [],
        }

        # Bab 5 PCA / ML states
        self._b5_pca_x: list[float] = []
        self._b5_pca_y: list[float] = []
        self._b5_pca_labels: list[str] = []
        self._b5_bar_labels: list[str] = []
        self._b5_bar_values: list[float] = []
        self._b5_summary: str = ""
        self._b5_cm_labels: list[str] = []
        self._b5_cm_lda: list[float] = []
        self._b5_cm_knn: list[float] = []
        self._b5_cm_subtitle: str = ""
        self._b5_last_feats: np.ndarray | None = None
        self._b5_last_targets: list[str] = []

        # Bab 6 Benchmark states
        self._b6_labels: list[str] = []
        self._b6_speedups: list[float] = []
        self._b6_summary: str = ""

        # Proyek P1-P8 states
        self._p_summary: str = "Pilih salah satu tombol P1 sampai P8 untuk menjalankan proyek lengkap."
        self._p_active_id: str = "P1"
        self._p_last_res: dict | None = None
        self._p_left_is_bar: bool = False
        self._p_left_title: str = "Plot 1"
        self._p_left_xlabel: str = ""
        self._p_left_ylabel: str = ""
        self._p_left_label1: str = ""
        self._p_left_label2: str = ""
        self._p_left_label3: str = ""
        self._p_left_xs: list[float] = []
        self._p_left_ys1: list[float] = []
        self._p_left_ys2: list[float] = []
        self._p_left_ys3: list[float] = []
        self._p_left_mx: list[float] = []
        self._p_left_my: list[float] = []
        self._p_left_bar_labels: list[str] = []
        self._p_left_bar_values: list[float] = []
        self._p_right_mode: str = "bar"  # "bar" | "line" | "scatter"
        self._p_right_title: str = "Plot 2"
        self._p_right_xlabel: str = ""
        self._p_right_ylabel: str = ""
        self._p_right_label1: str = ""
        self._p_right_label2: str = ""
        self._p_right_xs: list[float] = []
        self._p_right_ys1: list[float] = []
        self._p_right_ys2: list[float] = []
        self._p_right_bar_labels: list[str] = []
        self._p_right_bar_values: list[float] = []
        self._p_right_scat_labels: list[str] = []

    def _discover_datasets(self) -> list[str]:
        if not self._sample_root.is_dir():
            return list(DATASET_ORDER)
        found = {p.name for p in self._sample_root.iterdir() if p.is_dir()}
        ordered = [d for d in DATASET_ORDER if d in found]
        ordered.extend(sorted(found - set(ordered)))
        return ordered

    def _get_dataset_recs(self, ds_name: str, use_full: bool) -> list[loaders.Recording]:
        if use_full and self._datasets_root.is_dir():
            if ds_name not in self._raw_cache:
                loader_map = {
                    "beef": loaders.load_beef,
                    "pork": loaders.load_pork,
                    "nh3_h2": loaders.load_nh3_h2,
                    "explosives": loaders.load_explosives,
                    "polymer": loaders.load_polymer,
                    "ob": loaders.load_ob,
                    "calibration": loaders.load_calibration,
                    "fruit": loaders.load_fruit,
                }
                self._raw_cache[ds_name] = loader_map[ds_name](self._datasets_root)
            return self._raw_cache[ds_name]
        ds_dir = self._sample_root / ds_name
        if not ds_dir.is_dir():
            return []
        return [
            loaders.load_unified_csv(p)
            for p in sorted(ds_dir.iterdir())
            if p.is_file() and p.suffix.lower() == ".csv"
        ]

    def _discover_recordings(self, dataset: str) -> list[str]:
        if not dataset:
            return []
        if self._source_mode.startswith("Full") and dataset in self._raw_cache:
            return sorted((r.name for r in self._raw_cache[dataset]), key=_natural_sort_key)
        ds_dir = self._sample_root / dataset
        if not ds_dir.is_dir():
            return []
        return sorted(
            (p.name for p in ds_dir.iterdir() if p.is_file() and p.suffix.lower() == ".csv"),
            key=_natural_sort_key,
        )

    def _build_recording_labels(self, raw_names: list[str], ds_key: str) -> list[str]:
        self._rec_display_to_raw = {}
        self._rec_raw_to_display = {}
        labels: list[str] = []
        for raw in raw_names:
            pretty = _pretty_recording_label(raw, ds_key)
            if pretty in self._rec_display_to_raw and self._rec_display_to_raw[pretty] != raw:
                stem = raw[:-4] if raw.lower().endswith(".csv") else raw
                pretty = f"{pretty} [{stem}]"
            self._rec_display_to_raw[pretty] = raw
            self._rec_raw_to_display[raw] = pretty
            labels.append(pretty)
        return labels

    # --- Global Properties ---
    @Property(str, notify=dataChanged)
    def status(self) -> str:
        return self._status

    @Property(str, notify=dataChanged)
    def fileName(self) -> str:
        return self._file_name

    @Property(str, notify=dataChanged)
    def backendName(self) -> str:
        return self._backend_name

    @Property("QVariantList", notify=dataChanged)
    def engines(self) -> list[str]:
        return self._engines

    @Property("QVariantList", notify=dataChanged)
    def datasets(self) -> list[str]:
        return self._datasets

    @Property("QVariantList", notify=dataChanged)
    def recordings(self) -> list[str]:
        return self._recordings

    @Property(str, notify=dataChanged)
    def currentDataset(self) -> str:
        return self._current_dataset

    @Property(str, notify=dataChanged)
    def currentDatasetLabel(self) -> str:
        return DATASET_LABELS.get(self._current_dataset, self._current_dataset)

    @Property(str, notify=dataChanged)
    def currentRecording(self) -> str:
        return self._current_recording

    @Property(str, notify=dataChanged)
    def currentRecordingLabel(self) -> str:
        return self._rec_raw_to_display.get(
            self._current_recording,
            _pretty_recording_label(self._current_recording, self._current_dataset),
        )

    @Property("QVariantList", notify=dataChanged)
    def channels(self) -> list[str]:
        return self._channels

    @Property(float, notify=dataChanged)
    def fs(self) -> float:
        return self._fs

    @Property(bool, notify=dataChanged)
    def hasCleaned(self) -> bool:
        return self._clean_rec is not None

    # --- Bab 1 Properties ---
    @Property("QVariantList", notify=cleaningChanged)
    def cleanTime(self) -> list[float]:
        return self._clean_time

    @Property("QVariantList", notify=cleaningChanged)
    def cleanRawCh(self) -> list[float]:
        return self._clean_raw_ch

    @Property("QVariantList", notify=cleaningChanged)
    def cleanNewCh(self) -> list[float]:
        return self._clean_new_ch

    @Property(str, notify=cleaningChanged)
    def cleanSummary(self) -> str:
        return self._clean_summary

    @Property(str, notify=cleaningChanged)
    def cleanTable(self) -> str:
        return self._clean_table

    @Property("QVariantList", notify=cleaningChanged)
    def multiX(self) -> list[float]:
        return self._multi_x

    @Property("QVariantList", notify=cleaningChanged)
    def multiY1(self) -> list[float]:
        return self._multi_y1

    @Property("QVariantList", notify=cleaningChanged)
    def multiY2(self) -> list[float]:
        return self._multi_y2

    @Property("QVariantList", notify=cleaningChanged)
    def multiY3(self) -> list[float]:
        return self._multi_y3

    # --- Bab 2 Properties ---
    @Property("QVariantList", notify=bab2Changed)
    def b2Time(self) -> list[float]:
        return self._b2_time

    @Property("QVariantList", notify=bab2Changed)
    def b2Raw(self) -> list[float]:
        return self._b2_raw

    @Property("QVariantList", notify=bab2Changed)
    def b2Ma(self) -> list[float]:
        return self._b2_ma

    @Property("QVariantList", notify=bab2Changed)
    def b2Gauss(self) -> list[float]:
        return self._b2_gauss

    @Property("QVariantList", notify=bab2Changed)
    def b2Sg(self) -> list[float]:
        return self._b2_sg

    @Property("QVariantList", notify=bab2Changed)
    def b2OnsetX(self) -> list[float]:
        return self._b2_onset_x

    @Property("QVariantList", notify=bab2Changed)
    def b2OnsetY(self) -> list[float]:
        return self._b2_onset_y

    @Property("QVariantList", notify=bab2Changed)
    def b2Fk(self) -> list[float]:
        return self._b2_fk

    @Property("QVariantList", notify=bab2Changed)
    def b2Hma(self) -> list[float]:
        return self._b2_hma

    @Property("QVariantList", notify=bab2Changed)
    def b2Hg(self) -> list[float]:
        return self._b2_hg

    @Property("QVariantList", notify=bab2Changed)
    def b2Hsg(self) -> list[float]:
        return self._b2_hsg

    @Property("QVariantList", notify=bab2Changed)
    def b2Dcd(self) -> list[float]:
        return self._b2_dcd

    @Property("QVariantList", notify=bab2Changed)
    def b2Dsg(self) -> list[float]:
        return self._b2_dsg

    @Property(float, notify=bab2Changed)
    def b2MadThresh(self) -> float:
        return self._b2_mad_thresh

    @Property("QVariantList", notify=bab2Changed)
    def b2XcorrT(self) -> list[float]:
        return self._b2_xcorr_t

    @Property("QVariantList", notify=bab2Changed)
    def b2XcorrR(self) -> list[float]:
        return self._b2_xcorr_r

    @Property("QVariantList", notify=bab2Changed)
    def b2Chat(self) -> list[float]:
        return self._b2_chat

    @Property(str, notify=bab2Changed)
    def b2Summary(self) -> str:
        return self._b2_summary

    # --- Bab 3 Properties ---
    @Property("QVariantList", notify=bab3Changed)
    def b3FftF(self) -> list[float]:
        return self._b3_fft_f

    @Property("QVariantList", notify=bab3Changed)
    def b3FftDb1(self) -> list[float]:
        return self._b3_fft_db1

    @Property("QVariantList", notify=bab3Changed)
    def b3FftDb2(self) -> list[float]:
        return self._b3_fft_db2

    @Property("QVariantList", notify=bab3Changed)
    def b3FftDb3(self) -> list[float]:
        return self._b3_fft_db3

    @Property(str, notify=bab3Changed)
    def b3FftLabel1(self) -> str:
        return self._b3_fft_label1

    @Property(str, notify=bab3Changed)
    def b3FftLabel2(self) -> str:
        return self._b3_fft_label2

    @Property(str, notify=bab3Changed)
    def b3FftLabel3(self) -> str:
        return self._b3_fft_label3

    @Property("QVariantList", notify=bab3Changed)
    def b3PsdFPer(self) -> list[float]:
        return self._b3_psd_f_per

    @Property("QVariantList", notify=bab3Changed)
    def b3PsdPer(self) -> list[float]:
        return self._b3_psd_per

    @Property("QVariantList", notify=bab3Changed)
    def b3PsdFWel(self) -> list[float]:
        return self._b3_psd_f_wel

    @Property("QVariantList", notify=bab3Changed)
    def b3PsdWel(self) -> list[float]:
        return self._b3_psd_wel

    @Property("QVariantList", notify=bab3Changed)
    def b3StftFlat(self) -> list[float]:
        return self._b3_stft_flat

    @Property(int, notify=bab3Changed)
    def b3StftRows(self) -> int:
        return self._b3_stft_rows

    @Property(int, notify=bab3Changed)
    def b3StftCols(self) -> int:
        return self._b3_stft_cols

    @Property(float, notify=bab3Changed)
    def b3StftTmin(self) -> float:
        return self._b3_stft_tmin

    @Property(float, notify=bab3Changed)
    def b3StftTmax(self) -> float:
        return self._b3_stft_tmax

    @Property(float, notify=bab3Changed)
    def b3StftFmax(self) -> float:
        return self._b3_stft_fmax

    @Property("QVariantList", notify=bab3Changed)
    def b3DescBins(self) -> list[float]:
        return self._b3_desc_bins

    @Property("QVariantList", notify=bab3Changed)
    def b3DescMags(self) -> list[float]:
        return self._b3_desc_mags

    @Property(str, notify=bab3Changed)
    def b3Summary(self) -> str:
        return self._b3_summary

    # --- Bab 4 Properties (including Table 6.2 contract) ---
    @Property(str, notify=bab4Changed)
    def featureText(self) -> str:
        return self._feature_text

    @Property("QVariantList", notify=bab4Changed)
    def timeAxis(self) -> list[float]:
        return self._arr["time"]

    @Property("QVariantList", notify=bab4Changed)
    def rawData(self) -> list[float]:
        return self._arr["raw"]

    @Property("QVariantList", notify=bab4Changed)
    def causalData(self) -> list[float]:
        return self._arr["causal"]

    @Property("QVariantList", notify=bab4Changed)
    def filtData(self) -> list[float]:
        return self._arr["filt"]

    @Property("QVariantList", notify=bab4Changed)
    def specF(self) -> list[float]:
        return self._arr["spec_f"]

    @Property("QVariantList", notify=bab4Changed)
    def specX(self) -> list[float]:
        return self._arr["spec_x"]

    @Property("QVariantList", notify=bab4Changed)
    def specY(self) -> list[float]:
        return self._arr["spec_y"]

    @Property("QVariantList", notify=bab4Changed)
    def respF(self) -> list[float]:
        return self._arr["resp_f"]

    @Property("QVariantList", notify=bab4Changed)
    def respDb(self) -> list[float]:
        return self._arr["resp_db"]

    @Property("QVariantList", notify=bab4Changed)
    def respDbCausal(self) -> list[float]:
        return self._arr["resp_db_causal"]

    @Property("QVariantList", notify=bab4Changed)
    def groupDelay(self) -> list[float]:
        return self._arr["gd"]

    # --- Bab 5 Properties ---
    @Property("QVariantList", notify=bab5Changed)
    def b5PcaX(self) -> list[float]:
        return self._b5_pca_x

    @Property("QVariantList", notify=bab5Changed)
    def b5PcaY(self) -> list[float]:
        return self._b5_pca_y

    @Property("QVariantList", notify=bab5Changed)
    def b5PcaLabels(self) -> list[str]:
        return self._b5_pca_labels

    @Property("QVariantList", notify=bab5Changed)
    def b5BarLabels(self) -> list[str]:
        return self._b5_bar_labels

    @Property("QVariantList", notify=bab5Changed)
    def b5BarValues(self) -> list[float]:
        return self._b5_bar_values

    @Property(str, notify=bab5Changed)
    def b5Summary(self) -> str:
        return self._b5_summary

    @Property("QVariantList", notify=bab5Changed)
    def b5CmLabels(self) -> list[str]:
        return self._b5_cm_labels

    @Property("QVariantList", notify=bab5Changed)
    def b5CmLda(self) -> list[int]:
        return self._b5_cm_lda

    @Property("QVariantList", notify=bab5Changed)
    def b5CmKnn(self) -> list[int]:
        return self._b5_cm_knn

    @Property(str, notify=bab5Changed)
    def b5CmSubtitle(self) -> str:
        return self._b5_cm_subtitle

    # --- Bab 6 Properties ---
    @Property("QVariantList", notify=bab6Changed)
    def b6Labels(self) -> list[str]:
        return self._b6_labels

    @Property("QVariantList", notify=bab6Changed)
    def b6Speedups(self) -> list[float]:
        return self._b6_speedups

    @Property(str, notify=bab6Changed)
    def b6Summary(self) -> str:
        return self._b6_summary

    # --- Proyek P1-P8 Properties ---
    @Property(str, notify=projectChanged)
    def pSummary(self) -> str:
        return self._p_summary

    @Property(str, notify=projectChanged)
    def pActiveId(self) -> str:
        return self._p_active_id

    @Property(bool, notify=projectChanged)
    def pLeftIsBar(self) -> bool:
        return self._p_left_is_bar

    @Property(str, notify=projectChanged)
    def pLeftTitle(self) -> str:
        return self._p_left_title

    @Property(str, notify=projectChanged)
    def pLeftXLabel(self) -> str:
        return self._p_left_xlabel

    @Property(str, notify=projectChanged)
    def pLeftYLabel(self) -> str:
        return self._p_left_ylabel

    @Property(str, notify=projectChanged)
    def pLeftLabel1(self) -> str:
        return self._p_left_label1

    @Property(str, notify=projectChanged)
    def pLeftLabel2(self) -> str:
        return self._p_left_label2

    @Property(str, notify=projectChanged)
    def pLeftLabel3(self) -> str:
        return self._p_left_label3

    @Property("QVariantList", notify=projectChanged)
    def pLeftXs(self) -> list[float]:
        return self._p_left_xs

    @Property("QVariantList", notify=projectChanged)
    def pLeftYs1(self) -> list[float]:
        return self._p_left_ys1

    @Property("QVariantList", notify=projectChanged)
    def pLeftYs2(self) -> list[float]:
        return self._p_left_ys2

    @Property("QVariantList", notify=projectChanged)
    def pLeftYs3(self) -> list[float]:
        return self._p_left_ys3

    @Property("QVariantList", notify=projectChanged)
    def pLeftMx(self) -> list[float]:
        return self._p_left_mx

    @Property("QVariantList", notify=projectChanged)
    def pLeftMy(self) -> list[float]:
        return self._p_left_my

    @Property("QVariantList", notify=projectChanged)
    def pLeftBarLabels(self) -> list[str]:
        return self._p_left_bar_labels

    @Property("QVariantList", notify=projectChanged)
    def pLeftBarValues(self) -> list[float]:
        return self._p_left_bar_values

    @Property(str, notify=projectChanged)
    def pRightMode(self) -> str:
        return self._p_right_mode

    @Property(str, notify=projectChanged)
    def pRightTitle(self) -> str:
        return self._p_right_title

    @Property(str, notify=projectChanged)
    def pRightXLabel(self) -> str:
        return self._p_right_xlabel

    @Property(str, notify=projectChanged)
    def pRightYLabel(self) -> str:
        return self._p_right_ylabel

    @Property(str, notify=projectChanged)
    def pRightLabel1(self) -> str:
        return self._p_right_label1

    @Property(str, notify=projectChanged)
    def pRightLabel2(self) -> str:
        return self._p_right_label2

    @Property("QVariantList", notify=projectChanged)
    def pRightXs(self) -> list[float]:
        return self._p_right_xs

    @Property("QVariantList", notify=projectChanged)
    def pRightYs1(self) -> list[float]:
        return self._p_right_ys1

    @Property("QVariantList", notify=projectChanged)
    def pRightYs2(self) -> list[float]:
        return self._p_right_ys2

    @Property("QVariantList", notify=projectChanged)
    def pRightBarLabels(self) -> list[str]:
        return self._p_right_bar_labels

    @Property("QVariantList", notify=projectChanged)
    def pRightBarValues(self) -> list[float]:
        return self._p_right_bar_values

    @Property("QVariantList", notify=projectChanged)
    def pRightScatLabels(self) -> list[str]:
        return self._p_right_scat_labels

    # --- Slots: Navigation & Recording Loading ---
    @Slot(result=str)
    def initialFile(self) -> str:
        return self._initial_csv

    @Slot(result=int)
    def initialTab(self) -> int:
        return self._initial_tab

    @Slot(result=str)
    def initialProject(self) -> str:
        return self._initial_project

    @Slot(result=str)
    def screenshotPath(self) -> str:
        return self._screenshot_path

    @Slot(str)
    def setEngine(self, engine_name: str) -> None:
        if "rust" in engine_name.lower() and self._rust_ok:
            self._engine = "rust"
        else:
            self._engine = "python"

    @Slot(str, result=bool)
    def setSourceMode(self, mode_str: str) -> bool:
        low = mode_str.strip().lower()
        self._source_mode = "Full Datasets" if ("full" in low or "lengkap" in low) else "Sample (110)"
        return self.selectDataset(self._current_dataset)

    @Slot(str, result=bool)
    def selectDataset(self, dataset_name: str) -> bool:
        ds = _resolve_dataset_key(dataset_name)
        if not ds:
            return False
        self._current_dataset = ds
        use_full = self._source_mode.startswith("Full")
        if use_full:
            recs = self._get_dataset_recs(ds, use_full=True)
            recs_sorted = sorted(recs, key=lambda r: _natural_sort_key(r.name))
            self._recordings_raw = [r.name for r in recs_sorted]
            self._recordings = self._build_recording_labels(self._recordings_raw, ds)
            if recs_sorted:
                self._current_recording = recs_sorted[0].name
                self._set_active_recording(recs_sorted[0], self._rec_raw_to_display.get(recs_sorted[0].name, recs_sorted[0].name))
                return True
        else:
            self._recordings_raw = self._discover_recordings(ds)
            self._recordings = self._build_recording_labels(self._recordings_raw, ds)
            if self._recordings_raw:
                self._current_recording = self._recordings_raw[0]
                return self.openFile(str(self._sample_root / ds / self._recordings_raw[0]))
        self.dataChanged.emit()
        return False

    @Slot(str, result=bool)
    def selectRecording(self, recording_name: str) -> bool:
        inp = recording_name.strip()
        if not inp or not self._current_dataset:
            return False
        rec_name = self._rec_display_to_raw.get(inp, inp)
        self._current_recording = rec_name
        disp = self._rec_raw_to_display.get(rec_name, inp)
        if self._source_mode.startswith("Full") and self._current_dataset in self._raw_cache:
            for r in self._raw_cache[self._current_dataset]:
                if r.name == rec_name:
                    self._set_active_recording(r, disp)
                    return True
        return self.openFile(str(self._sample_root / self._current_dataset / rec_name))

    @Slot(str, result=bool)
    def openFile(self, url: str) -> bool:
        path = _to_local_path(url)
        if not path or not os.path.isfile(path):
            self._status = f"File tidak ditemukan: {path}"
            self.dataChanged.emit()
            return False
        rec = loaders.load_unified_csv(path)
        fname = os.path.basename(path)
        disp = fname
        if rec.dataset in self._dataset_keys:
            self._current_dataset = rec.dataset
            if not self._source_mode.startswith("Full"):
                self._recordings_raw = self._discover_recordings(rec.dataset)
                self._recordings = self._build_recording_labels(self._recordings_raw, rec.dataset)
                if fname in self._recordings_raw:
                    self._current_recording = fname
                    disp = self._rec_raw_to_display.get(fname, fname)
        self._set_active_recording(rec, disp)
        return True

    def _set_active_recording(self, rec: loaders.Recording, display_name: str) -> None:
        self._raw_rec = rec
        self._clean_rec = None
        self._channels = list(rec.channels)
        self._fs = float(rec.fs) if rec.fs > 0 else 1.0
        self._file_name = display_name
        self._last_ch = 0
        ds_lbl = DATASET_LABELS.get(rec.dataset, rec.dataset)
        self._status = f"Memuat {display_name} ({ds_lbl}, N={len(rec.time)}, C={rec.X.shape[1]}, fs={self._fs:.4g} Hz)"
        self.inspectActive(0)
        self.dataChanged.emit()

    def _active_signal(self, ch: int, prefer_cleaned: bool = False) -> np.ndarray:
        rec = self._clean_rec if (prefer_cleaned and self._clean_rec is not None) else self._raw_rec
        if rec is None or rec.X.size == 0:
            return np.array([], dtype=float)
        c = max(0, min(int(ch), rec.X.shape[1] - 1))
        return rec.X[:, c]

    def _active_rec(self, prefer_cleaned: bool = False) -> loaders.Recording | None:
        return self._clean_rec if (prefer_cleaned and self._clean_rec is not None) else self._raw_rec

    # --- Bab 1 Slots: Inspect, Clean, Export ---
    @Slot(int)
    def inspectActive(self, ch: int) -> None:
        if self._raw_rec is None:
            return
        rec = self._raw_rec
        c = max(0, min(int(ch), rec.X.shape[1] - 1))
        self._last_ch = c
        info = workbench.inspect_recording(rec, engine=self._engine)

        self._clean_time = rec.time.tolist()
        self._clean_raw_ch = rec.X[:, c].tolist()
        self._clean_new_ch = (
            self._clean_rec.X[:, c].tolist() if self._clean_rec is not None else rec.X[:, c].tolist()
        )

        # Multi-channel normalized preview (first 3 channels for clean dual-axis overview)
        self._multi_x = rec.time.tolist()
        def _scale01(col: np.ndarray) -> list[float]:
            mn, mx = float(np.min(col)), float(np.max(col))
            return ((col - mn) / (mx - mn)).tolist() if mx > mn else np.zeros_like(col).tolist()
        self._multi_y1 = _scale01(rec.X[:, 0])
        self._multi_y2 = _scale01(rec.X[:, 1]) if rec.X.shape[1] > 1 else []
        self._multi_y3 = _scale01(rec.X[:, 2]) if rec.X.shape[1] > 2 else []

        status_flag = "INVALID (>1% saturation)" if info["is_invalid_saturation"] else "VALID"
        self._clean_summary = "\n".join([
            f"Dataset : {info['dataset']} | Rec: {info['name']} | Label: {info['label']}",
            f"Shape   : N={info['n_samples']} samples x C={info['n_channels']} channels | fs={info['fs']:.5g} Hz",
            f"Status  : {status_flag}",
            f"Sat(< -1000) : {info['sat_count']} points ({info['sat_frac']*100:.2f}%)",
            f"Spikes (MAD) : {info['spike_count']} impulsive points",
            f"Sample-Hold  : {info['repeat_frac']*100:.1f}% consecutive equal pairs",
            f"dt (s)       : min={info['dt_min']:.3g}, med={info['dt_median']:.3g}, max={info['dt_max']:.3g} (irregular={info['irregular']})",
        ])

        rows = [f"{'Ch':8s} {'Min':>9s} {'Max':>9s} {'Mean':>9s} {'Sat':>5s} {'Spike':>6s}"]
        rows.append("-" * 52)
        for r in info["channel_rows"][:20]:
            rows.append(
                f"{r['channel'][:8]:8s} {r['min']:9.2f} {r['max']:9.2f} {r['mean']:9.2f} {r['sat_count']:5d} {r['spike_count']:6d}"
            )
        if len(info["channel_rows"]) > 20:
            rows.append(f"... ({len(info['channel_rows']) - 20} more channels)")
        self._clean_table = "\n".join(rows)
        self.cleaningChanged.emit()

    @Slot(int, bool, str, int, float, str, int, str, int, bool)
    def cleanCurrentRecording(
        self,
        ch: int,
        remove_sat: bool,
        despike: str,
        despike_k: int,
        despike_nsigma: float,
        baseline_mode: str,
        n_base: int,
        smooth_mode: str,
        smooth_param: int,
        resample_uniform: bool,
    ) -> None:
        if self._raw_rec is None:
            return
        cleaned, rep = workbench.clean_recording(
            self._raw_rec,
            remove_sat=remove_sat,
            despike=despike,
            despike_k=despike_k,
            despike_nsigma=despike_nsigma,
            baseline_mode=baseline_mode,
            n_base=n_base,
            smooth_mode=smooth_mode,
            smooth_param=smooth_param,
            resample_uniform=resample_uniform,
            engine=self._engine,
        )
        self._clean_rec = cleaned
        c = max(0, min(int(ch), cleaned.X.shape[1] - 1))
        self._clean_time = cleaned.time.tolist()
        if not resample_uniform:
            self._clean_raw_ch = self._raw_rec.X[:, c].tolist()
        else:
            self._clean_raw_ch = np.interp(cleaned.time, self._raw_rec.time, self._raw_rec.X[:, c]).tolist()
        self._clean_new_ch = cleaned.X[:, c].tolist()
        self._fs = cleaned.fs
        self._clean_summary = "\n".join([
            f"CLEANED: {rep['name']} ({rep['dataset']})",
            f"Shape  : N={rep['n_samples']} x C={rep['n_channels']} | fs={cleaned.fs:.5g} Hz",
            f"Saturation fixed : {rep['sat_points_fixed']} points (frac={rep['sat_frac']*100:.2f}%)",
            f"Spikes fixed     : {rep['spikes_fixed']} impulsive outliers",
            f"Resampled uniform: {rep['resampled_uniform']}",
            f"SNR improvement  : {rep['snr_db']:.2f} dB",
        ])
        self._status = f"Cleaned {self._file_name} (fixed {rep['sat_points_fixed']} sat, {rep['spikes_fixed']} spikes)"
        self.cleaningChanged.emit()
        self.dataChanged.emit()

    @Slot(str, result=bool)
    def exportCleanCurrentCsv(self, path: str) -> bool:
        target = _to_local_path(path)
        rec = self._clean_rec if self._clean_rec is not None else self._raw_rec
        if not target or rec is None:
            return False
        loaders.save_unified_csv(rec, target)
        self._status = f"Exported clean recording CSV -> {target}"
        self.dataChanged.emit()
        return True

    @Slot(str, bool, bool, str, int, float, str, int, str, int, bool, result=bool)
    def exportCleanDatasetBatch(
        self,
        folder_url: str,
        exclude_invalid: bool,
        remove_sat: bool,
        despike: str,
        despike_k: int,
        despike_nsigma: float,
        baseline_mode: str,
        n_base: int,
        smooth_mode: str,
        smooth_param: int,
        resample_uniform: bool,
    ) -> bool:
        out_dir = _to_local_path(folder_url)
        if not out_dir or not self._current_dataset:
            return False
        recs = self._get_dataset_recs(self._current_dataset, use_full=self._source_mode.startswith("Full"))
        if not recs:
            return False
        summary = workbench.export_clean_dataset(
            recs,
            out_dir=os.path.join(out_dir, f"clean_{self._current_dataset}"),
            exclude_invalid=exclude_invalid,
            remove_sat=remove_sat,
            despike=despike,
            despike_k=despike_k,
            despike_nsigma=despike_nsigma,
            baseline_mode=baseline_mode,
            n_base=n_base,
            smooth_mode=smooth_mode,
            smooth_param=smooth_param,
            resample_uniform=resample_uniform,
            engine=self._engine,
        )
        self._clean_summary = "\n".join([
            f"BATCH EXPORT COMPLETE: {self._current_dataset}",
            f"Total recordings : {summary['total']}",
            f"Exported clean   : {summary['exported']}",
            f"Skipped invalid  : {summary['skipped_invalid']}",
            f"Total sat fixed  : {summary['total_sat_points_fixed']}",
            f"Total spikes fix : {summary['total_spikes_fixed']}",
            f"Output folder    : {summary['out_dir']}",
            f"Report CSV       : {summary['report_csv']}",
        ])
        self._status = f"Exported {summary['exported']} clean CSVs -> {summary['out_dir']}"
        self.cleaningChanged.emit()
        self.dataChanged.emit()
        return True

    # --- Bab 2 Slot: Convolution, Derivatives, Onset, Matched Filter, Inverse ---
    @Slot(int, int, float, int, int, float, int, int, float, bool)
    def runBab2(
        self,
        ch: int,
        ma_m: int,
        gauss_sigma: float,
        sg_win: int,
        sg_poly: int,
        mad_mult: float,
        tpl_start: int,
        tpl_len: int,
        tau_sec: float,
        use_cleaned: bool,
    ) -> None:
        x = self._active_signal(ch, prefer_cleaned=use_cleaned)
        if len(x) == 0:
            return
        res = workbench.run_bab2_convolution(
            x,
            self._fs,
            ma_m=ma_m,
            gauss_sigma=gauss_sigma,
            sg_win=sg_win,
            sg_poly=sg_poly,
            mad_mult=mad_mult,
            tpl_start=tpl_start,
            tpl_len=tpl_len,
            tau_sec=tau_sec,
            engine=self._engine,
        )
        self._b2_time = res["time"].tolist()
        self._b2_raw = res["raw"].tolist()
        self._b2_ma = res["y_ma"].tolist()
        self._b2_gauss = res["y_gauss"].tolist()
        self._b2_sg = res["y_sg"].tolist()
        onsets = res["onset_indices"]
        self._b2_onset_x = [self._b2_time[i] for i in onsets]
        self._b2_onset_y = [self._b2_raw[i] for i in onsets]
        self._b2_fk = res["freq_k"].tolist()
        self._b2_hma = res["h_ma_db"].tolist()
        self._b2_hg = res["h_gauss_db"].tolist()
        self._b2_hsg = res["h_sg_db"].tolist()
        self._b2_dcd = res["d_cd"].tolist()
        self._b2_dsg = res["d_sg"].tolist()
        self._b2_mad_thresh = res["mad_thresh"]
        self._b2_xcorr_t = res["xcorr_t"].tolist()
        self._b2_xcorr_r = res["xcorr_r"].tolist()
        self._b2_chat = res["c_hat"].tolist()
        peak_xc = float(np.max(res["xcorr_r"])) if len(res["xcorr_r"]) else 0.0
        self._b2_summary = "\n".join([
            f"Engine            : {'Rust (PyO3)' if self._engine == 'rust' else 'Python (NumPy)'}",
            f"SNR MA (M={ma_m})     : {res['snr_ma']:.2f} dB",
            f"SNR Gauss (s={gauss_sigma:.1f}): {res['snr_gauss']:.2f} dB",
            f"SNR SG ({sg_win},{sg_poly})   : {res['snr_sg']:.2f} dB",
            f"Onsets (> {mad_mult:.1f}*MAD) : {len(onsets)} events",
            f"Max xcorr r_xy    : {peak_xc:.3f}",
            f"1st-order tau     : {tau_sec:.1f} s (max c_hat={np.max(res['c_hat']):.2f})",
        ])
        eng_lbl = "Rust (PyO3)" if self._engine == "rust" else "Python (NumPy)"
        self._status = f"{self._file_name} | Konvolusi ({eng_lbl})"
        self.bab2Changed.emit()
        self.dataChanged.emit()

    # --- Bab 3 Slots: FFT, Goertzel, Welch PSD, STFT, Export FFT ---
    @Slot(int, int, str, bool, float, int, int, int, int, bool)
    def runBab3(
        self,
        ch: int,
        nfft_choice: int,
        win_name: str,
        detrend_mean: bool,
        goertzel_k: float,
        welch_nperseg: int,
        welch_overlap_pct: int,
        stft_nperseg: int,
        stft_overlap_pct: int,
        use_cleaned: bool,
    ) -> None:
        rec = self._active_rec(prefer_cleaned=use_cleaned)
        if rec is None or rec.X.size == 0:
            return
        res = workbench.run_bab3_spectral(
            rec.X,
            rec.channels,
            rec.fs,
            ch_idx=ch,
            nfft_choice=nfft_choice,
            win_name=win_name,
            detrend_mean=detrend_mean,
            goertzel_k=goertzel_k,
            welch_nperseg=welch_nperseg,
            welch_overlap_pct=welch_overlap_pct,
            stft_nperseg=stft_nperseg,
            stft_overlap_pct=stft_overlap_pct,
            engine=self._engine,
        )
        self._b3_fft_f = res["freqs_fft"].tolist()
        self._last_fft_freqs = self._b3_fft_f
        self._last_fft_mags = res["mag_fft"].tolist()
        self._last_fft_db = res["mag_db_fft"].tolist()

        # Put selected channel in slot 1, next channels in slot 2 and 3
        c_sel = max(0, min(int(ch), rec.X.shape[1] - 1))
        self._b3_fft_db1 = res["mag_db_fft"].tolist()
        self._b3_fft_label1 = rec.channels[c_sel]
        multi = res["multi_mag_db"]
        others = [m for m in multi if m["channel"] != self._b3_fft_label1]
        self._b3_fft_db2 = others[0]["mag_db"].tolist() if len(others) > 0 else []
        self._b3_fft_label2 = others[0]["channel"] if len(others) > 0 else ""
        self._b3_fft_db3 = others[1]["mag_db"].tolist() if len(others) > 1 else []
        self._b3_fft_label3 = others[1]["channel"] if len(others) > 1 else ""

        self._b3_psd_f_per = res["freqs_per"].tolist()
        self._b3_psd_per = res["psd_per_db"].tolist()
        self._b3_psd_f_wel = res["freqs_wel"].tolist()
        self._b3_psd_wel = res["psd_wel_db"].tolist()

        stft_db = res["stft_db"]
        self._b3_stft_rows = int(stft_db.shape[0])
        self._b3_stft_cols = int(stft_db.shape[1])
        self._b3_stft_flat = stft_db.ravel().tolist() if stft_db.size > 0 else []
        self._b3_stft_tmin = float(res["stft_t"][0]) if len(res["stft_t"]) > 0 else 0.0
        self._b3_stft_tmax = float(res["stft_t"][-1]) if len(res["stft_t"]) > 0 else 1.0
        self._b3_stft_fmax = float(res["stft_f"][-1]) if len(res["stft_f"]) > 0 else 0.5

        keep_k = min(32, len(res["mag_fft"]))
        self._b3_desc_bins = list(range(keep_k))
        self._b3_desc_mags = res["mag_fft"][:keep_k].tolist()

        gz = res["goertzel"]
        eng_lbl = "Rust (PyO3)" if self._engine == "rust" else "Python (NumPy)"
        self._b3_summary = "\n".join([
            f"Engine           : {eng_lbl}",
            f"Native df (fs/N) : {res['df_native_hz']:.5f} Hz (N={len(rec.time)})",
            f"FFT NFFT={res['nfft']} df: {res['df_fft_hz']:.5f} Hz",
            f"Dominant peak f  : {res['dom_freq_hz']:.5f} Hz",
            f"Goertzel bin k={gz['k']:.1f} ({gz['freq_hz']:.5f} Hz):",
            f"  X[k] = {gz['re']:.3f} + j({gz['im']:.3f})",
            f"  |X[k]| = {gz['mag']:.3f}, angle = {gz['phase_deg']:.1f} deg",
        ])
        self._status = f"{self._file_name} | Spektrum DFT/STFT ({eng_lbl})"
        self.bab3Changed.emit()
        self.dataChanged.emit()

    @Slot(str, result=bool)
    def exportFftCsv(self, path: str) -> bool:
        target = _to_local_path(path)
        if not target or not self._last_fft_freqs:
            return False
        ch_name = self._channels[self._last_ch] if self._last_ch < len(self._channels) else "ch0"
        with open(target, "w", encoding="utf-8", newline="") as fp:
            fp.write(f"# source={self._file_name}; channel={ch_name}; fs={self._fs}\n")
            fp.write("freq_hz,magnitude,magnitude_db\n")
            for f, m, db in zip(self._last_fft_freqs, self._last_fft_mags, self._last_fft_db):
                fp.write(f"{f:.8g},{m:.8g},{db:.6f}\n")
        self._status = f"Exported FFT spectrum CSV -> {target}"
        self.dataChanged.emit()
        return True

    # --- Bab 4 Slot: Digital Filters (Table 6.2 process + detailed causal vs zero-phase) ---
    @Slot(int, str, str, int, float, int, float, bool, str)
    def process(
        self,
        ch: int,
        baseline: str,
        filt: str,
        size: int,
        cutoff: float,
        order: int,
        sigma: float,
        zp: bool,
        win: str,
    ) -> None:
        self.runBab4(ch, baseline, filt, size, cutoff, min(0.98, cutoff + 0.25), order, sigma, zp, win, False)

    @Slot(int, str, str, int, float, float, int, float, bool, str, bool)
    def runBab4(
        self,
        ch: int,
        baseline: str,
        filt: str,
        size: int,
        cutoff1: float,
        cutoff2: float,
        order: int,
        sigma: float,
        zp: bool,
        win: str,
        use_cleaned: bool,
    ) -> None:
        x = self._active_signal(ch, prefer_cleaned=use_cleaned)
        if len(x) == 0:
            return
        res = workbench.run_bab4_filter(
            x,
            self._fs,
            baseline_mode=baseline,
            n_base=10,
            filt_kind=filt,
            size=size,
            cutoff_frac=cutoff1,
            cutoff2_frac=cutoff2,
            order=order,
            sigma=sigma,
            spec_win=win,
            engine=self._engine,
        )
        self._last_ch = max(0, min(int(ch), len(self._channels) - 1)) if self._channels else 0
        self._arr["time"] = res["time"].tolist()
        self._arr["raw"] = res["base"].tolist()
        self._arr["causal"] = res["y_causal"].tolist()
        self._arr["filt"] = res["y_zp"].tolist() if zp else res["y_causal"].tolist()
        self._arr["spec_f"] = res["spec_f"].tolist()
        self._arr["spec_x"] = res["spec_base"].tolist()
        self._arr["spec_y"] = res["spec_zp"].tolist()
        self._arr["resp_f"] = res["resp_f"].tolist()
        self._arr["resp_db"] = (res["resp_db_zp"] if zp else res["resp_db_causal"]).tolist()
        self._arr["resp_db_causal"] = res["resp_db_causal"].tolist()
        gd_safe = [float(v) if np.isfinite(v) else float("nan") for v in res["group_delay"]]
        self._arr["gd"] = gd_safe

        f = res["features_zp"] if zp else res["features_causal"]
        lines = [
            f"{'peak':22s} {f['peak']:11.4f}",
            f"{'t_peak':22s} {f['t_peak']:11.4f}",
            f"{'causal peak shift (s)':22s} {res['peak_shift_s']:11.2f}",
            f"{'steady_state':22s} {f['steady_state']:11.4f}",
            f"{'area':22s} {f['area']:11.4f}",
            f"{'max_slope':22s} {f['max_slope']:11.4f}",
            f"{'min_slope':22s} {f['min_slope']:11.4f}",
            f"{'rise_time_10_90':22s} {f['rise_time_10_90']:11.4f}",
            f"{'energy':22s} {f['energy']:11.4e}",
            f"{'spectral_centroid_bin':22s} {f['spectral_centroid_bin']:11.4f}",
            f"{'SNR (raw vs filt) dB':22s} {res['snr_db']:11.3f}",
            f"{'filter taps b / a':22s} {res['taps_b']:>4d} / {res['taps_a']:<4d}",
            f"{'compute time (ms)':22s} {res['compute_ms']:11.3f}",
        ]
        self._feature_text = "\n".join(lines)
        eng_lbl = "Rust (PyO3)" if self._engine == "rust" else "Python (NumPy)"
        ch_name = self._channels[self._last_ch] if self._last_ch < len(self._channels) else str(ch)
        self._status = f"{self._file_name} | ch {ch_name} | filter {filt} | {eng_lbl}"
        self.bab4Changed.emit()
        self.dataChanged.emit()

    @Slot(str, result=bool)
    def saveCsv(self, path: str) -> bool:
        target = _to_local_path(path)
        if not target or not self._arr["time"]:
            return False
        ch_name = self._channels[self._last_ch] if self._last_ch < len(self._channels) else "signal"
        with open(target, "w", encoding="utf-8", newline="") as fp:
            fp.write(f"# source={self._file_name}; channel={ch_name}; fs={self._fs}\n")
            fp.write("time_s,baseline,filtered\n")
            for t, r, f in zip(self._arr["time"], self._arr["raw"], self._arr["filt"]):
                fp.write(f"{t:.6g},{r:.8g},{f:.8g}\n")
        self._status = f"Exported filtered CSV -> {target}"
        self.dataChanged.emit()
        return True

    # --- Bab 5 Slots: PCA, ML Classification/Regression, Drift Silhouette ---
    @Slot(str, str, str)
    def runBab5(self, dataset_name: str, preproc: str, feature_type: str) -> None:
        ds = _resolve_dataset_key(dataset_name) or self._current_dataset
        pre_map = {
            "savitzky–golay": "savgol",
            "savitzky-golay": "savgol",
            "hampel + savitzky–golay": "hampel_sg",
            "hampel + savitzky-golay": "hampel_sg",
            "butterworth low-pass": "butter_lp",
            "tanpa filter (mentah)": "raw",
        }
        feat_map = {
            "5 fitur domain waktu": "time_5",
            "16 bin deskriptor dft": "dft_16",
        }
        pre_key = pre_map.get(preproc.strip().lower(), preproc.strip())
        feat_key = feat_map.get(feature_type.strip().lower(), feature_type.strip())
        if not self._datasets_root.is_dir():
            preview_path = self._outputs_root / "bab5_preview.json"
            if preview_path.is_file():
                try:
                    cache = json.loads(preview_path.read_text(encoding="utf-8"))
                    res = cache.get(f"{ds}:{feat_key}") or cache.get(f"{ds}:time_5")
                except Exception:
                    res = None
                if res:
                    self._b5_pca_x = [float(v) for v in res["pca_x"]]
                    self._b5_pca_y = [float(v) for v in res["pca_y"]]
                    self._b5_pca_labels = [str(v) for v in res["pca_labels"]]
                    self._b5_bar_labels = list(res["bar_labels"])
                    self._b5_bar_values = [float(v) for v in res["bar_values"]]
                    self._b5_summary = (
                        "[Mode Pratinjau Cache — Folder 'Datasets/' belum terpasang; hasil dihitung dari 8 dataset penuh]\n\n"
                        + str(res["metrics_text"])
                    )
                    self._b5_cm_labels = [str(v) for v in res.get("cm_labels", [])]
                    self._b5_cm_lda = [int(v) for v in res.get("cm_values_lda", [])]
                    self._b5_cm_knn = [int(v) for v in res.get("cm_values_knn", [])]
                    self._b5_cm_subtitle = str(res.get("cm_subtitle", ""))
                    self._b5_last_feats = None
                    self._b5_last_targets = []
                    ds_lbl = DATASET_LABELS.get(ds, ds)
                    self._status = f"Pratinjau ML (Cache) pada {ds_lbl} — tambahkan folder Datasets/ untuk evaluasi interaktif penuh"
                    self.bab5Changed.emit()
                    self.dataChanged.emit()
                    return
            self._b5_summary = (
                f"Folder Datasets tidak ditemukan ({self._datasets_root}).\n"
                "Letakkan folder Datasets/ di sebelah folder aplikasi atau atur variabel lingkungan ENOSE_DATASETS_DIR.\n"
                "Catatan: Halaman 1–4 tetap dapat dijalankan penuh memakai 110 rekaman bawaan di sample_data/."
            )
            self.bab5Changed.emit()
            return
        res = workbench.run_bab5_integration(
            self._datasets_root,
            ds,
            preproc=pre_key,
            feature_type=feat_key,
            engine=self._engine,
        )
        self._b5_pca_x = res["pca_x"].tolist()
        self._b5_pca_y = res["pca_y"].tolist()
        self._b5_pca_labels = [str(v) for v in res["pca_labels"]]
        self._b5_bar_labels = list(res["bar_labels"])
        self._b5_bar_values = [float(v) for v in res["bar_values"]]
        self._b5_summary = res["metrics_text"]
        self._b5_cm_labels = [str(v) for v in res.get("cm_labels", [])]
        self._b5_cm_lda = [int(v) for v in res.get("cm_values_lda", [])]
        self._b5_cm_knn = [int(v) for v in res.get("cm_values_knn", [])]
        self._b5_cm_subtitle = str(res.get("cm_subtitle", ""))
        self._b5_last_feats = res["feature_matrix"]
        self._b5_last_targets = [str(v) for v in res["targets"]]
        eng_lbl = "Rust (PyO3)" if self._engine == "rust" else "Python (NumPy)"
        ds_lbl = DATASET_LABELS.get(ds, ds)
        self._status = f"Evaluasi PCA & ML selesai pada {ds_lbl} ({preproc}, {feature_type}) | {eng_lbl}"
        self.bab5Changed.emit()
        self.dataChanged.emit()

    @Slot(str, result=bool)
    def exportFeaturesCsv(self, path: str) -> bool:
        target = _to_local_path(path)
        if not target or self._b5_last_feats is None:
            return False
        feats = self._b5_last_feats
        with open(target, "w", encoding="utf-8", newline="") as fp:
            writer = csv.writer(fp)
            header = [f"f_{i}" for i in range(feats.shape[1])] + ["target"]
            writer.writerow(header)
            for row, tgt in zip(feats, self._b5_last_targets):
                writer.writerow([f"{v:.8g}" for v in row] + [tgt])
        self._status = f"Exported feature matrix ({feats.shape}) -> {target}"
        self.dataChanged.emit()
        return True

    # --- Bab 6 Slot: Live Python vs Rust Benchmark & Parity ---
    @Slot(int)
    def runBab6(self, n_samples: int) -> None:
        if not self._rust_ok:
            self._b6_labels = []
            self._b6_speedups = []
            self._b6_summary = (
                "Ekstensi Rust PyO3 (enose_dsp) belum terpasang di lingkungan Python ini.\n"
                "Aplikasi tetap berjalan normal memakai mesin Python (NumPy/SciPy).\n"
                "Untuk mengaktifkan akselerasi Rust, ikuti panduan build maturin di README.md."
            )
            self.bab6Changed.emit()
            self.dataChanged.emit()
            return
        res = workbench.run_bab6_benchmark(n_samples=max(512, int(n_samples)))
        rows = res["rows"]
        self._b6_labels = [r["op"] for r in rows]
        self._b6_speedups = [float(r["speedup"]) for r in rows]
        lines = [f"{'Operation':18s} {'Py (ms)':>9s} {'Rust (ms)':>10s} {'Speedup':>8s} {'MaxDiff':>10s}"]
        lines.append("-" * 60)
        for r in rows:
            lines.append(
                f"{r['op'][:18]:18s} {r['python_ms']:9.3f} {r['rust_ms']:10.3f} {r['speedup']:7.1f}x {r['max_diff']:10.2e}"
            )
        self._b6_summary = "\n".join(lines)
        self._status = f"Bab 6 Python vs Rust parity & benchmark complete (N={n_samples})"
        self.bab6Changed.emit()
        self.dataChanged.emit()

    # --- Proyek P1-P8 Slots ---
    @Slot(str)
    def runProject(self, pid: str) -> None:
        is_preview = False
        if self._datasets_root.is_dir():
            res = projects.run_project(pid, self._datasets_root, engine=self._engine)
        else:
            cache_path = self._outputs_root / "projects_p1_p8_summary.json"
            res = None
            if cache_path.is_file():
                try:
                    cache = json.loads(cache_path.read_text(encoding="utf-8"))
                    res = cache.get(pid.strip().upper())
                except Exception:
                    res = None
            if not res:
                self._p_summary = (
                    f"Folder Datasets tidak ditemukan ({self._datasets_root}).\n"
                    "Letakkan folder Datasets/ di sebelah folder aplikasi atau unduh paket Datasets dari GitHub Releases."
                )
                self.projectChanged.emit()
                return
            is_preview = True

        self._p_active_id = res["project"]
        self._p_last_res = res
        self._p_summary = (
            "[Mode Pratinjau Cache — Folder 'Datasets/' belum terpasang; hasil dihitung dari 8 dataset penuh]\n\n" + res["summary"]
            if is_preview
            else res["summary"]
        )

        # Reset plot containers
        self._p_left_is_bar = False
        self._p_left_xs = []
        self._p_left_ys1 = []
        self._p_left_ys2 = []
        self._p_left_ys3 = []
        self._p_left_mx = []
        self._p_left_my = []
        self._p_left_bar_labels = []
        self._p_left_bar_values = []
        self._p_right_xs = []
        self._p_right_ys1 = []
        self._p_right_ys2 = []
        self._p_right_bar_labels = []
        self._p_right_bar_values = []
        self._p_right_scat_labels = []

        if "plot1_bar" in res:
            self._p_left_is_bar = True
            pb = res["plot1_bar"]
            self._p_left_title = pb["title"]
            self._p_left_bar_labels = list(pb["labels"])
            self._p_left_bar_values = [float(v) for v in pb["values"]]
        elif "plot1_scatter" in res:
            # Handled below via line/scatter; for P7 plot1 is scatter, plot2 is line!
            # Reuse right scatter for plot2 or show scatter on left when needed:
            ps = res["plot1_scatter"]
            self._p_right_mode = "scatter"
            self._p_right_title = ps["title"]
            self._p_right_xlabel = ps["xLabel"]
            self._p_right_ylabel = ps["yLabel"]
            self._p_right_xs = list(ps["xs"])
            self._p_right_ys1 = list(ps["ys"])
            self._p_right_scat_labels = list(ps["labels"])
        if "plot1" in res:
            p1 = res["plot1"]
            self._p_left_title = p1["title"]
            self._p_left_xlabel = p1["xLabel"]
            self._p_left_ylabel = p1["yLabel"]
            self._p_left_label1 = p1.get("label1", "")
            self._p_left_label2 = p1.get("label2", "")
            self._p_left_label3 = p1.get("label3", "")
            self._p_left_xs = list(p1.get("xs", []))
            self._p_left_ys1 = list(p1.get("ys1", []))
            self._p_left_ys2 = list(p1.get("ys2", []))
            self._p_left_ys3 = list(p1.get("ys3", []))
            self._p_left_mx = list(p1.get("markerXs", []))
            self._p_left_my = list(p1.get("markerYs", []))

        if "plot2_bar" in res:
            self._p_right_mode = "bar"
            p2b = res["plot2_bar"]
            self._p_right_title = p2b["title"]
            self._p_right_bar_labels = list(p2b["labels"])
            self._p_right_bar_values = [float(v) for v in p2b["values"]]
        elif "plot2_line" in res:
            self._p_right_mode = "line"
            p2l = res["plot2_line"]
            self._p_right_title = p2l["title"]
            self._p_right_xlabel = p2l["xLabel"]
            self._p_right_ylabel = p2l["yLabel"]
            self._p_right_label1 = p2l.get("label1", "")
            self._p_right_label2 = p2l.get("label2", "")
            self._p_right_xs = list(p2l["xs"])
            self._p_right_ys1 = list(p2l.get("ys1", []))
            self._p_right_ys2 = list(p2l.get("ys2", []))
        elif "plot2_scatter" in res:
            self._p_right_mode = "scatter"
            p2s = res["plot2_scatter"]
            self._p_right_title = p2s["title"]
            self._p_right_xlabel = p2s["xLabel"]
            self._p_right_ylabel = p2s["yLabel"]
            self._p_right_xs = list(p2s["xs"])
            self._p_right_ys1 = list(p2s["ys"])
            self._p_right_scat_labels = list(p2s["labels"])
        elif "plot2" in res and "plot1_scatter" in res:
            # P7: put plot2 line on left, plot1 scatter on right!
            p2 = res["plot2"]
            self._p_left_title = p2["title"]
            self._p_left_xlabel = p2["xLabel"]
            self._p_left_ylabel = p2["yLabel"]
            self._p_left_label1 = p2.get("label1", "")
            self._p_left_label2 = p2.get("label2", "")
            self._p_left_label3 = p2.get("label3", "")
            self._p_left_xs = list(p2["xs"])
            self._p_left_ys1 = list(p2.get("ys1", []))
            self._p_left_ys2 = list(p2.get("ys2", []))
            self._p_left_ys3 = list(p2.get("ys3", []))

        eng_lbl = "Mode Pratinjau Cache" if is_preview else ("Rust (PyO3)" if self._engine == "rust" else "Python (NumPy)")
        self._status = f"Proyek {res['project']} selesai dijalankan | {eng_lbl}"
        self.projectChanged.emit()
        self.dataChanged.emit()

    @Slot(str, result=bool)
    def exportProjectJson(self, path: str) -> bool:
        target = _to_local_path(path)
        if not target or self._p_last_res is None:
            return False
        with open(target, "w", encoding="utf-8") as fp:
            json.dump(self._p_last_res, fp, indent=2)
        self._status = f"Exported {self._p_active_id} report -> {target}"
        self.dataChanged.emit()
        return True


def _apply_light_palette(app: QGuiApplication) -> None:
    """Force high-contrast light Fusion palette so Windows Dark Mode never renders white-on-white text."""
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except Exception:
        pass
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor("#f8fafc"))
    pal.setColor(QPalette.ColorRole.WindowText, QColor("#0f172a"))
    pal.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#f1f5f9"))
    pal.setColor(QPalette.ColorRole.Text, QColor("#0f172a"))
    pal.setColor(QPalette.ColorRole.Button, QColor("#e2e8f0"))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor("#0f172a"))
    pal.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor("#64748b"))
    pal.setColor(QPalette.ColorRole.Highlight, QColor("#0284c7"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffff"))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#0f172a"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor("#94a3b8"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#94a3b8"))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor("#94a3b8"))
    app.setPalette(pal)


def main() -> int:
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        os.environ.setdefault("QT_QUICK_BACKEND", "software")
    QQuickStyle.setStyle("Fusion")
    app = QGuiApplication(sys.argv)
    app.setApplicationName("E-Nose Signal Lab")
    app.setFont(QFont("Segoe UI", 9))
    _apply_light_palette(app)

    for icon_cand in (
        ROOT_DIR / "python" / "gui" / "enose_icon.ico",
        ROOT_DIR / "enose_icon.ico",
    ):
        if icon_cand.is_file():
            app.setWindowIcon(QIcon(str(icon_cand)))
            break

    sample_root = _find_resource_dir("sample_data")
    qml_root = _find_resource_dir("qml")

    initial_csv = ""
    if len(sys.argv) > 1:
        initial_csv = os.path.abspath(sys.argv[1])
    else:
        default_cand = sample_root / "explosives" / "expl_003_Explosives.csv"
        if default_cand.is_file():
            initial_csv = str(default_cand)

    orig_init = Backend.__init__

    def _patched_init(self: Backend, parent: QObject | None = None) -> None:
        orig_init(self, initial_csv=initial_csv, parent=parent)

    Backend.__init__ = _patched_init  # type: ignore[method-assign]

    engine = QQmlApplicationEngine()
    qml_path = qml_root / "Main.qml"
    engine.load(QUrl.fromLocalFile(str(qml_path)))
    if not engine.rootObjects():
        return 1

    screenshot_path = os.environ.get("ENOSE_SCREENSHOT", "")
    if screenshot_path:
        root_win = engine.rootObjects()[0]

        def _capture_and_exit() -> None:
            try:
                os.makedirs(os.path.dirname(os.path.abspath(screenshot_path)), exist_ok=True)
                img = root_win.grabWindow()
                img.save(screenshot_path)
            finally:
                app.quit()

        QTimer.singleShot(900, _capture_and_exit)

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
