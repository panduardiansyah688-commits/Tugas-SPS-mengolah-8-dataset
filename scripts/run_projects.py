"""Run all Chapter 7 project pipelines (P1-P8) and save full summary JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT_DIR / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from enose_sps import projects  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Execute P1-P8 e-nose projects")
    parser.add_argument("datasets_dir", help="Path to raw Datasets directory")
    parser.add_argument("out_dir", help="Output directory for P1-P8 reports")
    parser.add_argument("--engine", choices=["python", "rust"], default="python", help="DSP engine backend")
    args = parser.parse_args()

    out_path = Path(args.out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    all_res = {}
    for pid in [f"P{i}" for i in range(1, 9)]:
        res = projects.run_project(pid, args.datasets_dir, engine=args.engine)
        all_res[pid] = res
        print(res["summary"])
        print()

    with open(out_path / "projects_p1_p8_summary.json", "w", encoding="utf-8") as fp:
        json.dump(all_res, fp, indent=2)
    print(f"Saved P1-P8 summary -> {out_path / 'projects_p1_p8_summary.json'}")


if __name__ == "__main__":
    main()
