#[cxx_qt::bridge]
pub mod qobject {
    unsafe extern "C++" {
        include!("cxx-qt-lib/qstring.h");
        type QString = cxx_qt_lib::QString;
        include!("cxx-qt-lib/qstringlist.h");
        type QStringList = cxx_qt_lib::QStringList;
        include!("cxx-qt-lib/qlist.h");
        type QList_f64 = cxx_qt_lib::QList<f64>;
    }

    #[auto_cxx_name]
    unsafe extern "RustQt" {
        #[qobject]
        #[qml_element]
        // Global properties
        #[qproperty(QString, status)]
        #[qproperty(QString, file_name)]
        #[qproperty(QString, backend_name)]
        #[qproperty(QStringList, engines)]
        #[qproperty(QStringList, datasets)]
        #[qproperty(QStringList, recordings)]
        #[qproperty(QString, current_dataset)]
        #[qproperty(QString, current_dataset_label)]
        #[qproperty(QString, current_recording)]
        #[qproperty(QString, current_recording_label)]
        #[qproperty(QStringList, channels)]
        #[qproperty(f64, fs)]
        #[qproperty(bool, has_cleaned)]
        // Page 1: E-Nose & Data Cleaning properties
        #[qproperty(QList_f64, clean_time)]
        #[qproperty(QList_f64, clean_raw_ch)]
        #[qproperty(QList_f64, clean_new_ch)]
        #[qproperty(QString, clean_summary)]
        #[qproperty(QString, clean_table)]
        #[qproperty(QList_f64, multi_x)]
        #[qproperty(QList_f64, multi_y1)]
        #[qproperty(QList_f64, multi_y2)]
        #[qproperty(QList_f64, multi_y3)]
        // Page 2: Konvolusi Lanjut properties
        #[qproperty(QList_f64, b2_time)]
        #[qproperty(QList_f64, b2_raw)]
        #[qproperty(QList_f64, b2_ma)]
        #[qproperty(QList_f64, b2_gauss)]
        #[qproperty(QList_f64, b2_sg)]
        #[qproperty(QList_f64, b2_onset_x)]
        #[qproperty(QList_f64, b2_onset_y)]
        #[qproperty(QList_f64, b2_fk)]
        #[qproperty(QList_f64, b2_hma)]
        #[qproperty(QList_f64, b2_hg)]
        #[qproperty(QList_f64, b2_hsg)]
        #[qproperty(QList_f64, b2_dcd)]
        #[qproperty(QList_f64, b2_dsg)]
        #[qproperty(f64, b2_mad_thresh)]
        #[qproperty(QList_f64, b2_xcorr_t)]
        #[qproperty(QList_f64, b2_xcorr_r)]
        #[qproperty(QList_f64, b2_chat)]
        #[qproperty(QString, b2_summary)]
        // Page 3: DFT & FFT Lanjut properties
        #[qproperty(QList_f64, b3_fft_f)]
        #[qproperty(QList_f64, b3_fft_db1)]
        #[qproperty(QList_f64, b3_fft_db2)]
        #[qproperty(QList_f64, b3_fft_db3)]
        #[qproperty(QString, b3_fft_label1)]
        #[qproperty(QString, b3_fft_label2)]
        #[qproperty(QString, b3_fft_label3)]
        #[qproperty(QList_f64, b3_psd_f_per)]
        #[qproperty(QList_f64, b3_psd_per)]
        #[qproperty(QList_f64, b3_psd_wel)]
        #[qproperty(QList_f64, b3_stft_flat)]
        #[qproperty(i32, b3_stft_rows)]
        #[qproperty(i32, b3_stft_cols)]
        #[qproperty(f64, b3_stft_tmin)]
        #[qproperty(f64, b3_stft_tmax)]
        #[qproperty(f64, b3_stft_fmax)]
        #[qproperty(QList_f64, b3_desc_bins)]
        #[qproperty(QList_f64, b3_desc_mags)]
        #[qproperty(QString, b3_summary)]
        // Page 4: Filter Digital Lanjut (incl. Table 6.2 contract)
        #[qproperty(QString, feature_text)]
        #[qproperty(QList_f64, time_axis)]
        #[qproperty(QList_f64, raw_data)]
        #[qproperty(QList_f64, causal_data)]
        #[qproperty(QList_f64, filt_data)]
        #[qproperty(QList_f64, spec_f)]
        #[qproperty(QList_f64, spec_x)]
        #[qproperty(QList_f64, spec_y)]
        #[qproperty(QList_f64, resp_f)]
        #[qproperty(QList_f64, resp_db)]
        #[qproperty(QList_f64, resp_db_causal)]
        #[qproperty(QList_f64, group_delay)]
        // Page 5: Dari Sinyal ke Keputusan properties
        #[qproperty(QList_f64, b5_pca_x)]
        #[qproperty(QList_f64, b5_pca_y)]
        #[qproperty(QStringList, b5_pca_labels)]
        #[qproperty(QStringList, b5_bar_labels)]
        #[qproperty(QList_f64, b5_bar_values)]
        #[qproperty(QString, b5_summary)]
        #[qproperty(QStringList, b5_cm_labels)]
        #[qproperty(QList_f64, b5_cm_lda)]
        #[qproperty(QList_f64, b5_cm_knn)]
        #[qproperty(QString, b5_cm_subtitle)]
        // Page 6: Proyek P1-P8 properties
        #[qproperty(QString, p_summary)]
        #[qproperty(QString, p_active_id)]
        #[qproperty(bool, p_left_is_bar)]
        #[qproperty(QString, p_left_title)]
        #[qproperty(QString, p_left_x_label)]
        #[qproperty(QString, p_left_y_label)]
        #[qproperty(QString, p_left_label1)]
        #[qproperty(QString, p_left_label2)]
        #[qproperty(QString, p_left_label3)]
        #[qproperty(QList_f64, p_left_xs)]
        #[qproperty(QList_f64, p_left_ys1)]
        #[qproperty(QList_f64, p_left_ys2)]
        #[qproperty(QList_f64, p_left_ys3)]
        #[qproperty(QList_f64, p_left_mx)]
        #[qproperty(QList_f64, p_left_my)]
        #[qproperty(QStringList, p_left_bar_labels)]
        #[qproperty(QList_f64, p_left_bar_values)]
        #[qproperty(QString, p_right_mode)]
        #[qproperty(QString, p_right_title)]
        #[qproperty(QString, p_right_x_label)]
        #[qproperty(QString, p_right_y_label)]
        #[qproperty(QString, p_right_label1)]
        #[qproperty(QString, p_right_label2)]
        #[qproperty(QList_f64, p_right_xs)]
        #[qproperty(QList_f64, p_right_ys1)]
        #[qproperty(QList_f64, p_right_ys2)]
        #[qproperty(QStringList, p_right_bar_labels)]
        #[qproperty(QList_f64, p_right_bar_values)]
        #[qproperty(QStringList, p_right_scat_labels)]
        type Backend = super::BackendRust;

        #[qinvokable]
        fn initial_file(self: &Backend) -> QString;

        #[qinvokable]
        fn initial_tab(self: &Backend) -> i32;

        #[qinvokable]
        fn initial_project(self: &Backend) -> QString;

        #[qinvokable]
        fn screenshot_path(self: &Backend) -> QString;

        #[qinvokable]
        fn set_engine(self: Pin<&mut Backend>, engine: &QString);

        #[qinvokable]
        fn set_source_mode(self: Pin<&mut Backend>, mode_str: &QString) -> bool;

        #[qinvokable]
        fn select_dataset(self: Pin<&mut Backend>, dataset: &QString) -> bool;

        #[qinvokable]
        fn select_recording(self: Pin<&mut Backend>, recording: &QString) -> bool;

        #[qinvokable]
        fn open_file(self: Pin<&mut Backend>, url: &QString) -> bool;

        #[qinvokable]
        fn inspect_active(self: Pin<&mut Backend>, ch: i32);

        #[qinvokable]
        #[allow(clippy::too_many_arguments)]
        fn clean_current_recording(
            self: Pin<&mut Backend>,
            ch: i32,
            remove_sat: bool,
            despike: &QString,
            despike_k: i32,
            despike_nsigma: f64,
            baseline_mode: &QString,
            n_base: i32,
            smooth_mode: &QString,
            smooth_param: i32,
            resample_uniform: bool,
        );

        #[qinvokable]
        fn export_clean_current_csv(self: Pin<&mut Backend>, path: &QString) -> bool;

        #[qinvokable]
        #[allow(clippy::too_many_arguments)]
        fn export_clean_dataset_batch(
            self: Pin<&mut Backend>,
            folder_url: &QString,
            exclude_invalid: bool,
            remove_sat: bool,
            despike: &QString,
            despike_k: i32,
            despike_nsigma: f64,
            baseline_mode: &QString,
            n_base: i32,
            smooth_mode: &QString,
            smooth_param: i32,
            resample_uniform: bool,
        ) -> bool;

        #[qinvokable]
        #[allow(clippy::too_many_arguments)]
        fn run_bab2(
            self: Pin<&mut Backend>,
            ch: i32,
            ma_m: i32,
            gauss_sigma: f64,
            sg_win: i32,
            sg_poly: i32,
            mad_mult: f64,
            tpl_start: i32,
            tpl_len: i32,
            tau_sec: f64,
            use_cleaned: bool,
        );

        #[qinvokable]
        #[allow(clippy::too_many_arguments)]
        fn run_bab3(
            self: Pin<&mut Backend>,
            ch: i32,
            nfft_choice: i32,
            win_name: &QString,
            detrend_mean: bool,
            goertzel_k: f64,
            welch_nperseg: i32,
            welch_overlap_pct: i32,
            stft_nperseg: i32,
            stft_overlap_pct: i32,
            use_cleaned: bool,
        );

        #[qinvokable]
        fn export_fft_csv(self: Pin<&mut Backend>, path: &QString) -> bool;

        #[qinvokable]
        #[allow(clippy::too_many_arguments)]
        fn process(
            self: Pin<&mut Backend>,
            channel: i32,
            baseline: &QString,
            filter: &QString,
            size: i32,
            cutoff: f64,
            order: i32,
            sigma: f64,
            zero_phase: bool,
            spec_window: &QString,
        );

        #[qinvokable]
        #[allow(clippy::too_many_arguments)]
        fn run_bab4(
            self: Pin<&mut Backend>,
            ch: i32,
            baseline: &QString,
            filt: &QString,
            size: i32,
            cutoff1: f64,
            cutoff2: f64,
            order: i32,
            sigma: f64,
            zp: bool,
            win: &QString,
            use_cleaned: bool,
        );

        #[qinvokable]
        fn save_csv(self: Pin<&mut Backend>, path: &QString) -> bool;

        #[qinvokable]
        fn run_bab5(self: Pin<&mut Backend>, dataset_name: &QString, preproc: &QString, feature_type: &QString);

        #[qinvokable]
        fn export_features_csv(self: Pin<&mut Backend>, path: &QString) -> bool;

        #[qinvokable]
        fn run_project(self: Pin<&mut Backend>, pid: &QString);

        #[qinvokable]
        fn export_project_json(self: Pin<&mut Backend>, path: &QString) -> bool;
    }
}

