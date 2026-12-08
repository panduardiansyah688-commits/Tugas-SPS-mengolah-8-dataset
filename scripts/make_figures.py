"""Reproduce Chapter 1-5 analyses, figures, and Table 6.3 benchmark across all eight datasets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.decomposition import PCA
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.linear_model import Ridge
from sklearn.metrics import accuracy_score, mean_squared_error, r2_score, silhouette_samples
from sklearn.model_selection import LeaveOneGroupOut, LeaveOneOut, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT_DIR = Path(__file__).resolve().parents[1]
PYTHON_DIR = ROOT_DIR / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from enose_sps import backend, dsp, loaders  # noqa: E402
import enose_dsp  # noqa: E402


def _extract_5_features(X: np.ndarray, fs: float, n_base: int = 10) -> np.ndarray:
    """Five features per channel (Section 5.1): mean, max_delta, min_delta, area, max_slope."""
    dt = 1.0 / fs if fs > 0 else 1.0
    nb = max(1, min(n_base, X.shape[0]))
    feats = []
    for c in range(X.shape[1]):
        y = X[:, c]
        y0 = float(np.mean(y[:nb]))
        dy = y - y0
        area = float(np.sum(0.5 * (dy[:-1] + dy[1:]) * dt)) if len(dy) > 1 else float(dy[0] * dt)
        max_slope = float(np.max(np.gradient(dy, dt))) if len(dy) > 1 else 0.0
        feats.extend([float(np.mean(y)), float(np.max(dy)), float(np.min(dy)), area, max_slope])
    return np.asarray(feats, dtype=float)


def _extract_4_time_features(X: np.ndarray, fs: float) -> np.ndarray:
    """Four time features per channel (Section 3.6): peak, area, max_slope, steady_state."""
    dt = 1.0 / fs if fs > 0 else 1.0
    feats = []
    tail = max(1, X.shape[0] // 10)
    for c in range(X.shape[1]):
        y = X[:, c]
        peak = float(np.max(np.abs(y)))
        area = float(np.sum(0.5 * (y[:-1] + y[1:]) * dt)) if len(y) > 1 else float(y[0] * dt)
        slope = float(np.max(np.gradient(y, dt))) if len(y) > 1 else 0.0
        steady = float(np.mean(y[-tail:]))
        feats.extend([peak, area, slope, steady])
    return np.asarray(feats, dtype=float)


def _apply_colwise(X: np.ndarray, fn) -> np.ndarray:
    out = np.empty_like(X, dtype=float)
    for c in range(X.shape[1]):
        out[:, c] = fn(X[:, c])
    return out


def make_all(datasets_dir: str, out_dir: str) -> dict:
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    all_ds = loaders.load_all(datasets_dir)
    summary: dict = {"table_1_1": {}, "chapter_2": {}, "chapter_3": {}, "chapter_4": {}, "table_5_1": {}, "table_6_3": {}}

    # --- Table 1.1 & Figure 1.2 ---
    order_ds = ["beef", "pork", "nh3_h2", "explosives", "polymer", "ob", "calibration", "fruit"]
    titles_ds = {
        "beef": ("Beef cuts spoilage", "time (min)", 1.0 / 60.0),
        "pork": ("Pork adulteration", "sample", 1.0),
        "nh3_h2": ("NH3/H2 mixture", "sample", 1.0),
        "explosives": ("Mixed explosives", "time (s)", 1.0),
        "polymer": ("Polymer vapour array", "time (h)", 1.0 / 3600.0),
        "ob": ("Staircase thermal mod.", "heater voltage (V)", 1.0),
        "calibration": ("Calibration chemicals", "time (s)", 1.0),
        "fruit": ("Fruit/vegetable quality", "time (h)", 1.0 / 3600.0),
    }

    fig, axes = plt.subplots(2, 4, figsize=(15, 6.2), dpi=150)
    for ax, key in zip(axes.ravel(), order_ds):
        recs = all_ds[key]
        lens = [len(r.time) for r in recs]
        summary["table_1_1"][key] = {
            "recordings": len(recs),
            "channels": int(recs[0].X.shape[1]),
            "median_N": int(np.median(lens)),
            "fs_hz": float(recs[0].fs),
        }
        r0 = recs[3] if key == "explosives" else recs[0]
        title, xlabel, xscale = titles_ds[key]
        x_ax = r0.time if key == "ob" else (r0.time * xscale if key in ("beef", "polymer", "fruit") else np.arange(len(r0.time)))
        if key == "calibration":
            x_ax = r0.time
        if key == "explosives":
            x_ax = r0.time
        for c in range(min(6, r0.X.shape[1])):
            col = r0.X[:, c]
            mn, mx = col.min(), col.max()
            scaled = (col - mn) / (mx - mn) if mx > mn else np.zeros_like(col)
            ax.plot(x_ax, scaled, lw=0.9)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.set_xlabel(xlabel, fontsize=8)
        ax.set_ylabel("min-max scaled", fontsize=8)
        ax.tick_params(labelsize=8)
        ax.grid(alpha=0.25)
    fig.suptitle("One recording from each dataset (first six channels, scaled to [0, 1])", fontsize=11)
    fig.tight_layout()
    fig.savefig(out_path / "fig1_2_all_datasets.png")
    plt.close(fig)

    # --- Calibration < -1000 & sample-and-hold statistics (Chapter 1 & 3) ---
    cal_recs = all_ds["calibration"]
    cal_gt_1pct = [r.name for r in cal_recs if r.metadata["frac_lt_neg1000"] > 0.01]
    cal_valid = [r for r in cal_recs if r.metadata["frac_lt_neg1000"] <= 0.01]
    repeat_fracs = []
    for r in cal_valid[:60]:
        diffs = np.diff(r.X[:, 0])
        repeat_fracs.append(float((diffs == 0).mean()))
    summary["chapter_2"]["calibration_gt_1pct_lt_neg1000"] = len(cal_gt_1pct)
    summary["chapter_2"]["calibration_gt_1pct_files"] = cal_gt_1pct
    summary["chapter_3"]["calibration_sample_and_hold_repeat_frac"] = float(np.mean(repeat_fracs))

    # --- Figure 2.1: Beef Tenderloin smoothing ---
    tender = [r for r in all_ds["beef"] if "Tenderloin" in r.name][0]
    mq135 = tender.X[:, 0]
    t_min = tender.metadata["minutes"]
    h_ma15 = dsp.moving_average_kernel(15)
    h_ma61 = dsp.moving_average_kernel(61)
    h_g10 = dsp.gaussian_kernel(10.0)
    y_ma15 = dsp.convolve(dsp._odd_symmetric_pad(mq135, 7), h_ma15, mode="valid")
    y_ma61 = dsp.convolve(dsp._odd_symmetric_pad(mq135, 30), h_ma61, mode="valid")
    y_g10 = dsp.convolve(dsp._odd_symmetric_pad(mq135, len(h_g10) // 2), h_g10, mode="valid")
    snr_ma15 = float(10.0 * np.log10(np.var(y_ma15) / np.mean((mq135 - y_ma15) ** 2)))
    summary["chapter_2"]["beef_ma15_snr_db"] = snr_ma15

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.2), dpi=150)
    ax1.plot(t_min, mq135, color="#94a3b8", lw=0.8, label="raw MQ135")
    ax1.plot(t_min, y_ma15, lw=1.2, label="moving average M=15")
    ax1.plot(t_min, y_ma61, lw=1.3, label="moving average M=61")
    ax1.plot(t_min, y_g10, "--", lw=1.2, label="Gaussian sigma=10")
    ax1.set_title("Beef (tenderloin) spoilage: smoothing by convolution")
    ax1.set_xlabel("time (min)")
    ax1.set_ylabel("sensor output (a.u.)")
    ax1.legend(fontsize=8)
    ax1.grid(alpha=0.25)

    for lbl, h in [("MA M=15", h_ma15), ("MA M=61", h_ma61), ("Gaussian sigma=10", h_g10)]:
        f_k, H_k = dsp.freqz(h, np.array([1.0]), n=256, fs=1.0)
        ax2.plot(f_k, 20.0 * np.log10(np.maximum(np.abs(H_k), 1e-4)), label=lbl)
    ax2.set_title("Kernel spectra")
    ax2.set_xlabel("frequency (cycles/sample)")
    ax2.set_ylabel("|H| (dB)")
    ax2.set_ylim(-70, 3)
    ax2.legend(fontsize=8)
    ax2.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig2_1_beef_smoothing.png")
    plt.close(fig)

    # --- Figure 2.2 & 2.3: Polymer onset detection & xcorr ---
    poly = all_ds["polymer"][0]
    ida1 = poly.X[:, 0] / 1000.0  # kOhm
    t_h = poly.time / 3600.0
    h_cd = np.array([1.0, 0.0, -1.0]) / (2.0 * 30.0)
    d_cd = dsp.convolve(dsp._odd_symmetric_pad(poly.X[:, 0], 1), h_cd, mode="valid")
    d_sg = dsp.savgol_filter(poly.X[:, 0], 9, 2, deriv=1, delta=30.0)
    mad_d = float(np.median(np.abs(d_sg - np.median(d_sg))))
    thresh = 4.0 * 1.4826 * mad_d
    onsets = []
    i = 5
    while i < len(d_sg) - 5:
        if d_sg[i] > thresh:
            j = i
            while j > 1 and ida1[j - 1] <= ida1[j]:
                j -= 1
            onsets.append(j)
            i += 50
        else:
            i += 1
    summary["chapter_2"]["polymer_detected_onsets"] = len(onsets)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 5.5), dpi=150, sharex=True)
    ax1.plot(t_h, ida1, lw=0.9)
    ax1.plot(t_h[onsets], ida1[onsets], "o", mfc="none", mec="orangered", ms=5, label=f"detected onset ({len(onsets)})")
    ax1.set_title("Polymer sensor IDA1-S1: 31.7 h of repeated vapour exposures")
    ax1.set_ylabel("R (kOhm)")
    ax1.legend(fontsize=8)
    ax1.grid(alpha=0.25)
    ax2.plot(t_h, d_cd, color="#94a3b8", lw=0.8, label="central difference")
    ax2.plot(t_h, d_sg, lw=1.0, label="Savitzky-Golay deriv (9, 2)")
    ax2.axhline(thresh, color="orangered", ls="--", lw=1.0, label="threshold 4*MAD")
    ax2.set_xlabel("time (h)")
    ax2.set_ylabel("dR/dt (Ohm/s)")
    ax2.legend(fontsize=8)
    ax2.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig2_2_polymer_onset.png")
    plt.close(fig)

    # Fig 2.3 xcorr with one 40-min template (80 samples around cycle)
    start_tpl = onsets[-2] if len(onsets) >= 2 else 3000
    tpl = poly.X[start_tpl : min(len(poly.X), start_tpl + 80), 0] - np.mean(poly.X[start_tpl : min(len(poly.X), start_tpl + 80), 0])
    sig_ac = poly.X[:, 0] - np.mean(poly.X[:, 0])
    lags, r_xy = dsp.xcorr(sig_ac, tpl)
    mask_pos = lags >= 0
    fig, ax = plt.subplots(figsize=(10, 3.2), dpi=150)
    ax.plot(lags[mask_pos] * 30.0 / 3600.0, r_xy[mask_pos], lw=0.9)
    ax.set_title("Cross-correlation of IDA1-S1 with one 40-min exposure template")
    ax.set_xlabel("lag (h)")
    ax.set_ylabel("normalised r_xy")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig2_3_polymer_xcorr.png")
    plt.close(fig)

    # --- Figure 2.4: Inverse first-order compensation on Explosives MOX4 ---
    expl_pos = [r for r in all_ds["explosives"] if r.label == "Explosives"][0]
    mox4 = expl_pos.X[:, 3]
    tau = 6.0
    n_h = np.arange(36, dtype=float)
    h_1st = np.exp(-n_h / tau)
    h_1st /= h_1st.sum()
    dmox4 = dsp.savgol_filter(mox4, 11, 2, deriv=1, delta=1.0)
    c_hat = mox4 + tau * dmox4
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 3.8), dpi=150)
    ax1.plot(n_h, h_1st, lw=1.5)
    ax1.set_title("Sensor impulse response model h[n] (tau = 6 s)")
    ax1.set_xlabel("n (s)")
    ax1.set_ylabel("h[n]")
    ax1.grid(alpha=0.25)
    ax2.plot(expl_pos.time, mox4, lw=1.2, label="measured y = c * h")
    ax2.plot(expl_pos.time, c_hat, lw=1.2, label="compensated c_hat = y + tau dy/dt")
    ax2.set_title("Explosive sample, MOX4: inverse first-order filter")
    ax2.set_xlabel("time (s)")
    ax2.set_ylabel("response (counts)")
    ax2.legend(fontsize=8)
    ax2.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig2_4_explosives_inverse.png")
    plt.close(fig)

    # --- Figure 3.1: Pork coarse quantization & zero padding / window leakage ---
    pork0 = all_ds["pork"][0].X[:, 0]
    pork_ac = pork0 - np.mean(pork0)
    X64 = np.abs(dsp.fft(pork_ac, 64))[:33]
    X1024 = np.abs(dsp.fft(pork_ac, 1024))[:513]
    f64 = np.arange(33) / 64.0
    f1024 = np.arange(513) / 1024.0
    n_s = np.arange(60, dtype=float)
    two_tone = np.cos(2 * np.pi * 0.1033 * n_s) + 10 ** (-50 / 20) * np.cos(2 * np.pi * 0.31 * n_s)

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(13.5, 3.8), dpi=150)
    ax1.plot(n_s, pork0, lw=1.0)
    ax1.set_title("Pork S000, MQ2 (N = 60)")
    ax1.set_xlabel("n")
    ax1.grid(alpha=0.25)
    ax2.plot(f64[:17], X64[:17], "o", ms=3.5, label="NFFT=64")
    ax2.plot(f1024[:257], X1024[:257], lw=1.0, label="NFFT=1024 (zero-padded)")
    ax2.set_title("Zero padding")
    ax2.set_xlabel("normalised frequency f/fs")
    ax2.set_ylabel("|X[k]|")
    ax2.legend(fontsize=7)
    ax2.grid(alpha=0.25)
    for wn in ("rect", "hann", "blackman"):
        w_arr = dsp.window(wn, 60)
        sp = np.abs(dsp.fft(two_tone * w_arr, 1024))[:513]
        sp_db = 20.0 * np.log10(np.maximum(sp / np.max(sp), 1e-6))
        ax3.plot(np.arange(513) / 1024.0, sp_db, lw=1.0, label=wn)
    ax3.set_title("Window & leakage (N = 60, two tones)")
    ax3.set_xlabel("normalised frequency f/fs")
    ax3.set_ylabel("dB re max")
    ax3.set_ylim(-110, 5)
    ax3.legend(fontsize=8)
    ax3.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig3_1_pork_fft_leakage.png")
    plt.close(fig)

    # --- Figure 3.2: Calibration Welch PSD & sample-and-hold ---
    cal0 = cal_valid[0]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 3.8), dpi=150)
    for ch_idx, ch_lbl in [(0, "G01"), (5, "G06"), (20, "G21")]:
        fw, pw = dsp.welch(cal0.X[:300, ch_idx], fs=1.0, nperseg=128, noverlap=64, win="hann")
        ax1.semilogy(fw, pw, lw=1.1, label=ch_lbl)
    ax1.set_title("Welch PSD, first 300 s (baseline)")
    ax1.set_xlabel("frequency (Hz)")
    ax1.set_ylabel("PSD (units^2/Hz)")
    ax1.legend(fontsize=8)
    ax1.grid(alpha=0.25)
    ax2.step(np.arange(40), cal0.X[:40, 0], where="post", lw=1.2)
    ax2.set_title("Sample-and-hold trace (first 40 s of G01)")
    ax2.set_xlabel("sample (s)")
    ax2.set_ylabel("G01 raw")
    ax2.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig3_2_calibration_welch_hold.png")
    plt.close(fig)

    # --- Figure 3.3: Polymer STFT ---
    sf, st, S = dsp.stft(poly.X[:, 0] - np.mean(poly.X[:, 0]), fs=1.0 / 30.0, win="hann", nperseg=128, noverlap=112)
    fig, ax = plt.subplots(figsize=(10.5, 3.8), dpi=150)
    S_db = 20.0 * np.log10(np.maximum(np.abs(S), 1e-6))
    im = ax.pcolormesh(st / 3600.0, sf * 3600.0, S_db, shading="auto", cmap="Blues")
    ax.axhline(1.5, color="orangered", ls="--", lw=1.0, label="1.5 cycles/h (40 min cycle)")
    ax.set_ylim(0, 12)
    ax.set_title("STFT (128-sample Hann window, 87.5% overlap) of IDA1-S1")
    ax.set_xlabel("time (h)")
    ax.set_ylabel("frequency (cycles/h)")
    ax.legend(loc="lower left", fontsize=8)
    fig.colorbar(im, ax=ax, label="|S| (dB)")
    fig.tight_layout()
    fig.savefig(out_path / "fig3_3_polymer_stft.png")
    plt.close(fig)

    # --- Figure 3.4 & Explosives DFT vs Time Features (Table 5.1) ---
    expl_recs = all_ds["explosives"]
    y_expl = np.array([1 if r.label == "Explosives" else 0 for r in expl_recs])
    X_expl_time = np.vstack([
        _extract_4_time_features(
            _apply_colwise(dsp.baseline_correct(r.X, 10, "difference"), lambda col: dsp.savgol_filter(col, 11, 2)),
            r.fs,
        )
        for r in expl_recs
    ])
    skf5 = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    knn5 = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))
    lda = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())

    def _cv_acc(clf, X_feat, y_vec, cv):
        scores = []
        for tr, te in cv.split(X_feat, y_vec):
            clf.fit(X_feat[tr], y_vec[tr])
            scores.append(accuracy_score(y_vec[te], clf.predict(X_feat[te])) * 100.0)
        return float(np.mean(scores)), float(np.std(scores))

    acc_expl_time_knn, std_expl_time_knn = _cv_acc(knn5, X_expl_time, y_expl, skf5)
    acc_expl_time_lda, std_expl_time_lda = _cv_acc(lda, X_expl_time, y_expl, skf5)

    # Precompute 32 DFT magnitudes per channel on baseline-corrected signal
    dft_mags_32 = []
    for r in expl_recs:
        Xb = r.X - np.mean(r.X[:10], axis=0, keepdims=True)
        ch_specs = []
        for c in range(Xb.shape[1]):
            sp = np.abs(dsp.fft(Xb[:, c], nfft=512))[:32]
            ch_specs.append(sp)
        dft_mags_32.append(ch_specs)
    dft_mags_32_arr = np.asarray(dft_mags_32)  # (420, 6, 32)
    ks = [1, 2, 3, 4, 8, 12, 16, 24, 32]
    k_accs = []
    for K in ks:
        Xk = dft_mags_32_arr[:, :, :K].reshape(len(expl_recs), -1)
        m_acc, _ = _cv_acc(knn5, Xk, y_expl, skf5)
        k_accs.append(m_acc)
    summary["chapter_3"]["explosives_dft_k32_acc"] = k_accs[-1]
    summary["chapter_3"]["explosives_time_4feat_acc"] = acc_expl_time_knn

    fig, ax = plt.subplots(figsize=(7.5, 4.0), dpi=150)
    ax.plot(ks, k_accs, "o-", lw=1.5, label="first K DFT magnitudes / channel")
    ax.axhline(acc_expl_time_knn, color="orangered", ls="--", lw=1.3, label="4 time-domain features / channel")
    ax.set_title("Explosive vs. non-explosive, k-NN (k = 5)")
    ax.set_xlabel("K (DFT bins kept per channel)")
    ax.set_ylabel("5-fold accuracy (%)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig3_4_explosives_dft_features.png")
    plt.close(fig)

    # --- Figure 4.1: Filter magnitude & group delay ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.0), dpi=150)
    flt_defs = [
        ("Moving average (M=21)", dsp.moving_average_kernel(21), np.array([1.0])),
        ("FIR Hamming (41 taps)", dsp.fir_design(41, 0.05, fs=1.0, kind="lowpass", win="hamming"), np.array([1.0])),
        ("Butterworth IIR, order 2", *dsp.butter(2, 0.05, fs=1.0, kind="lowpass")),
        ("Butterworth IIR, order 6", *dsp.butter(6, 0.05, fs=1.0, kind="lowpass")),
    ]
    for lbl, b, a in flt_defs:
        f_z, H_z = dsp.freqz(b, a, n=512, fs=1.0)
        mag = np.abs(H_z)
        ax1.plot(f_z, 20.0 * np.log10(np.maximum(mag, 1e-5)), lw=1.2, label=lbl)
        omega = 2.0 * np.pi * f_z
        phase = np.unwrap(np.angle(H_z))
        gd = -np.gradient(phase, omega)
        mask_gd = (f_z <= 0.14) & (mag > 1e-2)
        ax2.plot(f_z[mask_gd], gd[mask_gd], lw=1.2, label=lbl)
    ax1.set_title("Magnitude response, fc = 0.05 Hz")
    ax1.set_xlabel("frequency (Hz, fs = 1 Hz)")
    ax1.set_ylabel("|H| (dB)")
    ax1.set_ylim(-85, 3)
    ax1.legend(fontsize=8)
    ax1.grid(alpha=0.25)
    ax2.set_title("Group delay")
    ax2.set_xlabel("frequency (Hz)")
    ax2.set_ylabel("group delay (samples)")
    ax2.legend(fontsize=8)
    ax2.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig4_1_filter_responses.png")
    plt.close(fig)

    # --- Figure 4.2: Phase shift causal vs filtfilt on Explosives MOX4 ---
    b_e, a_e = dsp.butter(4, 0.03, fs=1.0, kind="lowpass")
    y_causal = dsp.lfilter(b_e, a_e, mox4)
    y_zp = dsp.filtfilt(b_e, a_e, mox4)
    shift_s = int(np.argmax(y_causal) - np.argmax(y_zp))
    summary["chapter_4"]["explosives_causal_peak_shift_s"] = shift_s
    fig, ax = plt.subplots(figsize=(10, 3.6), dpi=150)
    ax.plot(expl_pos.time, mox4, color="#94a3b8", lw=0.9, label="raw MOX4")
    ax.plot(expl_pos.time, y_causal, lw=1.2, label="lfilter (causal, Butterworth 4, fc=0.03 Hz)")
    ax.plot(expl_pos.time, y_zp, lw=1.2, label="filtfilt (zero phase)")
    ax.set_title(f"Phase matters: causal filtering shifts peak by +{shift_s} s")
    ax.set_xlabel("time (s)")
    ax.set_ylabel("counts")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig4_2_phase_shift_explosives.png")
    plt.close(fig)

    # --- Figure 4.3: Impulsive dropout in Calibration G31 ---
    cal_g31_rec = [r for r in cal_recs if r.name == "20220419-siqingfunan-100ppm-1"][0]
    seg = cal_g31_rec.X[35:255, 30]
    t_seg = cal_g31_rec.time[35:255]
    y_seg_ma = dsp.convolve(dsp._odd_symmetric_pad(seg, 4), dsp.moving_average_kernel(9), mode="valid")
    y_seg_med = dsp.median_filter(seg, k=7)
    y_seg_ham = dsp.hampel(seg, k=9, nsigma=3.0)
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.5), dpi=150, sharey=True)
    for ax, y_s, ttl in zip(axes, [y_seg_ma, y_seg_med, y_seg_ham], ["Moving average M=9", "Median k=7", "Hampel k=9, 3 sigma"]):
        ax.plot(t_seg, seg, color="#cbd5e1", lw=0.8, label="raw")
        ax.plot(t_seg, y_s, lw=1.2, label=ttl)
        ax.set_title(ttl)
        ax.set_xlabel("time (s)")
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("G31 output")
    fig.suptitle("Calibration record 20220419-siqingfunan-100ppm-1, channel G31")
    fig.tight_layout()
    fig.savefig(out_path / "fig4_3_calibration_impulsive_dropout.png")
    plt.close(fig)

    # --- Figure 4.4: Beef MQ3 high-pass drift separation ---
    mq3 = tender.X[:, 5]
    b_hp, a_hp = dsp.butter(2, 1.0 / (6.0 * 3600.0), fs=1.0 / 60.0, kind="highpass")
    mq3_fast = dsp.filtfilt(b_hp, a_hp, mq3)
    mq3_slow = mq3 - mq3_fast
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 4.8), dpi=150, sharex=True)
    ax1.plot(t_min, mq3, lw=0.9, label="raw MQ3")
    ax1.plot(t_min, mq3_slow, lw=1.3, label="low-frequency component (drift + spoilage trend)")
    ax1.set_ylabel("a.u.")
    ax1.legend(fontsize=8)
    ax1.grid(alpha=0.25)
    ax2.plot(t_min, mq3_fast, color="#16a34a", lw=0.9)
    ax2.set_title("High-pass Butterworth (order 2, fc = 1/6 h), zero phase")
    ax2.set_xlabel("time (min)")
    ax2.set_ylabel("a.u.")
    ax2.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig4_4_beef_drift_highpass.png")
    plt.close(fig)

    # --- Table 5.1 & Chapter 5 Figures ---
    # 1) Pork (420 recordings, 7 classes)
    pork_recs = all_ds["pork"]
    y_pork = np.array([r.label for r in pork_recs])
    X_pork_raw = np.vstack([_extract_5_features(r.X, r.fs, n_base=5) for r in pork_recs])
    X_pork_sg = np.vstack([_extract_5_features(_apply_colwise(r.X, lambda c: dsp.savgol_filter(c, 11, 2)), r.fs, n_base=5) for r in pork_recs])
    pork_raw_knn = _cv_acc(knn5, X_pork_raw, y_pork, skf5)
    pork_sg_knn = _cv_acc(knn5, X_pork_sg, y_pork, skf5)
    pork_sg_lda = _cv_acc(lda, X_pork_sg, y_pork, skf5)
    summary["table_5_1"]["pork"] = {
        "raw_knn": pork_raw_knn,
        "sg_knn": pork_sg_knn,
        "sg_lda": pork_sg_lda,
    }

    # Fig 5.1 PCA Pork
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.3), dpi=150)
    for ax, Xp, ttl in [(ax1, X_pork_raw, "Raw features"), (ax2, X_pork_sg, "Savitzky-Golay filtered")]:
        Z = PCA(n_components=2).fit_transform(StandardScaler().fit_transform(Xp))
        for cls in sorted(set(y_pork)):
            m = y_pork == cls
            ax.scatter(Z[m, 0], Z[m, 1], s=10, alpha=0.75, label=cls)
        ax.set_title(ttl)
        ax.set_xlabel("PC1")
        ax.set_ylabel("PC2")
        ax.grid(alpha=0.2)
    ax2.legend(title="mixture", fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(out_path / "fig5_1_pork_pca.png")
    plt.close(fig)

    # 2) Explosives summary
    summary["table_5_1"]["explosives"] = {
        "sg_time_knn": (acc_expl_time_knn, std_expl_time_knn),
        "sg_time_lda": (acc_expl_time_lda, std_expl_time_lda),
        "dft_32_knn": k_accs[-1],
    }

    # 3) Calibration batch 1 CV + cross-batch + silhouette
    cal_b1 = [r for r in cal_valid if r.metadata["batch"] == "Dec2021"]
    cal_b2 = [r for r in cal_valid if r.metadata["batch"] == "Apr2022"]
    Xb1_raw = np.vstack([_extract_5_features(r.X, r.fs, n_base=60) for r in cal_b1])
    yb1 = np.array([r.label for r in cal_b1])
    Xb1_clean = np.vstack([
        _extract_5_features(_apply_colwise(r.X, lambda c: np.asarray(enose_dsp.savgol_filter(enose_dsp.hampel(c.tolist(), 9, 3.0), 11, 2, 0, 1.0))), r.fs, n_base=60)
        for r in cal_b1
    ])
    Xb2_clean = np.vstack([
        _extract_5_features(_apply_colwise(r.X, lambda c: np.asarray(enose_dsp.savgol_filter(enose_dsp.hampel(c.tolist(), 9, 3.0), 11, 2, 0, 1.0))), r.fs, n_base=60)
        for r in cal_b2
    ])
    yb2 = np.array([r.label for r in cal_b2])

    cal_b1_raw_knn = _cv_acc(knn5, Xb1_raw, yb1, skf5)
    cal_b1_clean_knn = _cv_acc(knn5, Xb1_clean, yb1, skf5)
    cal_b1_clean_lda = _cv_acc(lda, Xb1_clean, yb1, skf5)
    lda.fit(Xb1_clean, yb1)
    cal_cross_lda = float(accuracy_score(yb2, lda.predict(Xb2_clean)) * 100.0)
    summary["table_5_1"]["calibration"] = {
        "b1_raw_knn": cal_b1_raw_knn,
        "b1_hampel_sg_knn": cal_b1_clean_knn,
        "b1_hampel_sg_lda": cal_b1_clean_lda,
        "train_b1_test_b2_lda": cal_cross_lda,
    }

    # Fig 5.3 PCA + per-chemical batch silhouette
    X_all_cal = StandardScaler().fit_transform(np.vstack([Xb1_clean, Xb2_clean]))
    y_all_chem = np.concatenate([yb1, yb2])
    y_all_batch = np.array([0] * len(Xb1_clean) + [1] * len(Xb2_clean))
    sil_per_chem = {}
    for chem in sorted(set(y_all_chem)):
        m = y_all_chem == chem
        if len(set(y_all_batch[m])) == 2:
            sil_per_chem[chem] = float(np.mean(silhouette_samples(X_all_cal[m], y_all_batch[m])))
    summary["chapter_5_silhouettes"] = sil_per_chem

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.4), dpi=150)
    Z_cal = PCA(n_components=2).fit_transform(X_all_cal)
    chems_show = sorted(set(y_all_chem))[:8]
    for chem in chems_show:
        m1 = (y_all_chem == chem) & (y_all_batch == 0)
        m2 = (y_all_chem == chem) & (y_all_batch == 1)
        sc = ax1.scatter(Z_cal[m1, 0], Z_cal[m1, 1], s=14, marker="o", alpha=0.7, label=chem)
        ax1.scatter(Z_cal[m2, 0], Z_cal[m2, 1], s=18, marker="^", alpha=0.7, color=sc.get_facecolor()[0])
    ax1.set_xlim(-6, 8)
    ax1.set_ylim(-8, 8)
    ax1.set_title("Batch Dec-2021 (o) vs Apr-2022 (^)")
    ax1.set_xlabel("PC1")
    ax1.set_ylabel("PC2")
    ax1.legend(fontsize=7, ncol=2)
    ax1.grid(alpha=0.2)

    sorted_sils = sorted(sil_per_chem.items(), key=lambda kv: kv[1])
    ax2.barh([k for k, _ in sorted_sils], [v for _, v in sorted_sils])
    ax2.set_title("Drift per chemical (high = large drift)")
    ax2.set_xlabel("silhouette between batches")
    ax2.grid(alpha=0.25, axis="x")
    fig.tight_layout()
    fig.savefig(out_path / "fig5_3_calibration_drift_silhouette.png")
    plt.close(fig)

    # 4) Beef 4-class quality: random 5-fold vs leave-one-cut-out
    X_beef_list, y_beef_list, g_beef_list = [], [], []
    h_ma15_b = dsp.moving_average_kernel(15)
    for cut_idx, r in enumerate(all_ds["beef"]):
        Xs = _apply_colwise(r.X, lambda c: dsp.convolve(dsp._odd_symmetric_pad(c, 7), h_ma15_b, mode="valid"))
        X_beef_list.append(Xs)
        y_beef_list.append(r.metadata["quality_label"])
        g_beef_list.append(np.full(len(Xs), cut_idx))
    Xb = np.vstack(X_beef_list)
    yb = np.concatenate(y_beef_list)
    gb = np.concatenate(g_beef_list)
    beef_rand_knn = _cv_acc(knn5, Xb, yb, skf5)
    beef_rand_lda = _cv_acc(lda, Xb, yb, skf5)
    logo = LeaveOneGroupOut()
    loco_knn, loco_lda = [], []
    for tr, te in logo.split(Xb, yb, gb):
        knn5.fit(Xb[tr], yb[tr])
        loco_knn.append(accuracy_score(yb[te], knn5.predict(Xb[te])) * 100.0)
        lda.fit(Xb[tr], yb[tr])
        loco_lda.append(accuracy_score(yb[te], lda.predict(Xb[te])) * 100.0)
    summary["table_5_1"]["beef"] = {
        "random_knn": beef_rand_knn,
        "random_lda": beef_rand_lda,
        "loco_knn": (float(np.mean(loco_knn)), float(np.std(loco_knn))),
        "loco_lda": (float(np.mean(loco_lda)), float(np.std(loco_lda))),
    }

    # 5) NH3/H2 Ridge Regression (LOO)
    nh_recs = all_ds["nh3_h2"]
    X_nh = []
    Y_nh = []
    for r in nh_recs:
        Xs = _apply_colwise(r.X, lambda c: dsp.savgol_filter(c, 21, 2))
        feat = []
        for c in range(Xs.shape[1]):
            col = Xs[:, c]
            pk = float(np.max(np.abs(col)))
            area = float(np.sum(0.5 * (col[:-1] + col[1:])))
            feat.extend([np.log1p(pk), area])
        X_nh.append(feat)
        Y_nh.append([r.metadata["nh3_ppm"], r.metadata["h2_ppm"]])
    X_nh_arr = np.asarray(X_nh, dtype=float)
    Y_nh_arr = np.asarray(Y_nh, dtype=float)
    preds_nh = np.zeros_like(Y_nh_arr)
    loo = LeaveOneOut()
    reg = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    for tr, te in loo.split(X_nh_arr):
        reg.fit(X_nh_arr[tr], Y_nh_arr[tr])
        preds_nh[te] = reg.predict(X_nh_arr[te])
    r2_nh3 = float(r2_score(Y_nh_arr[:, 0], preds_nh[:, 0]))
    r2_h2 = float(r2_score(Y_nh_arr[:, 1], preds_nh[:, 1]))
    rmse_nh3 = float(np.sqrt(mean_squared_error(Y_nh_arr[:, 0], preds_nh[:, 0])))
    rmse_h2 = float(np.sqrt(mean_squared_error(Y_nh_arr[:, 1], preds_nh[:, 1])))
    summary["table_5_1"]["nh3_h2"] = {
        "r2_nh3": r2_nh3,
        "r2_h2": r2_h2,
        "rmse_nh3": rmse_nh3,
        "rmse_h2": rmse_h2,
    }

    fig, ax = plt.subplots(figsize=(5.5, 4.5), dpi=150)
    ax.scatter(Y_nh_arr[:, 0], preds_nh[:, 0], s=22, label=f"NH3 (R^2={r2_nh3:.3f}, RMSE={rmse_nh3:.1f})")
    ax.scatter(Y_nh_arr[:, 1], preds_nh[:, 1], s=22, marker="s", label=f"H2 (R^2={r2_h2:.3f}, RMSE={rmse_h2:.1f})")
    lim = max(Y_nh_arr.max(), preds_nh.max()) + 15
    ax.plot([0, lim], [0, lim], "k--", lw=0.9)
    ax.set_title("NH3/H2 mixtures: ridge regression, leave-one-out")
    ax.set_xlabel("true concentration (ppm)")
    ax.set_ylabel("predicted (ppm)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path / "fig5_2_nh3_h2_ridge.png")
    plt.close(fig)

    # --- Table 6.3 Benchmark: Python/NumPy vs Rust (PyO3) ---
    py_be = backend.get_backend("python")
    rs_be = backend.get_backend("rust")
    rng = np.random.default_rng(7)
    sig4096 = rng.standard_normal(4096)
    sig512 = rng.standard_normal(512)
    h101 = dsp.moving_average_kernel(101)
    b4, a4 = dsp.butter(4, 0.1, fs=1.0, kind="lowpass")

    def _bench(fn, n_iter: int = 20) -> float:
        fn()
        t0 = time.perf_counter()
        for _ in range(n_iter):
            fn()
        return ((time.perf_counter() - t0) / n_iter) * 1000.0

    ops = [
        ("Konvolusi, M = 101", lambda: py_be.convolve(sig4096, h101, "same"), lambda: rs_be.convolve(sig4096, h101, "same"), 20),
        ("FFT radix-2", lambda: py_be.fft(sig4096), lambda: rs_be.fft(sig4096), 20),
        ("DFT langsung O(N^2)", lambda: py_be.dft(sig512), lambda: rs_be.dft(sig512), 5),
        ("lfilter IIR orde 4", lambda: py_be.lfilter(b4, a4, sig4096), lambda: rs_be.lfilter(b4, a4, sig4096), 15),
        ("filtfilt IIR orde 4", lambda: py_be.filtfilt(b4, a4, sig4096), lambda: rs_be.filtfilt(b4, a4, sig4096), 10),
        ("Median, k = 9", lambda: py_be.median_filter(sig4096, 9), lambda: rs_be.median_filter(sig4096, 9), 5),
        ("Hampel, k = 9", lambda: py_be.hampel(sig4096, 9, 3.0), lambda: rs_be.hampel(sig4096, 9, 3.0), 5),
    ]
    for label_op, f_py, f_rs, iters in ops:
        t_py = _bench(f_py, iters)
        t_rs = _bench(f_rs, iters)
        summary["table_6_3"][label_op] = {
            "python_ms": t_py,
            "rust_ms": t_rs,
            "ratio_py_over_rust": t_py / t_rs if t_rs > 0 else 0.0,
        }

    with open(out_path / "results_summary.json", "w", encoding="utf-8") as fp:
        json.dump(summary, fp, indent=2)
    print(json.dumps(summary, indent=2))
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Reproduce SPS module figures and analysis")
    parser.add_argument("datasets_dir", help="Path to raw Datasets directory")
    parser.add_argument("out_dir", help="Output directory for figures and summary JSON")
    args = parser.parse_args()
    make_all(args.datasets_dir, args.out_dir)


if __name__ == "__main__":
    main()
