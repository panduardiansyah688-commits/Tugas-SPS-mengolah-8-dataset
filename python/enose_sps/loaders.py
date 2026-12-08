"""Dataset loaders and unified CSV I/O for the eight e-nose datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import re
from typing import Any

import h5py
import numpy as np
import openpyxl
import pandas as pd


@dataclass
class Recording:
    """Unified representation of a single e-nose recording."""

    dataset: str
    name: str
    time: np.ndarray
    X: np.ndarray
    channels: list[str]
    fs: float
    label: str | int
    metadata: dict[str, Any] = field(default_factory=dict)


def _find_dataset_subdir(root: str | os.PathLike[str], prefix: str) -> str:
    root_str = os.fspath(root)
    for entry in sorted(os.listdir(root_str)):
        full = os.path.join(root_str, entry)
        if os.path.isdir(full) and entry.lower().startswith(prefix.lower()):
            return full
    raise FileNotFoundError(f"Dataset directory starting with {prefix!r} not found in {root_str}")


def load_beef(root: str | os.PathLike[str]) -> list[Recording]:
    """Load the 12 beef cut spoilage recordings (11 MOS sensors, Ts=60 s)."""
    base = _find_dataset_subdir(root, "Dataset for electronic nose from various beef cuts")
    xlsx_path = os.path.join(base, "e-nose_dataset_12_beef_cuts.xlsx")
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    recs: list[Recording] = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows = list(ws.iter_rows(values_only=True))
            if len(rows) < 2:
                continue
            header = [str(c).strip() for c in rows[0]]
            channels = header[3:]
            data = np.asarray(rows[1:], dtype=float)
            minutes = data[:, 0]
            tvc = data[:, 1]
            # Evaluate discrete quality label (1..4) cleanly even if formula cached None
            q_label = np.where(
                np.isnan(data[:, 2]),
                np.where(tvc < 3.0, 1, np.where(tvc < 4.0, 2, np.where(tvc < 5.0, 3, 4))),
                data[:, 2],
            ).astype(int)
            X = data[:, 3:]
            recs.append(
                Recording(
                    dataset="beef",
                    name=sheet_name,
                    time=minutes * 60.0,
                    X=X,
                    channels=channels,
                    fs=1.0 / 60.0,
                    label=sheet_name,
                    metadata={
                        "tvc": tvc,
                        "quality_label": q_label,
                        "minutes": minutes,
                    },
                )
            )
    finally:
        wb.close()
    return recs


def load_pork(root: str | os.PathLike[str]) -> list[Recording]:
    """Load the 420 pork adulteration recordings (8 MQ sensors + temp/RH, Ts=2 s)."""
    base = _find_dataset_subdir(root, "The dataset for pork adulteration")
    data_dir = os.path.join(base, "Data_Pork_Adulteration")
    channels = ["MQ2", "MQ4", "MQ6", "MQ9", "MQ135", "MQ136", "MQ137", "MQ138"]
    recs: list[Recording] = []

    def _sort_key(fn: str) -> tuple[str, int]:
        stem = os.path.splitext(fn)[0]
        parts = stem.split("_")
        return (parts[0], int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0)

    for fn in sorted(os.listdir(data_dir), key=_sort_key):
        if not fn.lower().endswith(".csv"):
            continue
        stem = os.path.splitext(fn)[0]
        parts = stem.split("_")
        label = parts[0]
        rep = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
        arr = np.loadtxt(os.path.join(data_dir, fn), delimiter=",", dtype=float)
        if arr.ndim == 1:
            arr = arr[None, :]
        X = arr[:, :8]
        env = arr[:, 8:] if arr.shape[1] > 8 else np.empty((len(arr), 0))
        recs.append(
            Recording(
                dataset="pork",
                name=stem,
                time=np.arange(len(X), dtype=float) * 2.0,
                X=X,
                channels=channels,
                fs=0.5,
                label=label,
                metadata={
                    "pork_pct": int(label[1:]) if label[1:].isdigit() else 0,
                    "rep": rep,
                    "env": env,
                    "env_channels": ["Temp", "RH"],
                },
            )
        )
    return recs


def load_nh3_h2(root: str | os.PathLike[str]) -> list[Recording]:
    """Load the 35 NH3/H2 gas mixture recordings (10 normalized channels)."""
    base = _find_dataset_subdir(root, "NH3H2 Gas mixture dataset")
    csv_path = os.path.join(base, "Private Dataset mix NH3H2.csv")
    df = pd.read_csv(csv_path)
    feat_cols = [f"feature {i}" for i in range(1, 11)]
    channels = [f"S{i}" for i in range(1, 11)]
    recs: list[Recording] = []
    for (gas_a, gas_b, lbl), grp in df.groupby(["Gas A", "Gas B", "Label"], sort=False):
        X = grp[feat_cols].to_numpy(dtype=float)
        recs.append(
            Recording(
                dataset="nh3_h2",
                name=f"mix_{int(lbl):02d}_NH3_{gas_a:g}_H2_{gas_b:g}",
                time=np.arange(len(X), dtype=float),
                X=X,
                channels=channels,
                fs=1.0,
                label=int(lbl),
                metadata={"nh3_ppm": float(gas_a), "h2_ppm": float(gas_b)},
            )
        )
    return recs


def load_explosives(root: str | os.PathLike[str]) -> list[Recording]:
    """Load the 420 mixed explosives recordings (6 MOX sensors + temp, Ts=1 s)."""
    base = _find_dataset_subdir(root, "Mixed explosives dataset")
    sub = os.path.join(base, "mixed_explosives_dataset")
    h5_path = os.path.join(sub, "sensors_data_augmented.h5")
    lbl_path = os.path.join(sub, "binary_labels_augmented.txt")
    with h5py.File(h5_path, "r") as f:
        data = f["dataset_1"][:]  # (420, 7, 300)
    with open(lbl_path, encoding="utf-8") as fp:
        labels = [line.strip() for line in fp if line.strip()]
    channels = [f"MOX{i}" for i in range(1, 7)]
    recs: list[Recording] = []
    for idx in range(len(data)):
        temp = data[idx, 0, :].astype(float)
        X = data[idx, 1:7, :].T.astype(float)
        lbl = labels[idx] if idx < len(labels) else "unknown"
        recs.append(
            Recording(
                dataset="explosives",
                name=f"expl_{idx:03d}",
                time=np.arange(X.shape[0], dtype=float),
                X=X,
                channels=channels,
                fs=1.0,
                label=lbl,
                metadata={"temp": temp, "index": idx},
            )
        )
    return recs


def load_polymer(root: str | os.PathLike[str]) -> list[Recording]:
    """Load the 31.7 h polymer-carbon composite array recording (56 channels, Ts=30 s)."""
    base = _find_dataset_subdir(root, "Multi-Task Spiking Neural Network")
    xlsx_path = os.path.join(
        base,
        "Multi-Task Spiking Neural Network for Simultaneous Vapor Recognition and Concentration Estimation.xlsx",
    )
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
        ws = wb["Raw Data"]
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    ida_row = rows[0]
    sensor_row = rows[1]
    channels: list[str] = []
    cur_ida = "IDA1"
    for col_idx in range(len(sensor_row)):
        if col_idx < len(ida_row) and ida_row[col_idx] is not None:
            cur_ida = str(ida_row[col_idx]).replace(" ", "").replace("#", "")
        s_label = str(sensor_row[col_idx]).replace("Sensor ", "S").replace(" ", "")
        channels.append(f"{cur_ida}-{s_label}")
    X = np.asarray(rows[2:], dtype=float)
    return [
        Recording(
            dataset="polymer",
            name="polymer_array_47_cycles",
            time=np.arange(len(X), dtype=float) * 30.0,
            X=X,
            channels=channels,
            fs=1.0 / 30.0,
            label="4_vapors_47_cycles",
            metadata={"cycle_samples": 80, "num_cycles": 47},
        )
    ]


def load_ob(root: str | os.PathLike[str]) -> list[Recording]:
    """Load the 99 staircase thermal modulation OB recordings (15 voltages x 30 sensors)."""
    base = _find_dataset_subdir(root, "Staircase thermal modulation")
    df_data = pd.read_excel(os.path.join(base, "data.xlsx"), header=None)
    df_lbl = pd.read_excel(os.path.join(base, "label.xlsx"), header=None)
    voltages = np.round(np.arange(15, dtype=float) * 0.2 + 2.6, 2)
    channels = [f"S{i:02d}" for i in range(1, 31)]
    arr = df_data.to_numpy(dtype=float)
    labels = df_lbl.iloc[:, 0].to_numpy(dtype=int)
    recs: list[Recording] = []
    for idx in range(len(arr)):
        X = arr[idx].reshape(30, 15).T.copy()
        recs.append(
            Recording(
                dataset="ob",
                name=f"ob_{idx:03d}_class_{int(labels[idx]):02d}",
                time=voltages.copy(),
                X=X,
                channels=channels,
                fs=5.0,  # 1 / 0.2 V step
                label=int(labels[idx]),
                metadata={"voltages": voltages.copy(), "index": idx},
            )
        )
    return recs


_CAL_NAME_RE = re.compile(r"^(\d{8})-([a-zA-Z]+)-(\d+)-?ppm-(\d+)\.txt$")

_CHEM_EN_MAP = {
    "bingtong": "acetone",
    "jiaben": "toluene",
    "jiaquan": "formaldehyde",
    "yisuanyizhi": "ethyl_acetate",
    "yisuan": "acetic_acid",
    "yichun": "ethanol",
    "anqi": "ammonia",
    "zhengjiwan": "n-hexane",
    "yiquan": "acetaldehyde",
    "zhengdingan": "n-butylamine",
    "silvyixi": "tetrachloroethylene",
    "siqingfunan": "tetrahydrofuran",
    "ben": "benzene",
    "yibingcun": "isopropanol",
}


def load_calibration(root: str | os.PathLike[str]) -> list[Recording]:
    """Load calibration chemical recordings (39 gas + 7 environmental channels, Ts=1 s)."""
    base = _find_dataset_subdir(root, "Calibration chemicals selection")
    ds_dir = os.path.join(base, "data", "dataset")
    gas_channels = [f"G{i:02d}" for i in range(1, 40)]
    env_channels = [f"E{i:02d}" for i in range(1, 8)]
    recs: list[Recording] = []

    for sub, batch_name in [("jiaozhun", "Dec2021"), ("jiaozhdf", "Apr2022")]:
        sub_dir = os.path.join(ds_dir, sub)
        if not os.path.isdir(sub_dir):
            continue
        for fn in sorted(os.listdir(sub_dir)):
            if not fn.lower().endswith(".txt"):
                continue
            m = _CAL_NAME_RE.match(fn)
            if m:
                date_str, chem_pin, conc_str, rep_str = m.groups()
                conc_ppm = int(conc_str)
                rep = int(rep_str)
            else:
                stem = os.path.splitext(fn)[0]
                parts = stem.split("-")
                date_str = parts[0]
                chem_pin = parts[1] if len(parts) > 1 else "unknown"
                conc_ppm = 0
                rep = 0
            df = pd.read_csv(os.path.join(sub_dir, fn), sep=r"\s+", header=None)
            env = df.iloc[:, 5:12].to_numpy(dtype=float)
            X = df.iloc[:, 12:51].to_numpy(dtype=float)
            frac_lt_neg1000 = float((X < -1000.0).mean())
            recs.append(
                Recording(
                    dataset="calibration",
                    name=os.path.splitext(fn)[0],
                    time=np.arange(len(X), dtype=float),
                    X=X,
                    channels=gas_channels,
                    fs=1.0,
                    label=_CHEM_EN_MAP.get(chem_pin, chem_pin),
                    metadata={
                        "chemical_pinyin": chem_pin,
                        "chemical": _CHEM_EN_MAP.get(chem_pin, chem_pin),
                        "batch": batch_name,
                        "subdir": sub,
                        "date": date_str,
                        "conc_ppm": conc_ppm,
                        "rep": rep,
                        "env": env,
                        "env_channels": env_channels,
                        "frac_lt_neg1000": frac_lt_neg1000,
                    },
                )
            )
    return recs


def _natural_sample_key(s: str) -> tuple[str, int]:
    m = re.match(r"^(.*?)(\d+)$", s)
    if m:
        return (m.group(1), int(m.group(2)))
    return (s, 0)


def load_fruit(root: str | os.PathLike[str]) -> list[Recording]:
    """Load the 276 fruit/vegetable MOS & NIR recordings (irregular sampling)."""
    base = _find_dataset_subdir(root, "MOS-Based Gas and NIR Spectral Sensors")
    ds_dir = os.path.join(base, "Dataset")
    recs: list[Recording] = []

    for cat in ["Fruits", "Vegetables"]:
        cat_dir = os.path.join(ds_dir, cat)
        if not os.path.isdir(cat_dir):
            continue
        for item in sorted(os.listdir(cat_dir)):
            item_dir = os.path.join(cat_dir, item)
            if not os.path.isdir(item_dir):
                continue

            # Preload mq135 timestamps/labels as fallback if a sensor CSV lacks label (e.g. Carrot/mq4)
            fallback_ref: pd.DataFrame | None = None
            for fn in sorted(os.listdir(item_dir)):
                if fn.startswith("mq135-"):
                    ref_df = pd.read_csv(os.path.join(item_dir, fn))
                    if "label" in ref_df.columns:
                        ref_df["sample_name"] = ref_df["value"].astype(str).str.split(":").str[0]
                        ref_df["ts"] = pd.to_datetime(ref_df["created_at"], utc=True)
                        fallback_ref = ref_df.sort_values("ts")
                    break

            for fn in sorted(os.listdir(item_dir)):
                if not fn.lower().endswith(".csv"):
                    continue
                sensor = fn.split("-")[0].lower()
                df = pd.read_csv(os.path.join(item_dir, fn))
                parts = df["value"].astype(str).str.split(":", n=1, expand=True)
                df["sample_name"] = parts[0]
                df["val_str"] = parts[1]
                df["ts"] = pd.to_datetime(df["created_at"], utc=True)

                for sample_name in sorted(df["sample_name"].unique(), key=_natural_sample_key):
                    grp = df[df["sample_name"] == sample_name].sort_values("ts").reset_index(drop=True)
                    t_sec = (grp["ts"] - grp["ts"].iloc[0]).dt.total_seconds().to_numpy(dtype=float)

                    if sensor == "as7263":
                        X = np.asarray(
                            [list(map(float, s.split(","))) for s in grp["val_str"]],
                            dtype=float,
                        )
                        channels = [f"NIR_{i}" for i in range(1, X.shape[1] + 1)]
                    else:
                        X = grp["val_str"].astype(float).to_numpy()[:, None]
                        channels = [sensor.upper()]

                    if "label" in grp.columns:
                        lbls = grp["label"].astype(str).tolist()
                    elif fallback_ref is not None:
                        sub_ref = fallback_ref[fallback_ref["sample_name"] == sample_name]
                        if len(sub_ref) > 0:
                            merged = pd.merge_asof(
                                grp[["ts"]],
                                sub_ref[["ts", "label"]],
                                on="ts",
                                direction="nearest",
                            )
                            lbls = merged["label"].astype(str).tolist()
                        else:
                            lbls = ["unknown"] * len(grp)
                    else:
                        lbls = ["unknown"] * len(grp)

                    diffs = np.diff(t_sec)
                    pos_diffs = diffs[diffs > 0]
                    fs = float(1.0 / np.median(pos_diffs)) if len(pos_diffs) > 0 else 0.0
                    recs.append(
                        Recording(
                            dataset="fruit",
                            name=f"{item.lower()}_{sensor}_{sample_name}",
                            time=t_sec,
                            X=X,
                            channels=channels,
                            fs=fs,
                            label=lbls[-1] if lbls else "unknown",
                            metadata={
                                "category": cat,
                                "commodity": item,
                                "sensor": sensor,
                                "sample_name": sample_name,
                                "labels_series": lbls,
                                "irregular": True,
                            },
                        )
                    )
    return recs


def load_all(root: str | os.PathLike[str]) -> dict[str, list[Recording]]:
    """Load all eight datasets into a dictionary keyed by dataset short name."""
    return {
        "beef": load_beef(root),
        "pork": load_pork(root),
        "nh3_h2": load_nh3_h2(root),
        "explosives": load_explosives(root),
        "polymer": load_polymer(root),
        "ob": load_ob(root),
        "calibration": load_calibration(root),
        "fruit": load_fruit(root),
    }


def save_unified_csv(rec: Recording, path: str | os.PathLike[str]) -> None:
    """Save a Recording in the unified CSV format (Kode 1.1)."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    header_comment = (
        f"# dataset={rec.dataset}; name={rec.name}; label={rec.label}; fs={rec.fs:.6g}"
    )
    cols = ["time_s"] + list(rec.channels)
    with open(path, "w", encoding="utf-8", newline="") as fp:
        fp.write(header_comment + "\n")
        fp.write(",".join(cols) + "\n")
        for i in range(len(rec.time)):
            t_val = rec.time[i]
            t_str = f"{int(t_val)}" if float(t_val).is_integer() else f"{t_val:.6g}"
            row_vals = [f"{v:.8g}" for v in rec.X[i]]
            fp.write(t_str + "," + ",".join(row_vals) + "\n")