use core::pin::Pin;
use std::collections::HashMap;
use std::f64::consts::PI;
use std::path::{Path, PathBuf};
use std::time::Instant;

use cxx_qt_lib::{QList, QString, QStringList};
use enose_dsp::complex::Complex;
use enose_dsp::conv::{
    convolve, gaussian_kernel, moving_average_kernel, odd_symmetric_pad, savgol_coeffs,
    savgol_filter, xcorr, Mode,
};
use enose_dsp::features::{baseline_correct, response_features};
use enose_dsp::filters::{butter, filtfilt, fir_design, freqz, hampel, lfilter, median_filter};
use enose_dsp::io::{self, UnifiedRecording};
use enose_dsp::ml as rust_ml;
use enose_dsp::projects as rust_projects;
use enose_dsp::spectral::{fft, goertzel, magnitude_spectrum, periodogram, stft, welch, window};

const DATASET_ORDER: [&str; 8] = [
    "beef",
    "pork",
    "nh3_h2",
    "explosives",
    "polymer",
    "ob",
    "calibration",
    "fruit",
];

fn dataset_display_label(key: &str) -> &'static str {
    match key {
        "beef" => "Potongan daging sapi",
        "pork" => "Campuran daging",
        "nh3_h2" => "Campuran NH\u{2083}/H\u{2082}",
        "explosives" => "Mixed Explosives",
        "polymer" => "Larik polimer",
        "ob" => "Staircase OB",
        "calibration" => "Kalibrasi bahan kimia",
        "fruit" => "Buah dan sayuran",
        _ => "Mixed Explosives",
    }
}

fn resolve_dataset_key(name: &str) -> String {
    let t = name.trim();
    let low = t.to_lowercase();
    match low.as_str() {
        "potongan daging sapi" | "beef" => "beef".to_string(),
        "campuran daging" | "pork" => "pork".to_string(),
        "campuran nh\u{2083}/h\u{2082}" | "campuran nh3/h2" | "nh3_h2" => "nh3_h2".to_string(),
        "mixed explosives" | "explosives" => "explosives".to_string(),
        "larik polimer" | "polymer" => "polymer".to_string(),
        "staircase ob" | "ob" => "ob".to_string(),
        "kalibrasi bahan kimia" | "calibration" => "calibration".to_string(),
        "buah dan sayuran" | "fruit" => "fruit".to_string(),
        _ => t.to_string(),
    }
}

fn natural_key(s: &str) -> Vec<(u8, u64, String)> {
    let mut out = Vec::new();
    let mut cur = String::new();
    let mut is_dig = false;
    for ch in s.chars() {
        let d = ch.is_ascii_digit();
        if cur.is_empty() {
            is_dig = d;
            cur.push(ch);
        } else if d == is_dig {
            cur.push(ch);
        } else {
            if is_dig {
                out.push((0, cur.parse::<u64>().unwrap_or(0), String::new()));
            } else {
                out.push((1, 0, cur.to_lowercase()));
            }
            cur.clear();
            is_dig = d;
            cur.push(ch);
        }
    }
    if !cur.is_empty() {
        if is_dig {
            out.push((0, cur.parse::<u64>().unwrap_or(0), String::new()));
        } else {
            out.push((1, 0, cur.to_lowercase()));
        }
    }
    out
}

fn pretty_recording_label(raw_name: &str, ds_key: &str) -> String {
    let stem = raw_name
        .strip_suffix(".csv")
        .or_else(|| raw_name.strip_suffix(".CSV"))
        .unwrap_or(raw_name);
    if ds_key == "beef" && stem.len() % 2 == 1 {
        let half = (stem.len() - 1) / 2;
        if stem.as_bytes().get(half) == Some(&b'_') && stem[..half] == stem[half + 1..] {
            return stem[..half].to_string();
        }
    }
    if ds_key == "polymer" && stem.contains("47_cycles") {
        return "Larik polimer (47 siklus, 4 uap)".to_string();
    }
    stem.to_string()
}

pub struct BackendRust {
    status: QString,
    file_name: QString,
    backend_name: QString,
    engines: QStringList,
    datasets: QStringList,
    recordings: QStringList,
    current_dataset: QString,
    current_dataset_label: QString,
    current_recording: QString,
    current_recording_label: QString,
    channels: QStringList,
    fs: f64,
    has_cleaned: bool,
    // Page 1
    clean_time: QList<f64>,
    clean_raw_ch: QList<f64>,
    clean_new_ch: QList<f64>,
    clean_summary: QString,
    clean_table: QString,
    multi_x: QList<f64>,
    multi_y1: QList<f64>,
    multi_y2: QList<f64>,
    multi_y3: QList<f64>,
    // Page 2
    b2_time: QList<f64>,
    b2_raw: QList<f64>,
    b2_ma: QList<f64>,
    b2_gauss: QList<f64>,
    b2_sg: QList<f64>,
    b2_onset_x: QList<f64>,
    b2_onset_y: QList<f64>,
    b2_fk: QList<f64>,
    b2_hma: QList<f64>,
    b2_hg: QList<f64>,
    b2_hsg: QList<f64>,
    b2_dcd: QList<f64>,
    b2_dsg: QList<f64>,
    b2_mad_thresh: f64,
    b2_xcorr_t: QList<f64>,
    b2_xcorr_r: QList<f64>,
    b2_chat: QList<f64>,
    b2_summary: QString,
    // Page 3
    b3_fft_f: QList<f64>,
    b3_fft_db1: QList<f64>,
    b3_fft_db2: QList<f64>,
    b3_fft_db3: QList<f64>,
    b3_fft_label1: QString,
    b3_fft_label2: QString,
    b3_fft_label3: QString,
    b3_psd_f_per: QList<f64>,
    b3_psd_per: QList<f64>,
    b3_psd_wel: QList<f64>,
    b3_stft_flat: QList<f64>,
    b3_stft_rows: i32,
    b3_stft_cols: i32,
    b3_stft_tmin: f64,
    b3_stft_tmax: f64,
    b3_stft_fmax: f64,
    b3_desc_bins: QList<f64>,
    b3_desc_mags: QList<f64>,
    b3_summary: QString,
    // Page 4
    feature_text: QString,
    time_axis: QList<f64>,
    raw_data: QList<f64>,
    causal_data: QList<f64>,
    filt_data: QList<f64>,
    spec_f: QList<f64>,
    spec_x: QList<f64>,
    spec_y: QList<f64>,
    resp_f: QList<f64>,
    resp_db: QList<f64>,
    resp_db_causal: QList<f64>,
    group_delay: QList<f64>,
    // Page 5
    b5_pca_x: QList<f64>,
    b5_pca_y: QList<f64>,
    b5_pca_labels: QStringList,
    b5_bar_labels: QStringList,
    b5_bar_values: QList<f64>,
    b5_summary: QString,
    b5_cm_labels: QStringList,
    b5_cm_lda: QList<f64>,
    b5_cm_knn: QList<f64>,
    b5_cm_subtitle: QString,
    // Page 6
    p_summary: QString,
    p_active_id: QString,
    p_left_is_bar: bool,
    p_left_title: QString,
    p_left_x_label: QString,
    p_left_y_label: QString,
    p_left_label1: QString,
    p_left_label2: QString,
    p_left_label3: QString,
    p_left_xs: QList<f64>,
    p_left_ys1: QList<f64>,
    p_left_ys2: QList<f64>,
    p_left_ys3: QList<f64>,
    p_left_mx: QList<f64>,
    p_left_my: QList<f64>,
    p_left_bar_labels: QStringList,
    p_left_bar_values: QList<f64>,
    p_right_mode: QString,
    p_right_title: QString,
    p_right_x_label: QString,
    p_right_y_label: QString,
    p_right_label1: QString,
    p_right_label2: QString,
    p_right_xs: QList<f64>,
    p_right_ys1: QList<f64>,
    p_right_ys2: QList<f64>,
    p_right_bar_labels: QStringList,
    p_right_bar_values: QList<f64>,
    p_right_scat_labels: QStringList,
    // Internal state
    sample_root: PathBuf,
    raw_rec: Option<UnifiedRecording>,
    clean_rec: Option<UnifiedRecording>,
    last_ch: usize,
    last_fft_freqs: Vec<f64>,
    last_fft_mags: Vec<f64>,
    last_fft_db: Vec<f64>,
    last_feat_matrix: Vec<Vec<f64>>,
    last_feat_targets: Vec<String>,
    rec_display_to_raw: HashMap<String, String>,
}

fn find_sample_root() -> PathBuf {
    for cand in ["sample_data", "../sample_data", "../../sample_data"] {
        let p = PathBuf::from(cand);
        if p.is_dir() {
            return p;
        }
    }
    PathBuf::from("sample_data")
}

