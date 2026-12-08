"""Export unified CSV recordings across all eight datasets (Kode 1.1 & 6.5)."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT_DIR / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from enose_sps import loaders  # noqa: E402


def select_stratified(recs: list[loaders.Recording], max_n: int, ds_name: str) -> list[loaders.Recording]:
    """Select representative recordings (ensuring key module samples are included)."""
    if len(recs) <= max_n:
        return recs

    selected: list[loaders.Recording] = []
    used: set[int] = set()

    # Ensure famous module records are included if present
    pin_names = {
        "explosives": ["expl_003"],
        "pork": ["S000_10"],
        "calibration": ["20211210-anqi-100ppm-1", "20220419-siqingfunan-100ppm-1"],
    }.get(ds_name, [])
    for target in pin_names:
        for i, r in enumerate(recs):
            if r.name == target and i not in used:
                selected.append(r)
                used.add(i)

    # Round-robin across labels for diversity
    by_label: dict[str, list[int]] = {}
    for i, r in enumerate(recs):
        if i not in used:
            by_label.setdefault(str(r.label), []).append(i)
    keys = sorted(by_label.keys())
    pos = {k: 0 for k in keys}
    while len(selected) < max_n and keys:
        progressed = False
        for k in list(keys):
            idx_list = by_label[k]
            if pos[k] < len(idx_list):
                idx = idx_list[pos[k]]
                pos[k] += 1
                selected.append(recs[idx])
                used.add(idx)
                progressed = True
                if len(selected) >= max_n:
                    break
        if not progressed:
            break
    return selected


def export_unified(datasets_dir: str, out_dir: str, max_per_dataset: int = 14) -> int:
    all_ds = loaders.load_all(datasets_dir)
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    total = 0

    for ds_name, recs in all_ds.items():
        # Adjust per-dataset cap so total across 8 datasets matches ~110 recordings
        # beef(12) + polymer(1) + nh3_h2(16) + pork(16) + explosives(16) + ob(16) + calibration(17) + fruit(16) = 110
        cap = max_per_dataset
        if max_per_dataset == 14:
            cap_map = {
                "beef": 12,
                "polymer": 1,
                "pork": 16,
                "nh3_h2": 16,
                "explosives": 16,
                "ob": 16,
                "calibration": 17,
                "fruit": 16,
            }
            cap = cap_map.get(ds_name, max_per_dataset)
        chosen = select_stratified(recs, cap, ds_name)
        ds_out = out_root / ds_name
        ds_out.mkdir(parents=True, exist_ok=True)
        for r in chosen:
            safe_lbl = str(r.label).replace("/", "_").replace(" ", "_")
            fname = f"{r.name}_{safe_lbl}.csv"
            loaders.save_unified_csv(r, ds_out / fname)
            total += 1
        print(f"Exported {len(chosen):3d} recordings -> {ds_out}")
    print(f"Total exported unified CSVs: {total}")
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Export unified CSV sample dataset")
    parser.add_argument("datasets_dir", help="Path to raw Datasets directory")
    parser.add_argument("out_dir", help="Path to sample_data output directory")
    parser.add_argument("--max-per-dataset", type=int, default=14)
    args = parser.parse_args()
    export_unified(args.datasets_dir, args.out_dir, args.max_per_dataset)


if __name__ == "__main__":
    main()