def load_unified_csv(path: str | os.PathLike[str]) -> Recording:
    """Read a unified CSV recording with `# dataset=...; name=...; label=...; fs=...` header."""
    meta: dict[str, str] = {}
    with open(path, encoding="utf-8") as fp:
        first_line = fp.readline().strip()
        if first_line.startswith("#"):
            body = first_line[1:].strip()
            for part in body.split(";"):
                if "=" in part:
                    k, v = part.split("=", 1)
                    meta[k.strip()] = v.strip()
            df = pd.read_csv(fp)
        else:
            fp.seek(0)
            df = pd.read_csv(fp)

    time_col = df.columns[0]
    channels = list(df.columns[1:])
    time_arr = df[time_col].to_numpy(dtype=float)
    X = df[channels].to_numpy(dtype=float)
    if "fs" in meta:
        fs = float(meta["fs"])
    elif len(time_arr) > 1 and np.median(np.diff(time_arr)) > 0:
        fs = float(1.0 / np.median(np.diff(time_arr)))
    else:
        fs = 1.0

    return Recording(
        dataset=meta.get("dataset", "unknown"),
        name=meta.get("name", os.path.splitext(os.path.basename(path))[0]),
        time=time_arr,
        X=X,
        channels=channels,
        fs=fs,
        label=meta.get("label", "unknown"),
        metadata={"source_path": os.fspath(path)},
    )