fn to_qlist(vals: &[f64]) -> QList<f64> {
    let mut list = QList::default();
    for &v in vals {
        list.append(v);
    }
    list
}

fn to_qstringlist<I, S>(items: I) -> QStringList
where
    I: IntoIterator<Item = S>,
    S: AsRef<str>,
{
    let mut ql = QStringList::default();
    for s in items {
        ql.append(QString::from(s.as_ref()));
    }
    ql
}

fn strip_file_url(url: &str) -> String {
    let t = url.trim();
    if let Some(rest) = t.strip_prefix("file:///") {
        // On Windows `file:///E:/...` -> `E:/...`; on Unix add leading `/`
        if rest.as_bytes().get(1) == Some(&b':') {
            rest.replace("%20", " ")
        } else {
            format!("/{}", rest.replace("%20", " "))
        }
    } else if let Some(rest) = t.strip_prefix("file://") {
        rest.replace("%20", " ")
    } else {
        t.to_string()
    }
}

fn scale_01(col: &[f64]) -> Vec<f64> {
    if col.is_empty() {
        return Vec::new();
    }
    let mn = col.iter().copied().fold(f64::INFINITY, f64::min);
    let mx = col.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let span = mx - mn;
    if span > 0.0 {
        col.iter().map(|&v| (v - mn) / span).collect()
    } else {
        vec![0.0; col.len()]
    }
}

fn format_csv_unified(rec: &UnifiedRecording, out_path: &Path) -> bool {
    if let Some(parent) = out_path.parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    let mut s = format!(
        "# dataset={}; name={}; label={}; fs={:.6}\n",
        rec.dataset, rec.name, rec.label, rec.fs
    );
    s.push_str("time_s");
    for ch in &rec.channels {
        s.push(',');
        s.push_str(ch);
    }
    s.push('\n');
    for i in 0..rec.time.len() {
        s.push_str(&format!("{:.6}", rec.time[i]));
        for col in &rec.columns {
            if let Some(&v) = col.get(i) {
                s.push_str(&format!(",{v:.8}"));
            }
        }
        s.push('\n');
    }
    std::fs::write(out_path, s).is_ok()
}

fn clean_single_recording(
    rec: &UnifiedRecording,
    remove_sat: bool,
    despike: &str,
    despike_k: usize,
    despike_nsigma: f64,
    baseline_mode: &str,
    n_base: usize,
    smooth_mode: &str,
    smooth_param: usize,
    resample_uniform: bool,
) -> (UnifiedRecording, usize, usize, f64) {
    let mut t = rec.time.clone();
    let mut cols = rec.columns.clone();
    let mut fs = if rec.fs > 0.0 { rec.fs } else { 1.0 };

    if resample_uniform && t.len() > 2 && t[t.len() - 1] > t[0] {
        let n = t.len();
        let t0 = t[0];
        let span = t[n - 1] - t0;
        let step = span / ((n - 1) as f64);
        let t_uni: Vec<f64> = (0..n).map(|i| t0 + (i as f64) * step).collect();
        let mut cols_uni = vec![vec![0.0; n]; cols.len()];
        for (ci, col) in cols.iter().enumerate() {
            for (ti, &tu) in t_uni.iter().enumerate() {
                let pos = t.partition_point(|&tv| tv <= tu).min(n - 1);
                let i0 = pos.saturating_sub(1);
                let denom = t[pos] - t[i0];
                cols_uni[ci][ti] = if denom.abs() <= 1e-12 {
                    col[i0]
                } else {
                    col[i0] + ((tu - t[i0]) / denom) * (col[pos] - col[i0])
                };
            }
        }
        t = t_uni;
        cols = cols_uni;
        if step > 0.0 {
            fs = 1.0 / step;
        }
    }

    let k_odd = if despike_k.max(3) % 2 == 0 {
        despike_k.max(3) + 1
    } else {
        despike_k.max(3)
    };
    let sm_odd = if smooth_param.max(3) % 2 == 0 {
        smooth_param.max(3) + 1
    } else {
        smooth_param.max(3)
    };
    let dp_l = despike.trim().to_ascii_lowercase();
    let sm_l = smooth_mode.trim().to_ascii_lowercase();
    let mut sat_fixed = 0usize;
    let mut spikes_fixed = 0usize;

    for col in &mut cols {
        if remove_sat {
            let bad = col.iter().filter(|&&v| v < -1000.0).count();
            if bad > 0 {
                sat_fixed += bad;
                *col = rust_projects::interpolate_bad_points(col, -1000.0);
            }
        }
        if dp_l == "median" && col.len() >= 3 {
            if let Ok(new_c) = median_filter(col, k_odd) {
                spikes_fixed += col
                    .iter()
                    .zip(&new_c)
                    .filter(|(&a, &b)| (a - b).abs() > 1e-9)
                    .count();
                *col = new_c;
            }
        } else if dp_l == "hampel" && col.len() >= 3 {
            if let Ok(new_c) = hampel(col, k_odd, despike_nsigma) {
                spikes_fixed += col
                    .iter()
                    .zip(&new_c)
                    .filter(|(&a, &b)| (a - b).abs() > 1e-9)
                    .count();
                *col = new_c;
            }
        }
        if baseline_mode.trim().to_ascii_lowercase() != "none" {
            if let Ok(b_c) = baseline_correct(col, n_base, baseline_mode) {
                *col = b_c;
            }
        }
        if sm_l == "moving_average" && col.len() >= 3 {
            if let Ok(h) = moving_average_kernel(sm_odd) {
                let pad = odd_symmetric_pad(col, (sm_odd - 1) / 2);
                if let Ok(y) = convolve(&pad, &h, Mode::Valid) {
                    *col = y;
                }
            }
        } else if sm_l == "savgol" && col.len() >= 5 {
            let p = 2usize.min(sm_odd - 1);
            if let Ok(y) = savgol_filter(col, sm_odd, p, 0, 1.0) {
                *col = y;
            }
        } else if sm_l == "butter_lowpass" && col.len() >= 8 {
            let fc = 0.1 * 0.5 * fs;
            if let Ok((b, a)) = butter(4, fc, fs, "lowpass") {
                if let Ok(y) = filtfilt(&b, &a, col) {
                    *col = y;
                }
            }
        }
    }

    let sat_frac = if cols.is_empty() || cols[0].is_empty() {
        0.0
    } else {
        let total = cols.len() * cols[0].len();
        let cnt: usize = cols
            .iter()
            .map(|c| c.iter().filter(|&&v| v < -1000.0).count())
            .sum();
        (cnt as f64) / (total as f64)
    };

    (
        UnifiedRecording {
            dataset: rec.dataset.clone(),
            name: rec.name.clone(),
            label: rec.label.clone(),
            fs,
            channels: rec.channels.clone(),
            time: t,
            columns: cols,
        },
        sat_fixed,
        spikes_fixed,
        sat_frac,
    )
}

impl Default for BackendRust {
    fn default() -> Self {
        let sample_root = find_sample_root();
        let mut datasets_vec = Vec::new();
        for d in DATASET_ORDER {
            if sample_root.join(d).is_dir() {
                datasets_vec.push(d.to_string());
            }
        }
        if datasets_vec.is_empty() {
            datasets_vec = DATASET_ORDER.iter().map(|s| s.to_string()).collect();
        }
        let dataset_labels_vec: Vec<String> = datasets_vec
            .iter()
            .map(|k| dataset_display_label(k).to_string())
            .collect();
        Self {
            status: QString::from("Siap (Rust native cxx-qt)"),
            file_name: QString::default(),
            backend_name: QString::from("cxx-qt"),
            engines: to_qstringlist(["Rust (native)"]),
            datasets: to_qstringlist(&dataset_labels_vec),
            recordings: QStringList::default(),
            current_dataset: QString::from("explosives"),
            current_dataset_label: QString::from(dataset_display_label("explosives")),
            current_recording: QString::default(),
            current_recording_label: QString::default(),
            channels: QStringList::default(),
            fs: 1.0,
            has_cleaned: false,
            clean_time: QList::default(),
            clean_raw_ch: QList::default(),
            clean_new_ch: QList::default(),
            clean_summary: QString::default(),
            clean_table: QString::default(),
            multi_x: QList::default(),
            multi_y1: QList::default(),
            multi_y2: QList::default(),
            multi_y3: QList::default(),
            b2_time: QList::default(),
            b2_raw: QList::default(),
            b2_ma: QList::default(),
            b2_gauss: QList::default(),
            b2_sg: QList::default(),
            b2_onset_x: QList::default(),
            b2_onset_y: QList::default(),
            b2_fk: QList::default(),
            b2_hma: QList::default(),
            b2_hg: QList::default(),
            b2_hsg: QList::default(),
            b2_dcd: QList::default(),
            b2_dsg: QList::default(),
            b2_mad_thresh: 0.0,
            b2_xcorr_t: QList::default(),
            b2_xcorr_r: QList::default(),
            b2_chat: QList::default(),
            b2_summary: QString::default(),
            b3_fft_f: QList::default(),
            b3_fft_db1: QList::default(),
            b3_fft_db2: QList::default(),
            b3_fft_db3: QList::default(),
            b3_fft_label1: QString::from("ch0"),
            b3_fft_label2: QString::from("ch1"),
            b3_fft_label3: QString::from("ch2"),
            b3_psd_f_per: QList::default(),
            b3_psd_per: QList::default(),
            b3_psd_wel: QList::default(),
            b3_stft_flat: QList::default(),
            b3_stft_rows: 0,
            b3_stft_cols: 0,
            b3_stft_tmin: 0.0,
            b3_stft_tmax: 1.0,
            b3_stft_fmax: 0.5,
            b3_desc_bins: QList::default(),
            b3_desc_mags: QList::default(),
            b3_summary: QString::default(),
            feature_text: QString::default(),
            time_axis: QList::default(),
            raw_data: QList::default(),
            causal_data: QList::default(),
            filt_data: QList::default(),
            spec_f: QList::default(),
            spec_x: QList::default(),
            spec_y: QList::default(),
            resp_f: QList::default(),
            resp_db: QList::default(),
            resp_db_causal: QList::default(),
            group_delay: QList::default(),
            b5_pca_x: QList::default(),
            b5_pca_y: QList::default(),
            b5_pca_labels: QStringList::default(),
            b5_bar_labels: QStringList::default(),
            b5_bar_values: QList::default(),
            b5_summary: QString::default(),
            b5_cm_labels: QStringList::default(),
            b5_cm_lda: QList::default(),
            b5_cm_knn: QList::default(),
            b5_cm_subtitle: QString::default(),
            p_summary: QString::from("Pilih P1-P8 untuk menjalankan analisis DSP Rust pada sample_data."),
            p_active_id: QString::from("P1"),
            p_left_is_bar: false,
            p_left_title: QString::from("Plot 1"),
            p_left_x_label: QString::default(),
            p_left_y_label: QString::default(),
            p_left_label1: QString::default(),
            p_left_label2: QString::default(),
            p_left_label3: QString::default(),
            p_left_xs: QList::default(),
            p_left_ys1: QList::default(),
            p_left_ys2: QList::default(),
            p_left_ys3: QList::default(),
            p_left_mx: QList::default(),
            p_left_my: QList::default(),
            p_left_bar_labels: QStringList::default(),
            p_left_bar_values: QList::default(),
            p_right_mode: QString::from("bar"),
            p_right_title: QString::from("Plot 2"),
            p_right_x_label: QString::default(),
            p_right_y_label: QString::default(),
            p_right_label1: QString::default(),
            p_right_label2: QString::default(),
            p_right_xs: QList::default(),
            p_right_ys1: QList::default(),
            p_right_ys2: QList::default(),
            p_right_bar_labels: QStringList::default(),
            p_right_bar_values: QList::default(),
            p_right_scat_labels: QStringList::default(),
            sample_root,
            raw_rec: None,
            clean_rec: None,
            last_ch: 0,
            last_fft_freqs: Vec::new(),
            last_fft_mags: Vec::new(),
            last_fft_db: Vec::new(),
            last_feat_matrix: Vec::new(),
            last_feat_targets: Vec::new(),
            rec_display_to_raw: HashMap::new(),
        }
    }
}

