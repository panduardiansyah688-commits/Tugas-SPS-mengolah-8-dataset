"""Cross-language verification and end-to-end tests for Workbench & Chapter 7 Projects P1-P8."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
PYTHON_DIR = ROOT_DIR / "python"
DATASETS_DIR = ROOT_DIR.parent / "Datasets"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from enose_sps import loaders, projects, workbench  # noqa: E402

try:
    import enose_dsp  # noqa: E402
except ImportError:
    enose_dsp = None  # type: ignore[assignment]

requires_rust = pytest.mark.skipif(enose_dsp is None, reason="Ekstensi Rust enose_dsp belum dikompilasi (opsional)")


RNG = np.random.default_rng(101)


def _synth_signal(n: int = 240) -> np.ndarray:
    t = np.linspace(0.0, 20.0, n, endpoint=False)
    return (
        120.0
        + 18.0 * (1.0 - np.exp(-t / 6.0)) * np.exp(-t / 25.0)
        + 1.5 * np.sin(2.0 * np.pi * 0.25 * t)
        + 0.3 * RNG.standard_normal(n)
    )


# --- 1. Python vs Rust Numerical Parity on P1-P8 Primitives (Checklist 7.3) ---

@requires_rust
def test_p1_beef_primitives_python_vs_rust() -> None:
    seq = [1, 1, 2, 1, 2, 2, 2, 3, 3, 4]
    assert enose_dsp.first_sustained_transition(seq, 2, 3) == projects.first_sustained_transition(seq, 2, 3)
    assert enose_dsp.first_sustained_transition(seq, 4, 2) == projects.first_sustained_transition(seq, 4, 2)
    x = _synth_signal(200)
    for mode in ("raw", "ma15", "ma61", "savgol15", "butter_zp", "butter_causal", "med5_sg15", "med5_butter_zp"):
        got_rs = enose_dsp.p1_filter_signal(x.tolist(), mode)
        got_py = projects.p1_filter_signal(x, mode)
        np.testing.assert_allclose(got_rs, got_py, rtol=1e-5, atol=1e-8)


@requires_rust
def test_p2_pork_features_python_vs_rust() -> None:
    col = np.round(_synth_signal(60))
    np.testing.assert_allclose(enose_dsp.p2_time_features(col.tolist(), 2.0), projects.p2_time_features(col, 2.0), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.p2_fourier_features(col.tolist(), 64, 16), projects.p2_fourier_features(col, 64, 16), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.p2_integral_features(col.tolist(), 2.0), projects.p2_integral_features(col, 2.0), rtol=1e-5, atol=1e-8)


@requires_rust
def test_p3_explosives_compensation_python_vs_rust() -> None:
    t = np.arange(300, dtype=float)
    pulse = 100.0 + 150.0 * (1.0 - np.exp(-np.maximum(t - 5.0, 0.0) / 8.0)) * np.exp(-np.maximum(t - 5.0, 0.0) / 80.0)
    tau_py = projects.estimate_first_order_tau(pulse, 80.0)
    tau_rs = enose_dsp.estimate_first_order_tau(pulse.tolist(), 80.0)
    assert tau_py is not None and tau_rs == pytest.approx(tau_py)

    np.testing.assert_allclose(
        enose_dsp.first_order_compensate(pulse.tolist(), tau_py, 11, 2, 1.0),
        projects.first_order_compensate(pulse, tau_py, 11, 2, 1.0),
        rtol=1e-5,
        atol=1e-8,
    )
    np.testing.assert_allclose(
        enose_dsp.first_order_compensate_smooth(pulse.tolist(), tau_py, 15, 2, 1.0, 7),
        projects.first_order_compensate_smooth(pulse, tau_py, 15, 2, 1.0, 7),
        rtol=1e-5,
        atol=1e-8,
    )
    mat = np.column_stack([pulse, pulse * 0.7 + 12.0, pulse * 1.3 - 5.0])
    np.testing.assert_allclose(
        enose_dsp.p3_window_features_flat(mat[:30].ravel().tolist(), 30, 3, 30),
        projects.p3_window_features(mat, 30),
        rtol=1e-5,
        atol=1e-8,
    )
    np.testing.assert_allclose(
        enose_dsp.p3_early_features_flat(mat[:30].ravel().tolist(), 30, 3, 30),
        projects.p3_early_features(mat, 30),
        rtol=1e-5,
        atol=1e-8,
    )


@requires_rust
def test_p4_polymer_onset_and_xcorr_python_vs_rust() -> None:
    x = np.full(500, 90.0)
    for k in (50, 150, 260, 380):
        idx = np.arange(500, dtype=float)
        mask = idx >= k
        x[mask] += 12.0 * np.exp(-(idx[mask] - k) / 25.0)
    x += 0.05 * RNG.standard_normal(500)
    assert enose_dsp.detect_sg_onsets(x.tolist(), 9, 2, 30.0, 4.0, 50) == projects.detect_sg_onsets(x, 9, 2, 30.0, 4.0, 50)

    tpl = x[45:125] - np.mean(x[45:125])
    r_py = projects.local_normalized_xcorr(x, tpl)
    r_rs = enose_dsp.local_normalized_xcorr(x.tolist(), tpl.tolist())
    np.testing.assert_allclose(r_rs, r_py, rtol=1e-5, atol=1e-8)
    assert enose_dsp.detect_xcorr_peaks(r_py.tolist(), 0.35, 25, 55) == projects.detect_xcorr_peaks(r_py, 0.35, 25, 55)


@requires_rust
def test_p5_ob_thermal_features_python_vs_rust() -> None:
    mat = RNG.standard_normal((15, 30)) + 10.0
    f_raw_py, f_sg_py, f_dft_py = projects.p5_voltage_features(mat, win=5, poly=2, dv=0.2, k_keep=8)
    f_raw_rs, f_sg_rs, f_dft_rs = enose_dsp.p5_voltage_features_flat(mat.ravel().tolist(), 15, 30, 5, 2, 0.2, 8)
    np.testing.assert_allclose(f_raw_rs, f_raw_py, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(f_sg_rs, f_sg_py, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(f_dft_rs, f_dft_py, rtol=1e-5, atol=1e-8)
    for k_keep in (4, 8):
        f_raw_h_py, f_sg_h_py, f_dft_h_py = projects.p5_voltage_features(
            mat, win=5, poly=2, dv=0.2, k_keep=k_keep, dft_win="hann"
        )
        f_raw_h_rs, f_sg_h_rs, f_dft_h_rs = enose_dsp.p5_voltage_features_win_flat(
            mat.ravel().tolist(), 15, 30, 5, 2, 0.2, k_keep, "hann"
        )
        np.testing.assert_allclose(f_raw_h_rs, f_raw_h_py, rtol=1e-5, atol=1e-8)
        np.testing.assert_allclose(f_sg_h_rs, f_sg_h_py, rtol=1e-5, atol=1e-8)
        np.testing.assert_allclose(f_dft_h_rs, f_dft_h_py, rtol=1e-5, atol=1e-8)


@requires_rust
def test_p6_p7_p8_primitives_python_vs_rust() -> None:
    col = _synth_signal(240)
    col[70] = -5000.0
    col[140] = -5000.0
    np.testing.assert_allclose(enose_dsp.interpolate_bad_points(col.tolist(), -1000.0), projects.interpolate_bad_points(col, -1000.0), rtol=1e-5, atol=1e-8)
    for dmode in ("hampel", "median"):
        np.testing.assert_allclose(
            enose_dsp.p6_clean_and_extract_channel(col.tolist(), -1000.0, dmode, 9, 3.0, 11, 60),
            projects.p6_clean_and_extract_channel(col, -1000.0, dmode, 9, 3.0, 11, 60),
            rtol=1e-5,
            atol=1e-8,
        )

    lp_py, area_py = projects.p7_mixture_features_channel(col, 21, 2)
    lp_rs, area_rs = enose_dsp.p7_mixture_features_channel(col.tolist(), 21, 2)
    assert lp_rs == pytest.approx(lp_py, rel=1e-6, abs=1e-8)
    assert area_rs == pytest.approx(area_py, rel=1e-6, abs=1e-8)

    t_mos = np.array([0.0, 60.0, 120.0, 180.0, 86400.0, 86460.0, 86520.0, 172800.0, 172860.0])
    v_mos = np.array([10.0, 12.0, 14.0, 15.0, 22.0, 25.0, 27.0, 40.0, 42.0])
    targets = np.array([90.0, 43000.0, 86490.0, 172900.0])
    vp, sp, nsp = projects.segment_and_interp_mos(t_mos, v_mos, targets, 1800.0)
    vr, sr, nsr = enose_dsp.segment_and_interp_mos(t_mos.tolist(), v_mos.tolist(), targets.tolist(), 1800.0)
    assert nsr == nsp == 3
    np.testing.assert_allclose(vr, vp, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(sr, sp, rtol=1e-5, atol=1e-8)


@requires_rust
def test_zero_copy_and_ml_python_vs_rust() -> None:
    from sklearn.decomposition import PCA
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
    from sklearn.linear_model import Ridge
    from sklearn.metrics import silhouette_samples
    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    # Zero-copy NumPy ndarray inputs directly to PyO3 (no .tolist())
    x = np.ascontiguousarray(_synth_signal(256), dtype=np.float64)
    h = np.ascontiguousarray(workbench.dsp.gaussian_kernel(2.0), dtype=np.float64)
    np.testing.assert_allclose(enose_dsp.convolve(x, h, "same"), workbench.dsp.convolve(x, h, "same"), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.fft(x, 256), workbench.dsp.fft(x, 256), rtol=1e-5, atol=1e-8)

    # Pure Rust ML parity against scikit-learn
    rng = np.random.default_rng(123)
    X_tr = np.vstack([
        rng.normal(loc=0.0, scale=0.8, size=(30, 5)),
        rng.normal(loc=3.0, scale=0.8, size=(30, 5)),
    ])
    y_tr = np.array([0] * 30 + [1] * 30, dtype=np.int64)
    X_te = np.vstack([
        rng.normal(loc=0.0, scale=0.8, size=(12, 5)),
        rng.normal(loc=3.0, scale=0.8, size=(12, 5)),
    ])

    Z_py = PCA(n_components=2).fit_transform(StandardScaler().fit_transform(X_tr))
    Z_rs = enose_dsp.ml_pca_2d(X_tr)
    for col in range(2):
        # Allow global sign flip between SVD and Jacobi eigenvectors
        sign = -1.0 if np.dot(Z_py[:, col], Z_rs[:, col]) < 0 else 1.0
        np.testing.assert_allclose(Z_rs[:, col] * sign, Z_py[:, col], rtol=1e-4, atol=1e-5)

    knn_py = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5)).fit(X_tr, y_tr).predict(X_te)
    knn_rs = enose_dsp.ml_knn_predict(X_tr, y_tr, X_te, 5)
    np.testing.assert_array_equal(knn_rs, knn_py)

    lda_py = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis()).fit(X_tr, y_tr).predict(X_te)
    lda_rs = enose_dsp.ml_lda_predict(X_tr, y_tr, X_te)
    np.testing.assert_array_equal(lda_rs, lda_py)

    Y_reg = np.column_stack([2.0 * X_tr[:, 0] - 0.5 * X_tr[:, 1] + 4.0, X_tr[:, 2] * 3.0 - 1.0])
    ridge_py = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(X_tr, Y_reg).predict(X_te)
    ridge_rs = enose_dsp.ml_ridge_predict(X_tr, Y_reg, X_te, 1.0)
    np.testing.assert_allclose(ridge_rs, ridge_py, rtol=1e-5, atol=1e-6)

    X_sc = StandardScaler().fit_transform(X_tr)
    sil_py = float(np.mean(silhouette_samples(X_sc, y_tr)))
    sil_rs = float(enose_dsp.ml_binary_silhouette(X_sc, y_tr))
    assert sil_rs == pytest.approx(sil_py, rel=1e-6, abs=1e-8)


# --- 2. Workbench Tab 1-4 Engine Parity (Python vs Rust) ---

@requires_rust
def test_workbench_engines_python_vs_rust() -> None:
    sig = _synth_signal(220)
    X = np.column_stack([sig, sig * 0.8 + 5.0, sig * 1.1 - 3.0])
    rec = loaders.Recording("test", "synth", np.arange(220, dtype=float), X, ["C1", "C2", "C3"], 1.0, "ok")

    c_py, _ = workbench.clean_recording(rec, despike="median", smooth_mode="savgol", engine="python")
    c_rs, _ = workbench.clean_recording(rec, despike="median", smooth_mode="savgol", engine="rust")
    np.testing.assert_allclose(c_rs.X, c_py.X, rtol=1e-5, atol=1e-8)

    b2_py = workbench.run_bab2_convolution(sig, 1.0, engine="python")
    b2_rs = workbench.run_bab2_convolution(sig, 1.0, engine="rust")
    for k in ("y_ma", "y_gauss", "y_sg", "d_cd", "d_sg", "xcorr_r", "c_hat"):
        np.testing.assert_allclose(b2_rs[k], b2_py[k], rtol=1e-5, atol=1e-8)

    b3_py = workbench.run_bab3_spectral(X, rec.channels, 1.0, engine="python")
    b3_rs = workbench.run_bab3_spectral(X, rec.channels, 1.0, engine="rust")
    for k in ("mag_fft", "psd_per_db", "psd_wel_db", "stft_db"):
        np.testing.assert_allclose(b3_rs[k], b3_py[k], rtol=1e-4, atol=1e-5)

    for fk in ("moving_average", "gaussian", "savgol", "fir_lowpass", "fir_highpass", "fir_bandpass", "fir_bandstop", "butter_lowpass", "butter_highpass", "median", "hampel"):
        b4_py = workbench.run_bab4_filter(sig, 1.0, filt_kind=fk, engine="python")
        b4_rs = workbench.run_bab4_filter(sig, 1.0, filt_kind=fk, engine="rust")
        np.testing.assert_allclose(b4_rs["y_causal"], b4_py["y_causal"], rtol=1e-5, atol=1e-8)
        np.testing.assert_allclose(b4_rs["y_zp"], b4_py["y_zp"], rtol=1e-5, atol=1e-8)


# --- 3. End-to-End Chapter 7 P1-P8 Runs (Python & Rust Engines) ---

@pytest.mark.skipif(not DATASETS_DIR.is_dir(), reason="Raw Datasets folder not present")
@pytest.mark.parametrize("pid", ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8"])
def test_project_pipelines_python_and_rust(pid: str) -> None:
    if enose_dsp is None:
        res_py = projects.run_project(pid, DATASETS_DIR, engine="python")
        assert res_py["project"] == pid
        assert len(res_py["summary"]) > 40
        has_plot1 = "plot1" in res_py or "plot1_bar" in res_py or "plot1_scatter" in res_py
        has_plot2 = "plot2" in res_py or "plot2_bar" in res_py or "plot2_line" in res_py or "plot2_scatter" in res_py
        assert has_plot1 and has_plot2
        return

    res_rs = projects.run_project(pid, DATASETS_DIR, engine="rust")
    assert res_rs["project"] == pid
    assert len(res_rs["summary"]) > 40
    has_plot1 = "plot1" in res_rs or "plot1_bar" in res_rs or "plot1_scatter" in res_rs
    has_plot2 = "plot2" in res_rs or "plot2_bar" in res_rs or "plot2_line" in res_rs or "plot2_scatter" in res_rs
    assert has_plot1 and has_plot2

    if pid == "P6":
        # P6 has 413 * 39 channels; verify real-data Python vs Rust parity across representative Calibration records
        cal_recs = [r for r in loaders.load_calibration(DATASETS_DIR) if r.metadata["frac_lt_neg1000"] <= 0.01]
        for rec in (cal_recs[0], cal_recs[len(cal_recs) // 2], cal_recs[-1]):
            for c in range(0, rec.X.shape[1], 10):
                f_py = projects.p6_clean_and_extract_channel(rec.X[:, c], -1000.0, "hampel", 9, 3.0, 11, 60)
                f_rs = enose_dsp.p6_clean_and_extract_channel(rec.X[:, c].tolist(), -1000.0, "hampel", 9, 3.0, 11, 60)
                np.testing.assert_allclose(f_rs, f_py, rtol=1e-5, atol=1e-8)
        return

    res_py = projects.run_project(pid, DATASETS_DIR, engine="python")

    # Check plot numeric parity across Python and Rust engines
    for pkey in ("plot1", "plot2"):
        if pkey in res_py and pkey in res_rs:
            for s in ("ys1", "ys2", "ys3"):
                if res_py[pkey].get(s) and res_rs[pkey].get(s):
                    np.testing.assert_allclose(res_rs[pkey][s], res_py[pkey][s], rtol=1e-4, atol=1e-5)
    for bkey in ("plot1_bar", "plot2_bar"):
        if bkey in res_py and bkey in res_rs:
            np.testing.assert_allclose(res_rs[bkey]["values"], res_py[bkey]["values"], rtol=1e-4, atol=1e-5)


@pytest.mark.skipif(not DATASETS_DIR.is_dir(), reason="Raw Datasets folder not present")
def test_bab5_confusion_matrix_python_vs_rust() -> None:
    res_beef_py = workbench.run_bab5_integration(DATASETS_DIR, "beef", preproc="savgol", feature_type="time_5", engine="python")
    assert res_beef_py["cm_labels"] == ["1", "2", "3", "4"]
    assert len(res_beef_py["cm_values_lda"]) == 16
    assert len(res_beef_py["cm_values_knn"]) == 16
    assert sum(res_beef_py["cm_values_lda"]) == len(res_beef_py["targets"])
    assert sum(res_beef_py["cm_values_knn"]) == len(res_beef_py["targets"])

    res_exp_py = workbench.run_bab5_integration(DATASETS_DIR, "explosives", preproc="savgol", feature_type="dft_16", engine="python")
    assert len(res_exp_py["cm_labels"]) == 2
    assert len(res_exp_py["cm_values_lda"]) == 4
    assert sum(res_exp_py["cm_values_lda"]) > 0

    res_poly = workbench.run_bab5_integration(DATASETS_DIR, "polymer", preproc="savgol", feature_type="time_5", engine="python")
    assert len(res_poly["cm_labels"]) == 4
    assert sum(res_poly["cm_values_lda"]) == 47

    res_fruit = workbench.run_bab5_integration(DATASETS_DIR, "fruit", preproc="savgol", feature_type="time_5", engine="python")
    assert len(res_fruit["cm_labels"]) == 3
    assert len(res_fruit["cm_values_lda"]) == 9
    assert sum(res_fruit["cm_values_lda"]) == len(res_fruit["targets"])

    res_reg = workbench.run_bab5_integration(DATASETS_DIR, "nh3_h2", preproc="savgol", feature_type="time_5", engine="python")
    assert res_reg["cm_labels"] == []
    assert res_reg["cm_values_lda"] == []
    assert res_reg["cm_values_knn"] == []
    assert "regresi" in res_reg["cm_subtitle"].lower()

    if enose_dsp is not None:
        res_beef_rs = workbench.run_bab5_integration(DATASETS_DIR, "beef", preproc="savgol", feature_type="time_5", engine="rust")
        assert res_beef_rs["cm_labels"] == ["1", "2", "3", "4"]
        assert res_beef_rs["cm_values_lda"] == res_beef_py["cm_values_lda"]
        assert res_beef_rs["cm_values_knn"] == res_beef_py["cm_values_knn"]

        res_exp_rs = workbench.run_bab5_integration(DATASETS_DIR, "explosives", preproc="savgol", feature_type="dft_16", engine="rust")
        assert res_exp_rs["cm_values_lda"] == res_exp_py["cm_values_lda"]
        assert res_exp_rs["cm_values_knn"] == res_exp_py["cm_values_knn"]
