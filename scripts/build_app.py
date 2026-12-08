"""Build the standalone E-Nose Signal Lab Windows GUI executable with PyInstaller."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]
WORK_ROOT = REPO_ROOT.parent

EXCLUDED_MODULES = [
    "matplotlib",
    "pytest",
    "IPython",
    "streamlit",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DAnimation",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtGraphs",
    "PySide6.QtGraphsWidgets",
    "PySide6.QtQuick3D",
    "PySide6.QtQuick3DAssetImport",
    "PySide6.QtQuick3DRuntimeRender",
    "PySide6.QtSql",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtSerialBus",
    "PySide6.QtWebSockets",
    "PySide6.QtWebChannel",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtTest",
    "PySide6.QtSvgWidgets",
    "PySide6.QtPrintSupport",
]


def build(mode: str, app_name: str, deploy_root: bool) -> int:
    app_entry = REPO_ROOT / "python" / "gui" / "app.py"
    icon_path = REPO_ROOT / "python" / "gui" / "enose_icon.ico"
    qml_dir = REPO_ROOT / "qml"
    sample_dir = REPO_ROOT / "sample_data"
    outputs_dir = REPO_ROOT / "outputs"
    dist_dir = REPO_ROOT / "dist"
    build_dir = REPO_ROOT / "build"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        f"--{mode}",
        "--name",
        app_name,
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(build_dir),
        "--specpath",
        str(build_dir),
        "--paths",
        str(REPO_ROOT / "python"),
        "--hidden-import",
        "enose_dsp",
        "--collect-all",
        "enose_dsp",
        "--collect-submodules",
        "enose_sps",
        "--add-data",
        f"{qml_dir};qml",
        "--add-data",
        f"{sample_dir};sample_data",
    ]
    if icon_path.is_file():
        cmd.extend(["--icon", str(icon_path), "--add-data", f"{icon_path};."])
    for preview_json in ("bab5_preview.json", "projects_p1_p8_summary.json"):
        p_json = outputs_dir / preview_json
        if p_json.is_file():
            cmd.extend(["--add-data", f"{p_json};outputs"])
    for mod in EXCLUDED_MODULES:
        cmd.extend(["--exclude-module", mod])
    cmd.append(str(app_entry))

    print("Running:", " ".join(cmd))
    res = subprocess.run(cmd, cwd=str(REPO_ROOT))
    if res.returncode != 0:
        return res.returncode

    if deploy_root:
        if mode == "onefile":
            src = dist_dir / f"{app_name}.exe"
            dst = WORK_ROOT / f"{app_name}.exe"
            shutil.copy2(src, dst)
            print(f"Copied standalone exe -> {dst}")
        else:
            exe_target = dist_dir / app_name / f"{app_name}.exe"
            lnk_path = WORK_ROOT / f"{app_name}.lnk"
            ps_cmd = (
                "$w = New-Object -ComObject WScript.Shell; "
                f"$s = $w.CreateShortcut('{lnk_path}'); "
                f"$s.TargetPath = '{exe_target}'; "
                f"$s.WorkingDirectory = '{WORK_ROOT}'; "
                f"$s.IconLocation = '{exe_target},0'; "
                "$s.Save()"
            )
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], check=True)
            print(f"Created Windows shortcut -> {lnk_path}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build standalone E-Nose Signal Lab GUI app")
    parser.add_argument("--mode", choices=["onedir", "onefile"], default="onedir")
    parser.add_argument("--name", default="E-Nose Signal Lab")
    parser.add_argument("--no-deploy-root", action="store_true")
    args = parser.parse_args()
    return build(args.mode, args.name, not args.no_deploy_root)


if __name__ == "__main__":
    raise SystemExit(main())