impl qobject::Backend {
    pub fn initial_file(&self) -> QString {
        QString::from(std::env::args().nth(1).unwrap_or_default().as_str())
    }

    pub fn initial_tab(&self) -> i32 {
        std::env::var("ENOSE_TAB")
            .ok()
            .and_then(|s| s.parse::<i32>().ok())
            .unwrap_or(0)
    }

    pub fn initial_project(&self) -> QString {
        QString::from(
            std::env::var("ENOSE_PROJECT")
                .unwrap_or_else(|_| "P1".into())
                .as_str(),
        )
    }

    pub fn screenshot_path(&self) -> QString {
        QString::from(std::env::var("ENOSE_SCREENSHOT").unwrap_or_default().as_str())
    }

    pub fn set_engine(self: Pin<&mut Self>, _engine: &QString) {}

    pub fn set_source_mode(self: Pin<&mut Self>, _mode_str: &QString) -> bool {
        let ds = self.as_ref().current_dataset().clone();
        self.select_dataset(&ds)
    }

    pub fn select_dataset(mut self: Pin<&mut Self>, dataset: &QString) -> bool {
        let ds = resolve_dataset_key(&dataset.to_string());
        let ds_dir = self.as_ref().sample_root.join(&ds);
        let mut recs = Vec::new();
        if let Ok(entries) = std::fs::read_dir(&ds_dir) {
            for entry in entries.flatten() {
                let p = entry.path();
                if p.extension().and_then(|e| e.to_str()).map(|s| s.eq_ignore_ascii_case("csv")) == Some(true) {
                    if let Some(name) = p.file_name().and_then(|s| s.to_str()) {
                        recs.push(name.to_string());
                    }
                }
            }
        }
        recs.sort_by_key(|a| natural_key(a));
        let mut disp_map = HashMap::new();
        let mut disp_list = Vec::with_capacity(recs.len());
        for raw in &recs {
            let mut lbl = pretty_recording_label(raw, &ds);
            if disp_map.contains_key(&lbl) {
                lbl = format!("{lbl} [{raw}]");
            }
            disp_map.insert(lbl.clone(), raw.clone());
            disp_list.push(lbl);
        }
        let first = recs.first().cloned();
        let first_disp = disp_list.first().cloned().unwrap_or_default();
        {
            let mut rust = self.as_mut().rust_mut();
            rust.current_dataset = QString::from(ds.as_str());
            rust.current_dataset_label = QString::from(dataset_display_label(&ds));
            rust.recordings = to_qstringlist(&disp_list);
            rust.rec_display_to_raw = disp_map;
            if let Some(ref f) = first {
                rust.current_recording = QString::from(f.as_str());
                rust.current_recording_label = QString::from(first_disp.as_str());
            }
        }
        if let Some(f) = first {
            let p = ds_dir.join(f);
            return self.open_file(&QString::from(p.to_string_lossy().as_ref()));
        }
        false
    }

    pub fn select_recording(self: Pin<&mut Self>, recording: &QString) -> bool {
        let ds = self.as_ref().current_dataset().to_string();
        let inp = recording.to_string();
        let raw = self
            .as_ref()
            .rec_display_to_raw
            .get(&inp)
            .cloned()
            .unwrap_or(inp);
        let p = self.as_ref().sample_root.join(&ds).join(&raw);
        self.open_file(&QString::from(p.to_string_lossy().as_ref()))
    }

    pub fn open_file(mut self: Pin<&mut Self>, url: &QString) -> bool {
        let path_str = strip_file_url(&url.to_string());
        match io::load_unified_csv(&path_str) {
            Ok(rec) => {
                let fname = Path::new(&path_str)
                    .file_name()
                    .and_then(|s| s.to_str())
                    .unwrap_or(&path_str)
                    .to_string();
                let fs_val = if rec.fs > 0.0 { rec.fs } else { 1.0 };
                let ch_list = to_qstringlist(&rec.channels);
                let ds_key = rec.dataset.clone();
                let ds_lbl = dataset_display_label(&ds_key).to_string();
                let rec_lbl = pretty_recording_label(&fname, &ds_key);
                let st = format!(
                    "Memuat {rec_lbl} ({ds_lbl}, N={}, C={}, fs={fs_val:.4} Hz)",
                    rec.time.len(),
                    rec.columns.len()
                );
                {
                    let mut rust = self.as_mut().rust_mut();
                    rust.current_dataset = QString::from(ds_key.as_str());
                    rust.current_dataset_label = QString::from(ds_lbl.as_str());
                    rust.current_recording = QString::from(fname.as_str());
                    rust.current_recording_label = QString::from(rec_lbl.as_str());
                    rust.file_name = QString::from(rec_lbl.as_str());
                    rust.channels = ch_list;
                    rust.fs = fs_val;
                    rust.has_cleaned = false;
                    rust.clean_rec = None;
                    rust.raw_rec = Some(rec);
                    rust.last_ch = 0;
                    rust.status = QString::from(st.as_str());
                }
                self.inspect_active(0);
                true
            }
            Err(e) => {
                self.as_mut().set_status(QString::from(e.as_str()));
                false
            }
        }
    }

    fn active_signal(&self, ch: i32, prefer_cleaned: bool) -> (Vec<f64>, f64) {
        let rec_opt = if prefer_cleaned {
            self.clean_rec.as_ref().or(self.raw_rec.as_ref())
        } else {
            self.raw_rec.as_ref()
        };
        if let Some(rec) = rec_opt {
            if !rec.columns.is_empty() {
                let idx = (ch.max(0) as usize).min(rec.columns.len() - 1);
                return (rec.columns[idx].clone(), if rec.fs > 0.0 { rec.fs } else { 1.0 });
            }
        }
        (Vec::new(), 1.0)
    }

    pub fn inspect_active(mut self: Pin<&mut Self>, ch: i32) {
        let rec = match self.as_ref().raw_rec.as_ref() {
            Some(r) if !r.columns.is_empty() => r.clone(),
            _ => return,
        };
        let c = (ch.max(0) as usize).min(rec.columns.len() - 1);
        let n_samples = rec.time.len();
        let n_ch = rec.columns.len();

        let sat_total: usize = rec
            .columns
            .iter()
            .map(|col| col.iter().filter(|&&v| v < -1000.0).count())
            .sum();
        let sat_frac = if n_samples * n_ch > 0 {
            (sat_total as f64) / ((n_samples * n_ch) as f64)
        } else {
            0.0
        };

        let mut table_lines = vec![
            format!("{:<8} {:>9} {:>9} {:>9} {:>5} {:>6}", "Ch", "Min", "Max", "Mean", "Sat", "Spike"),
            "-".repeat(52),
        ];
        let mut total_spikes = 0usize;
        for (idx, col) in rec.columns.iter().enumerate() {
            let mn = col.iter().copied().fold(f64::INFINITY, f64::min);
            let mx = col.iter().copied().fold(f64::NEG_INFINITY, f64::max);
            let mean = col.iter().sum::<f64>() / (col.len().max(1) as f64);
            let sat_c = col.iter().filter(|&&v| v < -1000.0).count();
            let spikes = if col.len() >= 5 {
                if let Ok(hc) = hampel(col, 9, 3.0) {
                    col.iter()
                        .zip(&hc)
                        .filter(|(&a, &b)| (a - b).abs() > 1e-9)
                        .count()
                } else {
                    0
                }
            } else {
                0
            };
            total_spikes += spikes;
            if idx < 20 {
                let ch_lbl: String = rec.channels[idx].chars().take(8).collect();
                table_lines.push(format!(
                    "{ch_lbl:<8} {mn:9.2} {mx:9.2} {mean:9.2} {sat_c:5} {spikes:6}"
                ));
            }
        }

        let summary = format!(
            "Dataset : {} | Rec: {} | Label: {}\nShape   : N={n_samples} x C={n_ch} | fs={:.5} Hz\nStatus  : {}\nSat(< -1000): {sat_total} ({:.2}%)\nSpikes (MAD): {total_spikes} impulsive points",
            rec.dataset,
            rec.name,
            rec.label,
            rec.fs,
            if sat_frac > 0.01 { "INVALID (>1%)" } else { "VALID" },
            sat_frac * 100.0,
        );

        let raw_c = rec.columns[c].clone();
        let new_c = self
            .as_ref()
            .clean_rec
            .as_ref()
            .and_then(|cr| cr.columns.get(c))
            .cloned()
            .unwrap_or_else(|| raw_c.clone());
        let m1 = scale_01(&rec.columns[0]);
        let m2 = rec.columns.get(1).map(|v| scale_01(v)).unwrap_or_default();
        let m3 = rec.columns.get(2).map(|v| scale_01(v)).unwrap_or_default();

        let mut rust = self.as_mut().rust_mut();
        rust.last_ch = c;
        rust.clean_time = to_qlist(&rec.time);
        rust.clean_raw_ch = to_qlist(&raw_c);
        rust.clean_new_ch = to_qlist(&new_c);
        rust.multi_x = to_qlist(&rec.time);
        rust.multi_y1 = to_qlist(&m1);
        rust.multi_y2 = to_qlist(&m2);
        rust.multi_y3 = to_qlist(&m3);
        rust.clean_summary = QString::from(summary.as_str());
        rust.clean_table = QString::from(table_lines.join("\n").as_str());
    }

