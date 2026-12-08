use std::fs;
use std::path::Path;
use cxx_qt_build::{CxxQtBuilder, QmlModule};

fn main() {
    let dst_qml = Path::new("qml");
    let _ = fs::create_dir_all(dst_qml);
    let qml_files = [
        "Main.qml",
        "Plot.qml",
        "HeatmapPlot.qml",
        "ScatterPlot.qml",
        "BarPlot.qml",
        "ConfusionMatrixPlot.qml",
    ];
    for fname in qml_files {
        let src = Path::new("../../qml").join(fname);
        let dst = dst_qml.join(fname);
        if src.exists() {
            println!("cargo:rerun-if-changed={}", src.display());
            let _ = fs::copy(&src, &dst);
        }
    }

    CxxQtBuilder::new_qml_module(QmlModule::new("com.its.enose").qml_files([
        "qml/Main.qml",
        "qml/Plot.qml",
        "qml/HeatmapPlot.qml",
        "qml/ScatterPlot.qml",
        "qml/BarPlot.qml",
        "qml/ConfusionMatrixPlot.qml",
    ]))
    .file("src/backend.rs")
    .build();
}