    #[allow(clippy::too_many_arguments)]
    pub fn clean_current_recording(
        mut self: Pin<&mut Self>,
        ch: i32,
        remove_sat: bool,
        despike: &QString,
        despike_k: i32,
        despike_nsigma: f64,
        baseline_mode: &QString,
        n_base: i32,
        smooth_mode: &QString,
        smooth_param: i32,
        resample_uniform: bool,
    ) {
        let raw = match self.as_ref().raw_rec.as_ref() {
            Some(r) => r.clone(),
            None => return,
        };
        let (cleaned, sat_fixed, spikes_fixed, sat_frac) = clean_single_recording(
            &raw,
            remove_sat,
            &despike.to_string(),
            despike_k.max(3) as usize,
            despike_nsigma,
            &baseline_mode.to_string(),
            n_base.max(1) as usize,
            &smooth_mode.to_string(),
            smooth_param.max(3) as usize,
            resample_uniform,
        );
        let c = (ch.max(0) as usize).min(cleaned.columns.len().saturating_sub(1));
        let summary = format!(
            "CLEANED (Rust): {} ({})\nShape  : N={} x C={} | fs={:.5} Hz\nSat fixed: {sat_fixed} ({:.2}%) | Spikes fixed: {spikes_fixed}",
            cleaned.name,
            cleaned.dataset,
            cleaned.time.len(),
            cleaned.columns.len(),
            cleaned.fs,
            sat_frac * 100.0
        );
        let raw_c = raw.columns.get(c).cloned().unwrap_or_default();
        let new_c = cleaned.columns.get(c).cloned().unwrap_or_default();
        let ct = cleaned.time.clone();
        let cfs = cleaned.fs;
        let mut rust = self.as_mut().rust_mut();
        rust.clean_time = to_qlist(&ct);
        rust.clean_raw_ch = to_qlist(&raw_c);
        rust.clean_new_ch = to_qlist(&new_c);
        rust.clean_summary = QString::from(summary.as_str());
        rust.fs = cfs;
        rust.has_cleaned = true;
        rust.clean_rec = Some(cleaned);
        rust.status = QString::from("Cleaned active sheet (Rust native)");
    }

    pub fn export_clean_current_csv(mut self: Pin<&mut Self>, path: &QString) -> bool {
        let target = strip_file_url(&path.to_string());
        let rec_opt = self
            .as_ref()
            .clean_rec
            .as_ref()
            .or(self.as_ref().raw_rec.as_ref())
            .cloned();
        if let Some(rec) = rec_opt {
            if format_csv_unified(&rec, Path::new(&target)) {
                self.as_mut()
                    .set_status(QString::from(format!("Exported clean CSV -> {target}").as_str()));
                return true;
            }
        }
        false
    }

    #[allow(clippy::too_many_arguments)]
    pub fn export_clean_dataset_batch(
        mut self: Pin<&mut Self>,
        folder_url: &QString,
        exclude_invalid: bool,
        remove_sat: bool,
        despike: &QString,
        despike_k: i32,
        despike_nsigma: f64,
        baseline_mode: &QString,
        n_base: i32,
        smooth_mode: &QString,
        smooth_param: i32,
        resample_uniform: bool,
    ) -> bool {
        let root_dir = strip_file_url(&folder_url.to_string());
        let ds = self.as_ref().current_dataset().to_string();
        let ds_dir = self.as_ref().sample_root.join(&ds);
        let out_dir = PathBuf::from(root_dir).join(format!("clean_{ds}"));
        let _ = std::fs::create_dir_all(&out_dir);
        let mut exported = 0usize;
        if let Ok(entries) = std::fs::read_dir(&ds_dir) {
            for entry in entries.flatten() {
                let p = entry.path();
                if p.extension().and_then(|e| e.to_str()).map(|s| s.eq_ignore_ascii_case("csv")) == Some(true) {
                    if let Ok(rec) = io::load_unified_csv(&p.to_string_lossy()) {
                        let (cleaned, _, _, sf) = clean_single_recording(
                            &rec,
                            remove_sat,
                            &despike.to_string(),
                            despike_k.max(3) as usize,
                            despike_nsigma,
                            &baseline_mode.to_string(),
                            n_base.max(1) as usize,
                            &smooth_mode.to_string(),
                            smooth_param.max(3) as usize,
                            resample_uniform,
                        );
                        if exclude_invalid && sf > 0.01 {
                            continue;
                        }
                        if format_csv_unified(&cleaned, &out_dir.join(format!("{}.csv", cleaned.name))) {
                            exported += 1;
                        }
                    }
                }
            }
        }
        self.as_mut().set_status(QString::from(
            format!("Exported {exported} clean CSVs -> {}", out_dir.display()).as_str(),
        ));
        exported > 0
    }

    #[allow(clippy::too_many_arguments)]
    pub fn run_bab2(
        mut self: Pin<&mut Self>,
        ch: i32,
        ma_m: i32,
        gauss_sigma: f64,
        sg_win: i32,
        sg_poly: i32,
        mad_mult: f64,
        tpl_start: i32,
        tpl_len: i32,
        tau_sec: f64,
        use_cleaned: bool,
    ) {
        let (x, fs) = self.as_ref().active_signal(ch, use_cleaned);
        if x.is_empty() {
            return;
        }
        let n = x.len();
        let dt = 1.0 / fs;
        let t: Vec<f64> = (0..n).map(|i| (i as f64) * dt).collect();
        let m = (ma_m.max(1) as usize).min(n.saturating_sub(1).max(1));
        let h_ma = moving_average_kernel(m).unwrap_or_else(|_| vec![1.0]);
        let pad_ma = odd_symmetric_pad(&x, (m - 1) / 2);
        let y_ma = convolve(&pad_ma, &h_ma, Mode::Same)
            .map(|v| v[(m - 1) / 2..(m - 1) / 2 + n].to_vec())
            .unwrap_or_else(|_| x.clone());

        let sig = gauss_sigma.max(0.3);
        let h_g = gaussian_kernel(sig, None).unwrap_or_else(|_| vec![1.0]);
        let y_g = convolve(&odd_symmetric_pad(&x, h_g.len() / 2), &h_g, Mode::Valid)
            .map(|v| v.into_iter().take(n).collect::<Vec<_>>())
            .unwrap_or_else(|_| x.clone());

        let mut w_sg = sg_win.max(3) as usize;
        if w_sg % 2 == 0 {
            w_sg += 1;
        }
        w_sg = w_sg.min(if n % 2 == 1 { n } else { n.saturating_sub(1).max(3) });
        let p_sg = (sg_poly.max(0) as usize).min(w_sg - 1);
        let h_sg = savgol_coeffs(w_sg, p_sg, 0, dt).unwrap_or_else(|_| vec![1.0]);
        let y_sg = savgol_filter(&x, w_sg, p_sg, 0, dt).unwrap_or_else(|_| x.clone());

        let (fk, hma_c) = freqz(&h_ma, &[1.0], 256, fs).unwrap_or_default();
        let (_, hg_c) = freqz(&h_g, &[1.0], 256, fs).unwrap_or_default();
        let (_, hsg_c) = freqz(&h_sg, &[1.0], 256, fs).unwrap_or_default();
        let to_db = |cs: &[Complex]| -> Vec<f64> {
            cs.iter()
                .map(|c| 20.0 * c.abs().max(1e-5).log10())
                .collect()
        };

        let h_cd = [1.0 / (2.0 * dt), 0.0, -1.0 / (2.0 * dt)];
        let d_cd = convolve(&odd_symmetric_pad(&x, 1), &h_cd, Mode::Valid)
            .map(|v| v.into_iter().take(n).collect::<Vec<_>>())
            .unwrap_or_else(|_| vec![0.0; n]);
        let d_sg = savgol_filter(&x, w_sg, p_sg.max(1), 1, dt).unwrap_or_else(|_| vec![0.0; n]);
        let onsets = rust_projects::detect_sg_onsets(&x, w_sg, p_sg.max(1), dt, mad_mult, (n / 50).max(3))
            .unwrap_or_default();
        let ox: Vec<f64> = onsets.iter().map(|&i| t[i]).collect();
        let oy: Vec<f64> = onsets.iter().map(|&i| x[i]).collect();

        let s0 = (tpl_start.max(0) as usize).min(n.saturating_sub(4));
        let tlen = (tpl_len.max(4) as usize).min(n.saturating_sub(s0));
        let mut tpl = x[s0..s0 + tlen].to_vec();
        let t_mean = tpl.iter().sum::<f64>() / (tpl.len().max(1) as f64);
        for v in &mut tpl {
            *v -= t_mean;
        }
        let x_mean = x.iter().sum::<f64>() / (n as f64);
        let x_ac: Vec<f64> = x.iter().map(|&v| v - x_mean).collect();
        let (lags, r_xy) = xcorr(&x_ac, &tpl);
        let mut xc_t = Vec::new();
        let mut xc_r = Vec::new();
        for (l, r) in lags.into_iter().zip(r_xy) {
            if l >= 0 {
                xc_t.push((l as f64) * dt);
                xc_r.push(r);
            }
        }
        let tau = tau_sec.max(0.1);
        let c_hat: Vec<f64> = x.iter().zip(&d_sg).map(|(&xi, &di)| xi + tau * di).collect();
        let summary = format!(
            "Rust Konvolusi: MA={m}, Gauss={sig:.1}, SG=({w_sg},{p_sg})\nOnsets detected: {} | Max c_hat={:.2}",
            onsets.len(),
            c_hat.iter().copied().fold(f64::NEG_INFINITY, f64::max)
        );

        let mut rust = self.as_mut().rust_mut();
        rust.b2_time = to_qlist(&t);
        rust.b2_raw = to_qlist(&x);
        rust.b2_ma = to_qlist(&y_ma);
        rust.b2_gauss = to_qlist(&y_g);
        rust.b2_sg = to_qlist(&y_sg);
        rust.b2_onset_x = to_qlist(&ox);
        rust.b2_onset_y = to_qlist(&oy);
        rust.b2_fk = to_qlist(&fk);
        rust.b2_hma = to_qlist(&to_db(&hma_c));
        rust.b2_hg = to_qlist(&to_db(&hg_c));
        rust.b2_hsg = to_qlist(&to_db(&hsg_c));
        rust.b2_dcd = to_qlist(&d_cd);
        rust.b2_dsg = to_qlist(&d_sg);
        rust.b2_mad_thresh = 0.0;
        rust.b2_xcorr_t = to_qlist(&xc_t);
        rust.b2_xcorr_r = to_qlist(&xc_r);
        rust.b2_chat = to_qlist(&c_hat);
        rust.b2_summary = QString::from(summary.as_str());
    }

    #[allow(clippy::too_many_arguments)]
    pub fn run_bab3(
        mut self: Pin<&mut Self>,
        ch: i32,
        nfft_choice: i32,
        win_name: &QString,
        detrend_mean: bool,
        goertzel_k: f64,
        welch_nperseg: i32,
        welch_overlap_pct: i32,
        stft_nperseg: i32,
        stft_overlap_pct: i32,
        use_cleaned: bool,
    ) {
        let rec = match if use_cleaned {
            self.as_ref().clean_rec.as_ref().or(self.as_ref().raw_rec.as_ref())
        } else {
            self.as_ref().raw_rec.as_ref()
        } {
            Some(r) if !r.columns.is_empty() => r.clone(),
            _ => return,
        };
        let n_samples = rec.time.len();
        let fs = if rec.fs > 0.0 { rec.fs } else { 1.0 };
        let c_sel = (ch.max(0) as usize).min(rec.columns.len() - 1);
        let x = &rec.columns[c_sel];
        let wname = win_name.to_string();
        let w = window(&wname, n_samples).unwrap_or_else(|_| vec![1.0; n_samples]);
        let w_sum = w.iter().sum::<f64>().max(1e-12);
        let nfft = if nfft_choice <= 0 {
            n_samples.max(1).next_power_of_two()
        } else {
            nfft_choice as usize
        };

        let compute_fft = |col: &[f64]| -> (Vec<f64>, Vec<f64>, Vec<f64>) {
            let mean = if detrend_mean {
                col.iter().sum::<f64>() / (col.len().max(1) as f64)
            } else {
                0.0
            };
            let xw: Vec<Complex> = col
                .iter()
                .zip(&w)
                .map(|(&v, &wi)| Complex::from((v - mean) * wi))
                .collect();
            let sp = fft(&xw, Some(nfft)).unwrap_or_default();
            let half = nfft / 2 + 1;
            let freqs: Vec<f64> = (0..half).map(|k| (k as f64) * fs / (nfft as f64)).collect();
            let mut mags = Vec::with_capacity(half);
            let mut mdb = Vec::with_capacity(half);
            let end = if nfft % 2 == 0 { half - 1 } else { half };
            for (k, c) in sp.iter().take(half).enumerate() {
                let mut m = c.abs() / w_sum;
                if k >= 1 && k < end && half > 2 {
                    m *= 2.0;
                }
                mags.push(m);
                mdb.push(20.0 * m.max(1e-12).log10());
            }
            (freqs, mags, mdb)
        };

        let (freqs, mags, db1) = compute_fft(x);
        let mut other_dbs = Vec::new();
        let mut other_lbls = Vec::new();
        for (idx, col) in rec.columns.iter().enumerate() {
            if idx != c_sel && other_dbs.len() < 2 {
                let (_, _, db) = compute_fft(col);
                other_dbs.push(db);
                other_lbls.push(rec.channels[idx].clone());
            }
        }
        let k_g = goertzel_k.clamp(0.0, (n_samples / 2).max(1) as f64);
        let mean_x = if detrend_mean {
            x.iter().sum::<f64>() / (n_samples as f64)
        } else {
            0.0
        };
        let x_g: Vec<f64> = x.iter().zip(&w).map(|(&v, &wi)| (v - mean_x) * wi).collect();
        let g_val = goertzel(&x_g, k_g);

        let (fp, pp) = periodogram(x, fs, &wname).unwrap_or_default();
        let nper = (welch_nperseg.max(8) as usize).min(n_samples);
        let nov = ((nper as f64) * (welch_overlap_pct.clamp(0, 90) as f64) / 100.0) as usize;
        let (_, pw) = welch(x, fs, nper, Some(nov.min(nper - 1)), &wname).unwrap_or_default();
        let pp_db: Vec<f64> = pp.iter().map(|&v| 10.0 * v.max(1e-12).log10()).collect();
        let pw_db: Vec<f64> = pw.iter().map(|&v| 10.0 * v.max(1e-12).log10()).collect();

        let s_nper = (stft_nperseg.max(8) as usize).min(n_samples);
        let s_nov = ((s_nper as f64) * (stft_overlap_pct.clamp(0, 90) as f64) / 100.0) as usize;
        let x_stft: Vec<f64> = x.iter().map(|&v| v - mean_x).collect();
        let (sf, st, s_mat) = stft(&x_stft, fs, &wname, s_nper, Some(s_nov.min(s_nper - 1))).unwrap_or_default();
        let s_rows = s_mat.len() as i32;
        let s_cols = s_mat.first().map(|r| r.len()).unwrap_or(0) as i32;
        let s_flat: Vec<f64> = s_mat
            .iter()
            .flat_map(|row| row.iter().map(|c| 20.0 * c.abs().max(1e-6).log10()))
            .collect();
        let keep_k = mags.len().min(32);
        let desc_bins: Vec<f64> = (0..keep_k).map(|k| k as f64).collect();
        let desc_mags: Vec<f64> = mags[..keep_k].to_vec();
        let summary = format!(
            "Native df: {:.5} Hz (N={n_samples})\nFFT NFFT={nfft} | Goertzel |X[{k_g:.1}]|={:.3}",
            fs / (n_samples.max(1) as f64),
            g_val.abs()
        );

        let mut rust = self.as_mut().rust_mut();
        rust.last_fft_freqs = freqs.clone();
        rust.last_fft_mags = mags;
        rust.last_fft_db = db1.clone();
        rust.b3_fft_f = to_qlist(&freqs);
        rust.b3_fft_db1 = to_qlist(&db1);
        rust.b3_fft_label1 = QString::from(rec.channels[c_sel].as_str());
        rust.b3_fft_db2 = to_qlist(other_dbs.first().map(Vec::as_slice).unwrap_or(&[]));
        rust.b3_fft_label2 = QString::from(other_lbls.first().map(String::as_str).unwrap_or(""));
        rust.b3_fft_db3 = to_qlist(other_dbs.get(1).map(Vec::as_slice).unwrap_or(&[]));
        rust.b3_fft_label3 = QString::from(other_lbls.get(1).map(String::as_str).unwrap_or(""));
        rust.b3_psd_f_per = to_qlist(&fp);
        rust.b3_psd_per = to_qlist(&pp_db);
        rust.b3_psd_wel = to_qlist(&pw_db);
        rust.b3_stft_rows = s_rows;
        rust.b3_stft_cols = s_cols;
        rust.b3_stft_flat = to_qlist(&s_flat);
        rust.b3_stft_tmin = *st.first().unwrap_or(&0.0);
        rust.b3_stft_tmax = *st.last().unwrap_or(&1.0);
        rust.b3_stft_fmax = *sf.last().unwrap_or(&0.5);
        rust.b3_desc_bins = to_qlist(&desc_bins);
        rust.b3_desc_mags = to_qlist(&desc_mags);
        rust.b3_summary = QString::from(summary.as_str());
    }

    pub fn export_fft_csv(mut self: Pin<&mut Self>, path: &QString) -> bool {
        let target = strip_file_url(&path.to_string());
        if self.as_ref().last_fft_freqs.is_empty() {
            return false;
        }
        let mut out = String::from("freq_hz,magnitude,magnitude_db\n");
        for ((&f, &m), &d) in self
            .as_ref()
            .last_fft_freqs
            .iter()
            .zip(&self.as_ref().last_fft_mags)
            .zip(&self.as_ref().last_fft_db)
        {
            out.push_str(&format!("{f:.8},{m:.8},{d:.6}\n"));
        }
        let ok = std::fs::write(&target, out).is_ok();
        if ok {
            self.as_mut()
                .set_status(QString::from(format!("Exported FFT CSV -> {target}").as_str()));
        }
        ok
    }

    #[allow(clippy::too_many_arguments)]
    pub fn process(
        self: Pin<&mut Self>,
        channel: i32,
        baseline: &QString,
        filter: &QString,
        size: i32,
        cutoff: f64,
        order: i32,
        sigma: f64,
        zero_phase: bool,
        spec_window: &QString,
    ) {
        let c2 = (cutoff + 0.25).min(0.98);
        self.run_bab4(
            channel,
            baseline,
            filter,
            size,
            cutoff,
            c2,
            order,
            sigma,
            zero_phase,
            spec_window,
            false,
        );
    }

    #[allow(clippy::too_many_arguments)]
    pub fn run_bab4(
        mut self: Pin<&mut Self>,
        ch: i32,
        baseline: &QString,
        filt: &QString,
        size: i32,
        cutoff1: f64,
        cutoff2: f64,
        order: i32,
        sigma: f64,
        zp: bool,
        win: &QString,
        use_cleaned: bool,
    ) {
        let (x, fs) = self.as_ref().active_signal(ch, use_cleaned);
        if x.is_empty() {
            return;
        }
        let dt = 1.0 / fs;
        let t0 = Instant::now();
        let time: Vec<f64> = (0..x.len()).map(|i| (i as f64) * dt).collect();
        let base = baseline_correct(&x, 10, &baseline.to_string()).unwrap_or_else(|_| x.clone());
        let nyq = 0.5 * fs;
        let fc1 = cutoff1.clamp(0.01, 0.95) * nyq;
        let fc2 = cutoff2.clamp(cutoff1 + 0.02, 0.98) * nyq;
        let k_odd = {
            let s = size.max(3) as usize;
            if s % 2 == 0 { s + 1 } else { s }
        };
        let fk = filt.to_string().trim().to_ascii_lowercase();
        let mut b = vec![1.0];
        let mut a = vec![1.0];
        let (y_causal, y_zp) = match fk.as_str() {
            "none" => (base.clone(), base.clone()),
            "moving_average" => {
                b = moving_average_kernel(size.max(1) as usize).unwrap_or_else(|_| vec![1.0]);
                (
                    lfilter(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                    filtfilt(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                )
            }
            "gaussian" => {
                b = gaussian_kernel(sigma.max(0.2), None).unwrap_or_else(|_| vec![1.0]);
                (
                    lfilter(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                    filtfilt(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                )
            }
            "savgol" => {
                let p = 2usize.min(k_odd - 1);
                b = savgol_coeffs(k_odd, p, 0, dt).unwrap_or_else(|_| vec![1.0]);
                (
                    lfilter(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                    filtfilt(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                )
            }
            "fir_lowpass" => {
                b = fir_design(k_odd, &[fc1], fs, "lowpass", "hamming").unwrap_or_else(|_| vec![1.0]);
                (
                    lfilter(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                    filtfilt(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                )
            }
            "fir_highpass" => {
                b = fir_design(k_odd, &[fc1], fs, "highpass", "hamming").unwrap_or_else(|_| vec![1.0]);
                (
                    lfilter(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                    filtfilt(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                )
            }
            "fir_bandpass" => {
                b = fir_design(k_odd, &[fc1, fc2], fs, "bandpass", "hamming").unwrap_or_else(|_| vec![1.0]);
                (
                    lfilter(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                    filtfilt(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                )
            }
            "fir_bandstop" => {
                b = fir_design(k_odd, &[fc1, fc2], fs, "bandstop", "hamming").unwrap_or_else(|_| vec![1.0]);
                (
                    lfilter(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                    filtfilt(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                )
            }
            "butter_lowpass" => {
                if let Ok((bc, ac)) = butter(order.clamp(1, 8) as usize, fc1, fs, "lowpass") {
                    b = bc;
                    a = ac;
                }
                (
                    lfilter(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                    filtfilt(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                )
            }
            "butter_highpass" => {
                if let Ok((bc, ac)) = butter(order.clamp(1, 8) as usize, fc1, fs, "highpass") {
                    b = bc;
                    a = ac;
                }
                (
                    lfilter(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                    filtfilt(&b, &a, &base).unwrap_or_else(|_| base.clone()),
                )
            }
            "median" => {
                let ym = median_filter(&base, k_odd).unwrap_or_else(|_| base.clone());
                (ym.clone(), ym)
            }
            "hampel" => {
                let yh = hampel(&base, k_odd, sigma.max(0.5)).unwrap_or_else(|_| base.clone());
                (yh.clone(), yh)
            }
            _ => (base.clone(), base.clone()),
        };
        let compute_ms = t0.elapsed().as_secs_f64() * 1000.0;

        let (resp_f, h_vec) = freqz(&b, &a, 256, fs).unwrap_or_default();
        let resp_db_causal: Vec<f64> = h_vec
            .iter()
            .map(|c| 20.0 * c.abs().max(1e-12).log10())
            .collect();
        let resp_db_zp: Vec<f64> = h_vec
            .iter()
            .map(|c| 40.0 * c.abs().max(1e-12).log10())
            .collect();
        let mut gd = vec![0.0; resp_f.len()];
        if resp_f.len() > 2 {
            let d_omega = 2.0 * PI * (resp_f[1] - resp_f[0]) / fs;
            let mut prev = h_vec[0].im.atan2(h_vec[0].re);
            let mut unwrapped = vec![prev; h_vec.len()];
            for i in 1..h_vec.len() {
                let cur = h_vec[i].im.atan2(h_vec[i].re);
                let mut diff = cur - prev;
                while diff > PI {
                    diff -= 2.0 * PI;
                }
                while diff < -PI {
                    diff += 2.0 * PI;
                }
                unwrapped[i] = unwrapped[i - 1] + diff;
                prev = cur;
            }
            for i in 1..h_vec.len() {
                gd[i] = if h_vec[i].abs() > 1e-3 && d_omega > 0.0 {
                    -(unwrapped[i] - unwrapped[i - 1]) / d_omega
                } else {
                    f64::NAN
                };
            }
        }

        let wname = win.to_string();
        let (spec_f, spec_x) = magnitude_spectrum(&base, fs, &wname).unwrap_or_default();
        let (_, spec_y) = magnitude_spectrum(&y_zp, fs, &wname).unwrap_or_default();

        let f_zp = response_features(&y_zp, dt);
        let f_ca = response_features(&y_causal, dt);
        let f = if zp { &f_zp } else { &f_ca };
        let txt = format!(
            "peak                   {:11.4}\nt_peak                 {:11.4}\ncausal peak shift (s)  {:11.2}\nsteady_state           {:11.4}\narea                   {:11.4}\nmax_slope              {:11.4}\nmin_slope              {:11.4}\nrise_time_10_90        {:11.4}\nenergy                 {:11.4e}\nspectral_centroid_bin  {:11.4}\nfilter taps b / a      {:>4} / {:<4}\ncompute time (ms)      {:11.3}",
            f.peak,
            f.t_peak,
            f_ca.t_peak - f_zp.t_peak,
            f.steady_state,
            f.area,
            f.max_slope,
            f.min_slope,
            f.rise_time_10_90,
            f.energy,
            f.spectral_centroid_bin,
            b.len(),
            a.len(),
            compute_ms
        );

        let active_filt = if zp { y_zp } else { y_causal };
        let active_resp = if zp { resp_db_zp } else { resp_db_causal.clone() };
        let fname = self.as_ref().file_name().to_string();
        let mut rust = self.as_mut().rust_mut();
        rust.time_axis = to_qlist(&time);
        rust.raw_data = to_qlist(&base);
        rust.causal_data = to_qlist(&y_causal);
        rust.filt_data = to_qlist(&active_filt);
        rust.spec_f = to_qlist(&spec_f);
        rust.spec_x = to_qlist(&spec_x);
        rust.spec_y = to_qlist(&spec_y);
        rust.resp_f = to_qlist(&resp_f);
        rust.resp_db = to_qlist(&active_resp);
        rust.resp_db_causal = to_qlist(&resp_db_causal);
        rust.group_delay = to_qlist(&gd);
        rust.feature_text = QString::from(txt.as_str());
        rust.status = QString::from(format!("{fname} | filter {fk} | Rust (native)").as_str());
    }

    pub fn save_csv(mut self: Pin<&mut Self>, path: &QString) -> bool {
        let target = strip_file_url(&path.to_string());
        let n = self.as_ref().time_axis().len();
        if n == 0 {
            return false;
        }
        let mut out = String::from("time_s,baseline,filtered\n");
        for i in 0..n {
            if let (Some(t), Some(r), Some(f)) = (
                self.as_ref().time_axis().get(i),
                self.as_ref().raw_data().get(i),
                self.as_ref().filt_data().get(i),
            ) {
                out.push_str(&format!("{t},{r},{f}\n"));
            }
        }
        let ok = std::fs::write(&target, out).is_ok();
        if ok {
            self.as_mut()
                .set_status(QString::from(format!("Exported filtered CSV -> {target}").as_str()));
        }
        ok
    }

    pub fn run_bab5(
        mut self: Pin<&mut Self>,
        dataset_name: &QString,
        preproc: &QString,
        feature_type: &QString,
    ) {
        let ds = {
            let s = resolve_dataset_key(&dataset_name.to_string());
            if s.trim().is_empty() {
                self.as_ref().current_dataset().to_string()
            } else {
                s
            }
        };
        let pre_l = preproc.to_string().to_lowercase();
        let feat_l = feature_type.to_string().to_lowercase();
        let ds_dir = self.as_ref().sample_root.join(&ds);
        let mut rows_feat: Vec<Vec<f64>> = Vec::new();
        let mut targets: Vec<String> = Vec::new();
        if let Ok(entries) = std::fs::read_dir(&ds_dir) {
            let mut paths: Vec<PathBuf> = entries
                .flatten()
                .map(|e| e.path())
                .filter(|p| p.extension().and_then(|s| s.to_str()).map(|s| s.eq_ignore_ascii_case("csv")) == Some(true))
                .collect();
            paths.sort();
            for p in paths {
                if let Ok(rec) = io::load_unified_csv(&p.to_string_lossy()) {
                    let mut f_vec = Vec::new();
                    for col in &rec.columns {
                        let smooth = if (pre_l == "savgol" || pre_l.contains("savitzky")) && col.len() >= 11 {
                            savgol_filter(col, 11, 2, 0, 1.0).unwrap_or_else(|_| col.clone())
                        } else {
                            col.clone()
                        };
                        if feat_l == "dft_16" || feat_l.contains("dft") {
                            let mags = rust_projects::p2_fourier_features(&smooth, 64, 16).unwrap_or_default();
                            f_vec.extend(mags);
                        } else {
                            let rf = response_features(&smooth, 1.0 / rec.fs.max(1e-6));
                            f_vec.extend([rf.peak, rf.area, rf.max_slope, rf.steady_state, rf.energy]);
                        }
                    }
                    rows_feat.push(f_vec);
                    targets.push(rec.label);
                }
            }
        }
        let n_rec = rows_feat.len();
        let d_feat = rows_feat.first().map(|r| r.len()).unwrap_or(0);
        let flat: Vec<f64> = rows_feat.iter().flat_map(|r| r.iter().copied()).collect();
        let (px, py) = if n_rec >= 2 && d_feat > 0 {
            let proj = rust_ml::pca_2d(&flat, n_rec, d_feat).unwrap_or_default();
            let xs: Vec<f64> = (0..n_rec).map(|i| proj[i * 2]).collect();
            let ys: Vec<f64> = (0..n_rec).map(|i| proj[i * 2 + 1]).collect();
            (xs, ys)
        } else {
            (Vec::new(), Vec::new())
        };
        let mut uniq_cls: Vec<String> = targets.clone();
        uniq_cls.sort();
        uniq_cls.dedup();
        let y_int: Vec<i64> = targets
            .iter()
            .map(|t| uniq_cls.iter().position(|c| c == t).unwrap_or(0) as i64)
            .collect();
        let n_cls = uniq_cls.len();
        let mut cm_k_mat = vec![0.0_f64; n_cls * n_cls];
        let mut cm_l_mat = vec![0.0_f64; n_cls * n_cls];
        let (acc_k, acc_l) = if n_rec >= 6 && n_cls >= 2 && d_feat > 0 {
            let mut corr_k = 0usize;
            let mut corr_l = 0usize;
            for i in 0..n_rec {
                let mut tr_x = Vec::with_capacity((n_rec - 1) * d_feat);
                let mut tr_y = Vec::with_capacity(n_rec - 1);
                for j in 0..n_rec {
                    if j != i {
                        tr_x.extend_from_slice(&rows_feat[j]);
                        tr_y.push(y_int[j]);
                    }
                }
                let t_idx = y_int[i].max(0) as usize;
                if let Ok(pk) = rust_ml::knn_predict(&tr_x, &tr_y, &rows_feat[i], n_rec - 1, 1, d_feat, 3) {
                    if pk[0] == y_int[i] { corr_k += 1; }
                    let p_idx = pk[0].max(0) as usize;
                    if t_idx < n_cls && p_idx < n_cls {
                        cm_k_mat[t_idx * n_cls + p_idx] += 1.0;
                    }
                }
                if let Ok(pl) = rust_ml::lda_predict(&tr_x, &tr_y, &rows_feat[i], n_rec - 1, 1, d_feat) {
                    if pl[0] == y_int[i] { corr_l += 1; }
                    let p_idx = pl[0].max(0) as usize;
                    if t_idx < n_cls && p_idx < n_cls {
                        cm_l_mat[t_idx * n_cls + p_idx] += 1.0;
                    }
                }
            }
            (100.0 * corr_k as f64 / n_rec as f64, 100.0 * corr_l as f64 / n_rec as f64)
        } else {
            (0.0, 0.0)
        };
        let summary = format!(
            "Rust Native PCA & LOO ML ({}, {}, {})\nSampel: {} | Kelas: {}\nLOO k-NN (k=3): {:.1}%\nLOO LDA       : {:.1}%",
            dataset_display_label(&ds),
            preproc.to_string(),
            feature_type.to_string(),
            n_rec,
            n_cls,
            acc_k,
            acc_l
        );
        let lbls = to_qstringlist(&targets);
        let cm_lbls = to_qstringlist(&uniq_cls);
        let mut rust = self.as_mut().rust_mut();
        rust.b5_pca_x = to_qlist(&px);
        rust.b5_pca_y = to_qlist(&py);
        rust.b5_pca_labels = lbls;
        rust.b5_bar_labels = to_qstringlist(["k-NN (k=3)", "LDA"]);
        rust.b5_bar_values = to_qlist(&[acc_k, acc_l]);
        rust.b5_summary = QString::from(summary.as_str());
        rust.b5_cm_labels = cm_lbls;
        rust.b5_cm_lda = to_qlist(&cm_l_mat);
        rust.b5_cm_knn = to_qlist(&cm_k_mat);
        rust.b5_cm_subtitle = QString::from(if n_cls >= 2 { "semua fold uji (LOO CV)" } else { "" });
        rust.last_feat_matrix = rows_feat;
        rust.last_feat_targets = targets;
    }

    pub fn export_features_csv(mut self: Pin<&mut Self>, path: &QString) -> bool {
        let target = strip_file_url(&path.to_string());
        if self.as_ref().last_feat_matrix.is_empty() {
            return false;
        }
        let n_cols = self.as_ref().last_feat_matrix[0].len();
        let mut out = (0..n_cols)
            .map(|i| format!("f_{i}"))
            .collect::<Vec<_>>()
            .join(",");
        out.push_str(",target\n");
        for (row, tgt) in self
            .as_ref()
            .last_feat_matrix
            .iter()
            .zip(&self.as_ref().last_feat_targets)
        {
            let vals: Vec<String> = row.iter().map(|v| format!("{v:.8}")).collect();
            out.push_str(&vals.join(","));
            out.push(',');
            out.push_str(tgt);
            out.push('\n');
        }
        let ok = std::fs::write(&target, out).is_ok();
        if ok {
            self.as_mut()
                .set_status(QString::from(format!("Exported feature CSV -> {target}").as_str()));
        }
        ok
    }

    pub fn run_project(mut self: Pin<&mut Self>, pid: &QString) {
        let p = pid.to_string().trim().to_ascii_uppercase();
        let sr = self.as_ref().sample_root.clone();
        let summary = format!(
            "Proyek {p} (Rust cxx-qt native preview via sample_data).\nGunakan python/gui/app.py dengan Engine='Rust (PyO3)' untuk evaluasi CV penuh pada 8 raw Datasets."
        );
        let mut ys1 = Vec::new();
        let mut ys2 = Vec::new();
        let mut xs = Vec::new();
        if let Some(sub) = match p.as_str() {
            "P1" => Some("beef"),
            "P2" => Some("pork"),
            "P3" => Some("explosives"),
            "P4" => Some("polymer"),
            "P5" => Some("ob"),
            "P6" => Some("calibration"),
            "P7" => Some("nh3_h2"),
            "P8" => Some("fruit"),
            _ => None,
        } {
            let dir = sr.join(sub);
            if let Ok(mut entries) = std::fs::read_dir(&dir) {
                if let Some(Ok(ent)) = entries.find(|r| {
                    r.as_ref().ok().and_then(|e| e.path().extension().map(|s| s == "csv")) == Some(true)
                }) {
                    if let Ok(rec) = io::load_unified_csv(&ent.path().to_string_lossy()) {
                        xs = rec.time.clone();
                        ys1 = rec.columns.first().cloned().unwrap_or_default();
                        ys2 = if p == "P3" {
                            rust_projects::first_order_compensate(&ys1, 6.0, 11, 2, 1.0)
                                .unwrap_or_else(|_| ys1.clone())
                        } else {
                            rust_projects::p1_filter_signal(&ys1, "savgol15")
                                .unwrap_or_else(|_| ys1.clone())
                        };
                    }
                }
            }
        }
        let mut rust = self.as_mut().rust_mut();
        rust.p_active_id = QString::from(p.as_str());
        rust.p_summary = QString::from(summary.as_str());
        rust.p_left_is_bar = false;
        rust.p_left_title = QString::from(format!("{p}: Native Rust Signal Preview").as_str());
        rust.p_left_x_label = QString::from("time (s)");
        rust.p_left_y_label = QString::from("signal");
        rust.p_left_label1 = QString::from("raw");
        rust.p_left_label2 = QString::from("processed (Rust)");
        rust.p_left_xs = to_qlist(&xs);
        rust.p_left_ys1 = to_qlist(&ys1);
        rust.p_left_ys2 = to_qlist(&ys2);
        rust.p_right_mode = QString::from("bar");
        rust.p_right_title = QString::from("Sample Preview Summary");
        rust.p_right_bar_labels = to_qstringlist(["Samples"]);
        rust.p_right_bar_values = to_qlist(&[xs.len() as f64]);
        rust.status = QString::from(format!("Proyek {p} dijalankan (Rust native)").as_str());
    }

    pub fn export_project_json(mut self: Pin<&mut Self>, path: &QString) -> bool {
        let target = strip_file_url(&path.to_string());
        let json = format!(
            "{{\n  \"project\": \"{}\",\n  \"summary\": {:?}\n}}\n",
            self.as_ref().p_active_id().to_string(),
            self.as_ref().p_summary().to_string()
        );
        let ok = std::fs::write(&target, json).is_ok();
        if ok {
            self.as_mut()
                .set_status(QString::from(format!("Exported project JSON -> {target}").as_str()));
        }
        ok
    }
}
