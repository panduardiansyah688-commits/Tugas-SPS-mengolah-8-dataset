"""Workbench backend logic powering Bab 1-6 interactive dashboard pages."""

from __future__ import annotations

import csv
import os
from pathlib import Path
import time
from typing import Any

import numpy as np
from sklearn.decomposition import PCA
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.linear_model import Ridge
from sklearn.metrics import accuracy_score, confusion_matrix, mean_squared_error, r2_score, silhouette_samples
from sklearn.model_selection import GroupKFold, LeaveOneGroupOut, LeaveOneOut, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import backend as backend_mod
from . import dsp, loaders


def _rust_mod(engine: str) -> Any | None:
    if engine.strip().lower().startswith("rust"):
        import enose_dsp

        return enose_dsp
    return None


def inspect_recording(rec: loaders.Recording, engine: str = "python") -> dict[str, Any]:
    """Inspect anomalies across all channels of a Recording (Bab 1)."""
    X = rec.X
    t = rec.time
    n_samples, n_ch = X.shape
    sat_mask = X < -1000.0
    sat_total = int(sat_mask.sum())
    sat_frac = float(sat_mask.mean()) if X.size > 0 else 0.0

    # Sample-and-hold consecutive exact repeats across channels
    if n_samples > 1:
        repeat_frac = float((np.diff(X, axis=0) == 0.0).mean())
        dt_arr = np.diff(t)
        pos_dt = dt_arr[dt_arr > 0]
        dt_min = float(np.min(dt_arr))
        dt_med = float(np.median(pos_dt)) if len(pos_dt) > 0 else 0.0
        dt_max = float(np.max(dt_arr))
        irregular = bool(len(pos_dt) > 0 and (np.max(pos_dt) - np.min(pos_dt)) > 1e-3 * max(1.0, dt_med))
    else:
        repeat_frac = 0.0
        dt_min = dt_med = dt_max = 0.0
        irregular = False

    # Count impulsive spikes using Hampel (k=9, 3 sigma)
    rust = _rust_mod(engine)

    spike_counts = []
    channel_rows = []
    for c in range(n_ch):
        col = X[:, c]
        if len(col) >= 5:
            cleaned = (
                np.asarray(rust.hampel(col.tolist(), 9, 3.0), dtype=float)
                if rust is not None
                else dsp.hampel(col, k=9, nsigma=3.0)
            )
            n_spikes = int(np.sum(np.abs(col - cleaned) > 1e-9))
        else:
            n_spikes = 0
        spike_counts.append(n_spikes)
        channel_rows.append(
            {
                "channel": rec.channels[c],
                "min": float(np.min(col)),
                "max": float(np.max(col)),
                "mean": float(np.mean(col)),
                "std": float(np.std(col)),
                "sat_count": int(sat_mask[:, c].sum()),
                "spike_count": n_spikes,
            }
        )

    return {
        "dataset": rec.dataset,
        "name": rec.name,
        "label": str(rec.label),
        "n_samples": n_samples,
        "n_channels": n_ch,
        "fs": float(rec.fs),
        "sat_count": sat_total,
        "sat_frac": sat_frac,
        "is_invalid_saturation": sat_frac > 0.01,
        "spike_count": int(sum(spike_counts)),
        "repeat_frac": repeat_frac,
        "dt_min": dt_min,
        "dt_median": dt_med,
        "dt_max": dt_max,
        "irregular": irregular,
        "channel_rows": channel_rows,
    }


def _interpolate_invalid(col: np.ndarray, bad_mask: np.ndarray) -> tuple[np.ndarray, int]:
    n_bad = int(bad_mask.sum())
    if n_bad == 0:
        return col.copy(), 0
    valid_idx = np.where(~bad_mask)[0]
    if len(valid_idx) == 0:
        return np.zeros_like(col), n_bad
    out = col.copy()
    bad_idx = np.where(bad_mask)[0]
    out[bad_idx] = np.interp(bad_idx, valid_idx, col[valid_idx])
    return out, n_bad


def clean_recording(
    rec: loaders.Recording,
    remove_sat: bool = True,
    sat_thresh: float = -1000.0,
    despike: str = "hampel",
    despike_k: int = 9,
    despike_nsigma: float = 3.0,
    baseline_mode: str = "none",
    n_base: int = 10,
    smooth_mode: str = "none",
    smooth_param: int = 11,
    resample_uniform: bool = False,
    engine: str = "python",
) -> tuple[loaders.Recording, dict[str, Any]]:
    """Clean all channels of a Recording and return (cleaned_recording, report)."""
    X = rec.X.astype(float).copy()
    t = rec.time.astype(float).copy()
    fs = float(rec.fs) if rec.fs > 0 else 1.0

    sat_mask = X < float(sat_thresh)
    sat_frac = float(sat_mask.mean()) if X.size > 0 else 0.0
    is_invalid = sat_frac > 0.01

    rust = _rust_mod(engine)

    k_odd = max(3, int(despike_k))
    if k_odd % 2 == 0:
        k_odd += 1
    sm_odd = max(3, int(smooth_param))
    if sm_odd % 2 == 0:
        sm_odd += 1

    # Optional uniform resampling (e.g., for irregular fruit/vegetable timestamps)
    resampled = False
    if resample_uniform and len(t) > 2 and (t[-1] - t[0]) > 0:
        t_uni = np.linspace(t[0], t[-1], len(t), dtype=float)
        X_uni = np.empty_like(X)
        for c in range(X.shape[1]):
            X_uni[:, c] = np.interp(t_uni, t, X[:, c])
        t = t_uni
        X = X_uni
        dt_uni = float(t[1] - t[0])
        fs = 1.0 / dt_uni if dt_uni > 0 else fs
        sat_mask = X < float(sat_thresh)
        resampled = True

    sat_fixed = 0
    spikes_fixed = 0
    for c in range(X.shape[1]):
        col = X[:, c]
        if remove_sat:
            col, n_rep = _interpolate_invalid(col, sat_mask[:, c])
            sat_fixed += n_rep

        dp = despike.strip().lower()
        if dp == "median" and len(col) >= 3:
            col_new = (
                np.asarray(rust.median_filter(col.tolist(), k_odd), dtype=float)
                if rust is not None
                else dsp.median_filter(col, k=k_odd)
            )
            spikes_fixed += int(np.sum(np.abs(col - col_new) > 1e-9))
            col = col_new
        elif dp == "hampel" and len(col) >= 3:
            col_new = (
                np.asarray(rust.hampel(col.tolist(), k_odd, float(despike_nsigma)), dtype=float)
                if rust is not None
                else dsp.hampel(col, k=k_odd, nsigma=float(despike_nsigma))
            )
            spikes_fixed += int(np.sum(np.abs(col - col_new) > 1e-9))
            col = col_new

        if baseline_mode != "none":
            col = (
                np.asarray(rust.baseline_correct(col.tolist(), int(n_base), baseline_mode), dtype=float)
                if rust is not None
                else dsp.baseline_correct(col, n_base=int(n_base), mode=baseline_mode)
            )

        sm = smooth_mode.strip().lower()
        if sm == "moving_average" and len(col) >= 3:
            pad = dsp._odd_symmetric_pad(col, (sm_odd - 1) // 2)
            if rust is not None:
                h = rust.moving_average_kernel(sm_odd)
                col = np.asarray(rust.convolve(pad.tolist(), h, "valid"), dtype=float)
            else:
                h = dsp.moving_average_kernel(sm_odd)
                col = dsp.convolve(pad, h, mode="valid")
        elif sm == "savgol" and len(col) >= 5:
            p = min(2, sm_odd - 1)
            col = (
                np.asarray(rust.savgol_filter(col.tolist(), sm_odd, p, 0, 1.0), dtype=float)
                if rust is not None
                else dsp.savgol_filter(col, sm_odd, p)
            )
        elif sm == "butter_lowpass" and len(col) >= 8:
            fc = 0.1 * (0.5 * fs)
            if rust is not None:
                b_r, a_r = rust.butter(4, fc, fs, "lowpass")
                col = np.asarray(rust.filtfilt(b_r, a_r, col.tolist()), dtype=float)
            else:
                b, a = dsp.butter(4, fc, fs=fs, kind="lowpass")
                col = dsp.filtfilt(b, a, col)
        X[:, c] = col

    # Compute overall SNR between original and cleaned signal (first channel + mean)
    mse = float(np.mean((rec.X - X) ** 2)) if not resampled and rec.X.shape == X.shape else 0.0
    var_x = float(np.var(X))
    snr_db = float(10.0 * np.log10(var_x / mse)) if mse > 1e-24 and var_x > 0 else float("inf")

    cleaned_rec = loaders.Recording(
        dataset=rec.dataset,
        name=rec.name,
        time=t,
        X=X,
        channels=list(rec.channels),
        fs=fs,
        label=rec.label,
        metadata={**rec.metadata, "cleaned": True, "is_invalid_saturation": is_invalid},
    )
    report = {
        "dataset": rec.dataset,
        "name": rec.name,
        "n_samples": int(X.shape[0]),
        "n_channels": int(X.shape[1]),
        "sat_frac": sat_frac,
        "is_invalid_saturation": is_invalid,
        "sat_points_fixed": sat_fixed,
        "spikes_fixed": spikes_fixed,
        "resampled_uniform": resampled,
        "snr_db": snr_db,
    }
    return cleaned_rec, report


def export_clean_dataset(
    recs: list[loaders.Recording],
    out_dir: str | os.PathLike[str],
    exclude_invalid: bool = True,
    **clean_kwargs: Any,
) -> dict[str, Any]:
    """Clean a list of Recordings, export unified CSVs + cleaning_report.csv."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    reports: list[dict[str, Any]] = []
    exported = 0
    skipped = 0

    for rec in recs:
        cleaned, rep = clean_recording(rec, **clean_kwargs)
        rep["exported"] = not (exclude_invalid and rep["is_invalid_saturation"])
        reports.append(rep)
        if not rep["exported"]:
            skipped += 1
            continue
        safe_lbl = str(cleaned.label).replace("/", "_").replace(" ", "_")
        loaders.save_unified_csv(cleaned, out_path / f"{cleaned.name}_{safe_lbl}.csv")
        exported += 1

    report_path = out_path / "cleaning_report.csv"
    if reports:
        keys = list(reports[0].keys())
        with open(report_path, "w", encoding="utf-8", newline="") as fp:
            writer = csv.DictWriter(fp, fieldnames=keys)
            writer.writeheader()
            writer.writerows(reports)

    return {
        "total": len(recs),
        "exported": exported,
        "skipped_invalid": skipped,
        "total_sat_points_fixed": sum(r["sat_points_fixed"] for r in reports),
        "total_spikes_fixed": sum(r["spikes_fixed"] for r in reports),
        "out_dir": str(out_path),
        "report_csv": str(report_path),
    }


def run_bab2_convolution(
    x: np.ndarray,
    fs: float,
    ma_m: int = 15,
    gauss_sigma: float = 4.0,
    sg_win: int = 11,
    sg_poly: int = 2,
    mad_mult: float = 4.0,
    tpl_start: int = 0,
    tpl_len: int = 40,
    tau_sec: float = 6.0,
    engine: str = "python",
) -> dict[str, Any]:
    """Compute all Bab 2 outputs: smoothing kernels, SG deriv & onsets, xcorr, 1st-order inverse."""
    x_arr = np.asarray(x, dtype=float)
    n = len(x_arr)
    fs_safe = float(fs) if fs > 0 else 1.0
    dt = 1.0 / fs_safe
    t = np.arange(n, dtype=float) * dt
    rust = _rust_mod(engine)

    m = max(1, min(int(ma_m), max(1, n - 1)))
    sig = max(0.3, float(gauss_sigma))
    w_sg = max(3, int(sg_win))
    if w_sg % 2 == 0:
        w_sg += 1
    w_sg = min(w_sg, n if n % 2 == 1 else max(3, n - 1))
    p_sg = max(0, min(int(sg_poly), w_sg - 1))
    h_cd = np.array([1.0, 0.0, -1.0]) / (2.0 * dt)

    if rust is not None:
        h_ma = np.asarray(rust.moving_average_kernel(m), dtype=float)
        pad_ma = dsp._odd_symmetric_pad(x_arr, (m - 1) // 2)
        y_ma = np.asarray(rust.convolve(pad_ma.tolist(), h_ma.tolist(), "same"), dtype=float)[
            (m - 1) // 2 : (m - 1) // 2 + n
        ]
        h_g = np.asarray(rust.gaussian_kernel(sig, None), dtype=float)
        rg = len(h_g) // 2
        y_g = np.asarray(rust.convolve(dsp._odd_symmetric_pad(x_arr, rg).tolist(), h_g.tolist(), "valid"), dtype=float)[:n]
        h_sg = np.asarray(rust.savgol_coeffs(w_sg, p_sg, 0, dt), dtype=float)
        y_sg = np.asarray(rust.savgol_filter(x_arr.tolist(), w_sg, p_sg, 0, dt), dtype=float)

        f_k_r, H_ma_r = rust.freqz(h_ma.tolist(), [1.0], 256, fs_safe)
        _, H_g_r = rust.freqz(h_g.tolist(), [1.0], 256, fs_safe)
        _, H_sg_r = rust.freqz(h_sg.tolist(), [1.0], 256, fs_safe)
        f_k = np.asarray(f_k_r, dtype=float)
        H_ma = np.asarray(H_ma_r, dtype=np.complex128)
        H_g = np.asarray(H_g_r, dtype=np.complex128)
        H_sg = np.asarray(H_sg_r, dtype=np.complex128)

        d_cd = np.asarray(rust.convolve(dsp._odd_symmetric_pad(x_arr, 1).tolist(), h_cd.tolist(), "valid"), dtype=float)[:n]
        d_sg = np.asarray(rust.savgol_filter(x_arr.tolist(), w_sg, max(1, p_sg), 1, dt), dtype=float)
    else:
        h_ma = dsp.moving_average_kernel(m)
        y_ma = dsp.convolve(dsp._odd_symmetric_pad(x_arr, (m - 1) // 2), h_ma, mode="same")[
            (m - 1) // 2 : (m - 1) // 2 + n
        ]
        h_g = dsp.gaussian_kernel(sig)
        rg = len(h_g) // 2
        y_g = dsp.convolve(dsp._odd_symmetric_pad(x_arr, rg), h_g, mode="valid")[:n]
        h_sg = dsp.savgol_coeffs(w_sg, p_sg, deriv=0, delta=dt)
        y_sg = dsp.savgol_filter(x_arr, w_sg, p_sg, deriv=0, delta=dt)

        f_k, H_ma = dsp.freqz(h_ma, np.array([1.0]), n=256, fs=fs_safe)
        _, H_g = dsp.freqz(h_g, np.array([1.0]), n=256, fs=fs_safe)
        _, H_sg = dsp.freqz(h_sg, np.array([1.0]), n=256, fs=fs_safe)

        d_cd = dsp.convolve(dsp._odd_symmetric_pad(x_arr, 1), h_cd, mode="valid")[:n]
        d_sg = dsp.savgol_filter(x_arr, w_sg, max(1, p_sg), deriv=1, delta=dt)

    h_ma_db = 20.0 * np.log10(np.maximum(np.abs(H_ma), 1e-5))
    h_g_db = 20.0 * np.log10(np.maximum(np.abs(H_g), 1e-5))
    h_sg_db = 20.0 * np.log10(np.maximum(np.abs(H_sg), 1e-5))

    def _snr(y_ref: np.ndarray) -> float:
        mse = float(np.mean((x_arr - y_ref) ** 2))
        v = float(np.var(y_ref))
        return float(10.0 * np.log10(v / mse)) if mse > 1e-24 and v > 0 else 99.9

    mad_d = float(np.median(np.abs(d_sg - np.median(d_sg))))
    thresh = float(mad_mult) * 1.4826 * mad_d
    onsets: list[int] = []
    min_gap = max(3, n // 50)
    idx = 2
    while idx < n - 2:
        if d_sg[idx] > thresh and thresh > 0:
            j = idx
            while j > 1 and x_arr[j - 1] <= x_arr[j]:
                j -= 1
            onsets.append(j)
            idx += min_gap
        else:
            idx += 1

    # Matched filter (xcorr)
    s0 = max(0, min(int(tpl_start), max(0, n - 4)))
    tlen = max(4, min(int(tpl_len), n - s0))
    tpl = x_arr[s0 : s0 + tlen] - float(np.mean(x_arr[s0 : s0 + tlen]))
    x_ac = x_arr - float(np.mean(x_arr))
    if rust is not None:
        lags_r, r_xy_r = rust.xcorr(x_ac.tolist(), tpl.tolist())
        lags = np.asarray(lags_r, dtype=int)
        r_xy = np.asarray(r_xy_r, dtype=float)
    else:
        lags, r_xy = dsp.xcorr(x_ac, tpl)
    mask_pos = lags >= 0
    lags_pos_t = lags[mask_pos] * dt
    r_pos = r_xy[mask_pos]

    # First-order inverse compensation: c_hat = y + tau * dy/dt
    tau = max(0.1, float(tau_sec))
    c_hat = x_arr + tau * d_sg

    return {
        "time": t,
        "raw": x_arr,
        "y_ma": y_ma,
        "y_gauss": y_g,
        "y_sg": y_sg,
        "snr_ma": _snr(y_ma),
        "snr_gauss": _snr(y_g),
        "snr_sg": _snr(y_sg),
        "freq_k": f_k,
        "h_ma_db": h_ma_db,
        "h_gauss_db": h_g_db,
        "h_sg_db": h_sg_db,
        "d_cd": d_cd,
        "d_sg": d_sg,
        "mad_thresh": thresh,
        "onset_indices": onsets,
        "xcorr_t": lags_pos_t,
        "xcorr_r": r_pos,
        "c_hat": c_hat,
    }


def run_bab3_spectral(
    X: np.ndarray,
    channels: list[str],
    fs: float,
    ch_idx: int = 0,
    nfft_choice: int = 0,
    win_name: str = "hann",
    detrend_mean: bool = True,
    goertzel_k: float = 2.0,
    welch_nperseg: int = 128,
    welch_overlap_pct: int = 50,
    stft_nperseg: int = 64,
    stft_overlap_pct: int = 75,
    engine: str = "python",
) -> dict[str, Any]:
    """Compute Bab 3 FFT, Goertzel, Periodogram vs Welch PSD, STFT spectrogram, and all-channel FFTs."""
    n_samples, n_ch = X.shape
    fs_safe = float(fs) if fs > 0 else 1.0
    c_idx = max(0, min(int(ch_idx), n_ch - 1))
    x = X[:, c_idx].astype(float)
    rust = _rust_mod(engine)

    nfft = 1 << (n_samples - 1).bit_length() if nfft_choice <= 0 else int(nfft_choice)
    w = (
        np.asarray(rust.window(win_name, n_samples), dtype=float)
        if rust is not None
        else dsp.window(win_name, n_samples)
    )
    w_sum = float(np.sum(w)) or 1.0

    def _fft_db(sig_col: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        xc = sig_col - float(np.mean(sig_col)) if detrend_mean else sig_col.copy()
        xw = xc * w
        spec = (
            np.asarray(rust.fft(xw.tolist(), nfft), dtype=np.complex128)
            if rust is not None
            else dsp.fft(xw, nfft=nfft)
        )
        half = nfft // 2 + 1
        freqs = np.arange(half, dtype=float) * (fs_safe / float(nfft))
        mag = np.abs(spec[:half]) / w_sum
        if half > 2:
            end = half - 1 if nfft % 2 == 0 else half
            mag[1:end] *= 2.0
        mag_db = 20.0 * np.log10(np.maximum(mag, 1e-12))
        return freqs, mag, mag_db

    freqs_fft, mag_fft, mag_db_fft = _fft_db(x)

    # Multi-channel FFT overview (up to first 6 channels)
    multi_mag_db: list[dict[str, Any]] = []
    for c in range(min(6, n_ch)):
        _, _, mdb = _fft_db(X[:, c].astype(float))
        multi_mag_db.append({"channel": channels[c], "mag_db": mdb})

    # Goertzel single bin
    k_g = max(0.0, min(float(goertzel_k), float(max(1, n_samples // 2))))
    x_g = (x - float(np.mean(x))) * w if detrend_mean else x * w
    g_val = complex(rust.goertzel(x_g.tolist(), k_g)) if rust is not None else dsp.goertzel(x_g, k_g)
    g_freq = k_g * fs_safe / float(n_samples)

    # Periodogram vs Welch PSD
    nper = max(8, min(int(welch_nperseg), n_samples))
    nov = int(nper * max(0, min(90, int(welch_overlap_pct))) / 100.0)
    nov = min(nov, nper - 1)
    if rust is not None:
        fp_r, pp_r = rust.periodogram(x.tolist(), fs_safe, win_name)
        fw_r, pw_r = rust.welch(x.tolist(), fs_safe, nper, nov, win_name)
        f_per, p_per = np.asarray(fp_r, dtype=float), np.asarray(pp_r, dtype=float)
        f_wel, p_wel = np.asarray(fw_r, dtype=float), np.asarray(pw_r, dtype=float)
    else:
        f_per, p_per = dsp.periodogram(x, fs=fs_safe, win=win_name)
        f_wel, p_wel = dsp.welch(x, fs=fs_safe, nperseg=nper, noverlap=nov, win=win_name)
    p_per_db = 10.0 * np.log10(np.maximum(p_per, 1e-12))
    p_wel_db = 10.0 * np.log10(np.maximum(p_wel, 1e-12))

    # STFT spectrogram
    s_nper = max(8, min(int(stft_nperseg), n_samples))
    s_nov = int(s_nper * max(0, min(90, int(stft_overlap_pct))) / 100.0)
    s_nov = min(s_nov, s_nper - 1)
    xc_stft = x - float(np.mean(x)) if detrend_mean else x
    if rust is not None:
        sf_r, st_r, S_r = rust.stft(xc_stft.tolist(), fs_safe, win_name, s_nper, s_nov)
        sf, st = np.asarray(sf_r, dtype=float), np.asarray(st_r, dtype=float)
        S = np.asarray(S_r, dtype=np.complex128)
    else:
        sf, st, S = dsp.stft(xc_stft, fs=fs_safe, win=win_name, nperseg=s_nper, noverlap=s_nov)
    S_db = 20.0 * np.log10(np.maximum(np.abs(S), 1e-6))

    # Dominant peak frequency
    if len(mag_fft) > 1:
        idx_dom = int(np.argmax(mag_fft[1:])) + 1
        dom_freq = float(freqs_fft[idx_dom])
    else:
        dom_freq = 0.0

    return {
        "df_native_hz": fs_safe / float(max(1, n_samples)),
        "df_fft_hz": fs_safe / float(nfft),
        "nfft": nfft,
        "dom_freq_hz": dom_freq,
        "freqs_fft": freqs_fft,
        "mag_fft": mag_fft,
        "mag_db_fft": mag_db_fft,
        "multi_mag_db": multi_mag_db,
        "goertzel": {
            "k": k_g,
            "freq_hz": g_freq,
            "re": float(g_val.real),
            "im": float(g_val.imag),
            "mag": float(abs(g_val)),
            "phase_deg": float(np.degrees(np.angle(g_val))),
        },
        "freqs_per": f_per,
        "psd_per_db": p_per_db,
        "freqs_wel": f_wel,
        "psd_wel_db": p_wel_db,
        "stft_f": sf,
        "stft_t": st,
        "stft_db": S_db,
    }


def run_bab4_filter(
    x: np.ndarray,
    fs: float,
    baseline_mode: str = "none",
    n_base: int = 10,
    filt_kind: str = "butter_lowpass",
    size: int = 21,
    cutoff_frac: float = 0.1,
    cutoff2_frac: float = 0.35,
    order: int = 4,
    sigma: float = 3.0,
    spec_win: str = "hann",
    engine: str = "python",
) -> dict[str, Any]:
    """Detailed Bab 4 filter comparison: causal vs zero-phase, magnitude, group delay, features."""
    x_arr = np.asarray(x, dtype=float)
    fs_safe = float(fs) if fs > 0 else 1.0
    dt = 1.0 / fs_safe
    t = np.arange(len(x_arr), dtype=float) * dt
    rust = _rust_mod(engine)
    nyq = 0.5 * fs_safe
    f1_frac = max(0.01, min(0.95, float(cutoff_frac)))
    f2_frac = max(f1_frac + 0.02, min(0.98, float(cutoff2_frac)))
    fc1 = f1_frac * nyq
    fc2 = f2_frac * nyq
    fk = filt_kind.strip().lower()
    k_odd = max(3, int(size))
    if k_odd % 2 == 0:
        k_odd += 1

    is_linear = fk not in ("none", "median", "hampel")
    b = np.array([1.0], dtype=float)
    a = np.array([1.0], dtype=float)

    t0 = time.perf_counter()
    base = (
        np.asarray(rust.baseline_correct(x_arr.tolist(), int(n_base), baseline_mode), dtype=float)
        if rust is not None
        else dsp.baseline_correct(x_arr, n_base=int(n_base), mode=baseline_mode)
    )

    def _lin_pair(b_c: np.ndarray, a_c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if rust is not None:
            yc = np.asarray(rust.lfilter(b_c.tolist(), a_c.tolist(), base.tolist()), dtype=float)
            yz = np.asarray(rust.filtfilt(b_c.tolist(), a_c.tolist(), base.tolist()), dtype=float)
            return yc, yz
        return dsp.lfilter(b_c, a_c, base), dsp.filtfilt(b_c, a_c, base)

    if fk == "none":
        y_causal = base.copy()
        y_zp = base.copy()
    elif fk == "moving_average":
        m = max(1, int(size))
        b = np.asarray(rust.moving_average_kernel(m), dtype=float) if rust is not None else dsp.moving_average_kernel(m)
        y_causal, y_zp = _lin_pair(b, a)
    elif fk == "gaussian":
        sig = max(0.2, float(sigma))
        b = np.asarray(rust.gaussian_kernel(sig, None), dtype=float) if rust is not None else dsp.gaussian_kernel(sig)
        y_causal, y_zp = _lin_pair(b, a)
    elif fk == "savgol":
        p = min(2, k_odd - 1)
        b = np.asarray(rust.savgol_coeffs(k_odd, p, 0, dt), dtype=float) if rust is not None else dsp.savgol_coeffs(k_odd, p, deriv=0, delta=dt)
        y_causal, y_zp = _lin_pair(b, a)
    elif fk == "fir_lowpass":
        b = np.asarray(rust.fir_design(k_odd, fc1, fs_safe, "lowpass", "hamming"), dtype=float) if rust is not None else dsp.fir_design(k_odd, fc1, fs=fs_safe, kind="lowpass", win="hamming")
        y_causal, y_zp = _lin_pair(b, a)
    elif fk == "fir_highpass":
        b = np.asarray(rust.fir_design(k_odd, fc1, fs_safe, "highpass", "hamming"), dtype=float) if rust is not None else dsp.fir_design(k_odd, fc1, fs=fs_safe, kind="highpass", win="hamming")
        y_causal, y_zp = _lin_pair(b, a)
    elif fk == "fir_bandpass":
        b = np.asarray(rust.fir_design(k_odd, [fc1, fc2], fs_safe, "bandpass", "hamming"), dtype=float) if rust is not None else dsp.fir_design(k_odd, (fc1, fc2), fs=fs_safe, kind="bandpass", win="hamming")
        y_causal, y_zp = _lin_pair(b, a)
    elif fk == "fir_bandstop":
        b = np.asarray(rust.fir_design(k_odd, [fc1, fc2], fs_safe, "bandstop", "hamming"), dtype=float) if rust is not None else dsp.fir_design(k_odd, (fc1, fc2), fs=fs_safe, kind="bandstop", win="hamming")
        y_causal, y_zp = _lin_pair(b, a)
    elif fk == "butter_lowpass":
        ord_n = max(1, min(8, int(order)))
        if rust is not None:
            br, ar = rust.butter(ord_n, fc1, fs_safe, "lowpass")
            b, a = np.asarray(br, dtype=float), np.asarray(ar, dtype=float)
        else:
            b, a = dsp.butter(ord_n, fc1, fs=fs_safe, kind="lowpass")
        y_causal, y_zp = _lin_pair(b, a)
    elif fk == "butter_highpass":
        ord_n = max(1, min(8, int(order)))
        if rust is not None:
            br, ar = rust.butter(ord_n, fc1, fs_safe, "highpass")
            b, a = np.asarray(br, dtype=float), np.asarray(ar, dtype=float)
        else:
            b, a = dsp.butter(ord_n, fc1, fs=fs_safe, kind="highpass")
        y_causal, y_zp = _lin_pair(b, a)
    elif fk == "median":
        y_zp = np.asarray(rust.median_filter(base.tolist(), k_odd), dtype=float) if rust is not None else dsp.median_filter(base, k=k_odd)
        y_causal = y_zp.copy()
    elif fk == "hampel":
        ns = max(0.5, float(sigma))
        y_zp = np.asarray(rust.hampel(base.tolist(), k_odd, ns), dtype=float) if rust is not None else dsp.hampel(base, k=k_odd, nsigma=ns)
        y_causal = y_zp.copy()
    else:
        raise ValueError(f"Unsupported filter kind: {filt_kind!r}")
    compute_ms = (time.perf_counter() - t0) * 1000.0

    if rust is not None:
        rf_r, hr_r = rust.freqz(b.tolist(), a.tolist(), 256, fs_safe)
        resp_f = np.asarray(rf_r, dtype=float)
        H = np.asarray(hr_r, dtype=np.complex128)
        sf_r, sb_r = rust.magnitude_spectrum(base.tolist(), fs_safe, spec_win)
        _, sy_r = rust.magnitude_spectrum(y_zp.tolist(), fs_safe, spec_win)
        spec_f = np.asarray(sf_r, dtype=float)
        spec_base = np.asarray(sb_r, dtype=float)
        spec_zp = np.asarray(sy_r, dtype=float)
        feats_zp = dict(rust.response_features(y_zp.tolist(), dt))
        feats_causal = dict(rust.response_features(y_causal.tolist(), dt))
    else:
        resp_f, H = dsp.freqz(b, a, n=256, fs=fs_safe)
        spec_f, spec_base = dsp.magnitude_spectrum(base, fs=fs_safe, win=spec_win)
        _, spec_zp = dsp.magnitude_spectrum(y_zp, fs=fs_safe, win=spec_win)
        feats_zp = dsp.response_features(y_zp, dt=dt)
        feats_causal = dsp.response_features(y_causal, dt=dt)

    mag = np.abs(H)
    resp_db_causal = 20.0 * np.log10(np.maximum(mag, 1e-12))
    resp_db_zp = 40.0 * np.log10(np.maximum(mag, 1e-12))
    omega = 2.0 * np.pi * resp_f / fs_safe
    phase = np.unwrap(np.angle(H))
    gd = -np.gradient(phase, omega) if len(omega) > 1 else np.zeros_like(omega)
    gd = np.where(mag > 1e-3, gd, np.nan)
    peak_shift_s = float(feats_causal["t_peak"] - feats_zp["t_peak"])

    mse = float(np.mean((base - y_zp) ** 2))
    var_y = float(np.var(y_zp))
    snr_db = float(10.0 * np.log10(var_y / mse)) if mse > 1e-24 and var_y > 0 else float("inf")

    return {
        "time": t,
        "base": base,
        "y_causal": y_causal,
        "y_zp": y_zp,
        "is_linear": is_linear,
        "resp_f": resp_f,
        "resp_db_causal": resp_db_causal,
        "resp_db_zp": resp_db_zp,
        "group_delay": gd,
        "spec_f": spec_f,
        "spec_base": spec_base,
        "spec_zp": spec_zp,
        "features_zp": feats_zp,
        "features_causal": feats_causal,
        "peak_shift_s": peak_shift_s,
        "snr_db": snr_db,
        "taps_b": len(b) if fk not in ("median", "hampel") else k_odd,
        "taps_a": len(a),
        "compute_ms": compute_ms,
    }


def _extract_5_features(X: np.ndarray, fs: float, n_base: int = 10) -> np.ndarray:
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


def _extract_dft_features(
    X: np.ndarray,
    n_bins: int = 16,
    n_base: int = 10,
    rust: Any | None = None,
) -> np.ndarray:
    nb = max(1, min(n_base, X.shape[0]))
    feats = []
    nfft = max(64, 1 << (X.shape[0] - 1).bit_length())
    keep = min(n_bins, nfft // 2 + 1)
    for c in range(X.shape[1]):
        y = X[:, c] - float(np.mean(X[:nb, c]))
        sp = (
            np.abs(np.asarray(rust.fft(np.ascontiguousarray(y, dtype=np.complex128), nfft), dtype=np.complex128))[:keep]
            if rust is not None
            else np.abs(dsp.fft(y, nfft=nfft))[:keep]
        )
        feats.append(sp)
    return np.concatenate(feats)


def _cv_eval_with_cm(
    X: np.ndarray,
    y_raw: np.ndarray,
    splits: list[tuple[np.ndarray, np.ndarray]],
    rust: Any = None,
    k: int = 5,
) -> tuple[list[float], list[float], list[str], list[int], list[int]]:
    """Evaluate k-NN & LDA across CV splits and build out-of-fold confusion matrices."""
    classes, y_idx = np.unique(y_raw, return_inverse=True)
    y_idx = y_idx.astype(np.int64)
    cm_labels = [str(c) for c in classes]
    idx_labels = list(range(len(classes)))
    acc_k: list[float] = []
    acc_l: list[float] = []
    oof_true: list[np.ndarray] = []
    oof_k: list[np.ndarray] = []
    oof_l: list[np.ndarray] = []
    knn = None if rust is not None else make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=k))
    lda = None if rust is not None else make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
    for tr, te in splits:
        if rust is not None:
            pk = np.asarray(rust.ml_knn_predict(X[tr], y_idx[tr], X[te], k), dtype=np.int64)
            pl = np.asarray(rust.ml_lda_predict(X[tr], y_idx[tr], X[te]), dtype=np.int64)
        else:
            pk = np.asarray(knn.fit(X[tr], y_idx[tr]).predict(X[te]), dtype=np.int64)
            pl = np.asarray(lda.fit(X[tr], y_idx[tr]).predict(X[te]), dtype=np.int64)
        yt = y_idx[te]
        acc_k.append(float(accuracy_score(yt, pk) * 100.0))
        acc_l.append(float(accuracy_score(yt, pl) * 100.0))
        oof_true.append(yt)
        oof_k.append(pk)
        oof_l.append(pl)
    y_true_all = np.concatenate(oof_true)
    cm_lda = confusion_matrix(y_true_all, np.concatenate(oof_l), labels=idx_labels).astype(int).ravel().tolist()
    cm_knn = confusion_matrix(y_true_all, np.concatenate(oof_k), labels=idx_labels).astype(int).ravel().tolist()
    return acc_k, acc_l, cm_labels, cm_lda, cm_knn


def run_bab5_integration(
    datasets_root: str | os.PathLike[str],
    dataset_name: str,
    preproc: str = "savgol",
    feature_type: str = "time_5",
    engine: str = "python",
) -> dict[str, Any]:
    """Run Bab 5 PCA + CV classification/regression + drift silhouette for selected dataset."""
    ds = dataset_name.strip().lower()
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
    if ds not in loader_map:
        raise ValueError(f"Unknown dataset: {ds!r}")
    recs = loader_map[ds](datasets_root)

    rust = _rust_mod(engine)

    def _preproc_mat(X: np.ndarray, fs_v: float) -> np.ndarray:
        if preproc == "raw":
            return X
        out = np.empty_like(X, dtype=float)
        for c in range(X.shape[1]):
            col = X[:, c]
            if preproc == "savgol" and len(col) >= 11:
                out[:, c] = (
                    np.asarray(rust.savgol_filter(col.tolist(), 11, 2, 0, 1.0), dtype=float)
                    if rust is not None
                    else dsp.savgol_filter(col, 11, 2)
                )
            elif preproc == "hampel_sg" and len(col) >= 11:
                hc = (
                    rust.hampel(col.tolist(), 9, 3.0)
                    if rust is not None
                    else dsp.hampel(col, 9, 3.0).tolist()
                )
                out[:, c] = (
                    np.asarray(rust.savgol_filter(hc, 11, 2, 0, 1.0), dtype=float)
                    if rust is not None
                    else dsp.savgol_filter(np.asarray(hc), 11, 2)
                )
            elif preproc == "butter_lp" and len(col) >= 16:
                fs_use = max(fs_v, 1e-6)
                if rust is not None:
                    br, ar = rust.butter(4, 0.1 * (0.5 * fs_use), fs_use, "lowpass")
                    out[:, c] = np.asarray(rust.filtfilt(br, ar, col.tolist()), dtype=float)
                else:
                    b, a = dsp.butter(4, 0.1 * (0.5 * fs_use), fs=fs_use, kind="lowpass")
                    out[:, c] = dsp.filtfilt(b, a, col)
            else:
                out[:, c] = col
        return out

    # Special structured tasks matching Chapter 5
    bar_labels: list[str] = []
    bar_values: list[float] = []
    metrics_lines: list[str] = []
    cm_labels: list[str] = []
    cm_values_lda: list[int] = []
    cm_values_knn: list[int] = []
    cm_subtitle = ""

    if ds == "polymer":
        # Segment into 47 cycles of 80 samples
        r0 = recs[0]
        Xp = _preproc_mat(r0.X, r0.fs)
        n_cyc = len(Xp) // 80
        feats = []
        lbls = []
        for idx in range(n_cyc):
            seg = Xp[idx * 80 : (idx + 1) * 80]
            if feature_type == "dft_16":
                feats.append(_extract_dft_features(seg, n_bins=16, n_base=5, rust=rust))
            else:
                feats.append(_extract_5_features(seg, r0.fs, n_base=5))
            lbls.append(f"Cycle {idx // 12 + 1}")
        X_feat = np.ascontiguousarray(np.asarray(feats, dtype=float), dtype=np.float64)
        y = np.asarray(lbls)
        Z = (
            rust.ml_pca_2d(X_feat)
            if rust is not None
            else PCA(n_components=2).fit_transform(StandardScaler().fit_transform(X_feat))
        )
        skf_p = StratifiedKFold(n_splits=4, shuffle=True, random_state=42)
        acc_kp, acc_lp, cm_labels, cm_values_lda, cm_values_knn = _cv_eval_with_cm(
            X_feat, y, list(skf_p.split(X_feat, y)), rust=rust, k=5
        )
        cm_subtitle = "semua fold uji (4-fold CV)"
        metrics_lines.append(f"Polymer segmented into {n_cyc} cycles ({preproc}, {feature_type}, {X_feat.shape[1]}-dim)")
        metrics_lines.append("PCA 2D reflects progressive exposure concentration blocks.")
        metrics_lines.append(f"  4-fold Stratified k-NN (k=5): {np.mean(acc_kp):.1f}% +/- {np.std(acc_kp):.1f}%")
        metrics_lines.append(f"  4-fold Stratified LDA:         {np.mean(acc_lp):.1f}% +/- {np.std(acc_lp):.1f}%")
        return {
            "dataset": ds,
            "pca_x": Z[:, 0],
            "pca_y": Z[:, 1],
            "pca_labels": y.tolist(),
            "bar_labels": ["Cycle blocks"],
            "bar_values": [float(n_cyc)],
            "metrics_text": "\n".join(metrics_lines),
            "feature_matrix": X_feat,
            "targets": y.tolist(),
            "cm_labels": cm_labels,
            "cm_values_lda": cm_values_lda,
            "cm_values_knn": cm_values_knn,
            "cm_subtitle": cm_subtitle,
        }

    if ds == "beef":
        # Sample-level 4-class quality with random 5-fold vs leave-one-cut-out
        from numpy.lib.stride_tricks import sliding_window_view

        X_list, y_list, g_list = [], [], []
        for ci, r in enumerate(recs):
            Xp = _preproc_mat(r.X, r.fs)
            if feature_type == "dft_16":
                Xp_b = Xp - np.mean(Xp[: min(10, len(Xp))], axis=0, keepdims=True)
                pad = np.vstack([np.repeat(Xp_b[:1], 31, axis=0), Xp_b])
                win = sliding_window_view(pad, 32, axis=0)[::10]
                mag = np.abs(np.fft.rfft(win, n=32, axis=2))[:, :, :16]
                feats_cut = mag.reshape(mag.shape[0], -1)
                X_list.append(feats_cut)
                y_list.append(r.metadata["quality_label"][::10])
                g_list.append(np.full(len(feats_cut), ci))
            else:
                X_list.append(Xp)
                y_list.append(r.metadata["quality_label"])
                g_list.append(np.full(len(Xp), ci))
        Xb = np.ascontiguousarray(np.vstack(X_list), dtype=np.float64)
        yb = np.concatenate(y_list)
        gb = np.concatenate(g_list)
        if feature_type == "dft_16":
            X_sub = Xb
            y_sub = [f"Q{q}" for q in yb]
            feat_desc = f"16-bin DFT ({Xb.shape[1]}-dim)"
        else:
            X_sub = np.ascontiguousarray(Xb[::10], dtype=np.float64)
            y_sub = [f"Q{q}" for q in yb[::10]]
            feat_desc = f"Time values ({Xb.shape[1]} channels)"
        Z = (
            rust.ml_pca_2d(X_sub)
            if rust is not None
            else PCA(n_components=2).fit_transform(StandardScaler().fit_transform(X_sub))
        )
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        logo = LeaveOneGroupOut()
        loco_k, loco_l, cm_labels, cm_values_lda, cm_values_knn = _cv_eval_with_cm(
            Xb, yb, list(logo.split(Xb, yb, gb)), rust=rust, k=5
        )
        if rust is not None:
            yb_i = np.asarray(yb, dtype=np.int64)
            rand_k = [
                accuracy_score(yb_i[te], rust.ml_knn_predict(Xb[tr], yb_i[tr], Xb[te], 5)) * 100
                for tr, te in skf.split(Xb, yb)
            ]
        else:
            knn = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))
            rand_k = [accuracy_score(yb[te], knn.fit(Xb[tr], yb[tr]).predict(Xb[te])) * 100 for tr, te in skf.split(Xb, yb)]
        metrics_lines = [
            f"Beef 4-Class Quality (N={len(Xb)} rows, 12 cuts):",
            f"Preproc: {preproc} | Fitur: {feat_desc}",
            f"  Random 5-fold k-NN (leakage): {np.mean(rand_k):.1f}% +/- {np.std(rand_k):.1f}%",
            f"  Leave-one-cut-out k-NN:      {np.mean(loco_k):.1f}% +/- {np.std(loco_k):.1f}%",
            f"  Leave-one-cut-out LDA:       {np.mean(loco_l):.1f}% +/- {np.std(loco_l):.1f}%",
        ]
        return {
            "dataset": ds,
            "pca_x": Z[:, 0],
            "pca_y": Z[:, 1],
            "pca_labels": y_sub,
            "bar_labels": ["Rand k-NN", "LOCO k-NN", "LOCO LDA"],
            "bar_values": [float(np.mean(rand_k)), float(np.mean(loco_k)), float(np.mean(loco_l))],
            "metrics_text": "\n".join(metrics_lines),
            "feature_matrix": Xb,
            "targets": yb.tolist(),
            "cm_labels": cm_labels,
            "cm_values_lda": cm_values_lda,
            "cm_values_knn": cm_values_knn,
            "cm_subtitle": "semua fold uji (LOCO CV)",
        }

    if ds == "fruit":
        # Align 3 irregular MOS sensors with 6-channel NIR AS7263 per physical fruit specimen
        from numpy.lib.stride_tricks import sliding_window_view
        from .projects import segment_and_interp_mos

        samples: dict[tuple[str, str], dict[str, loaders.Recording]] = {}
        for r in recs:
            key = (r.metadata["commodity"], r.metadata["sample_name"])
            samples.setdefault(key, {})[r.metadata["sensor"]] = r

        def _norm_ripeness(lbl: str) -> str:
            low = lbl.strip().lower()
            if low in ("unripe", "fresh"):
                return "Fresh/Unripe"
            if low in ("ripe", "intermediate fresh"):
                return "Ripe/Mid"
            if low == "rotten":
                return "Rotten"
            return "Other"

        X_rows, y_rows, g_rows = [], [], []
        for gi, (_k, sdict) in enumerate(sorted(samples.items())):
            if not {"mq4", "mq135", "tgs2602", "as7263"}.issubset(sdict.keys()):
                continue
            r_mq4 = sdict["mq4"]
            r_mq135 = sdict["mq135"]
            r_tgs = sdict["tgs2602"]
            r_nir = sdict["as7263"]
            nir_t = r_nir.time.tolist()
            if len(nir_t) == 0:
                continue

            x4 = _preproc_mat(r_mq4.X, r_mq4.fs)[:, 0]
            x135 = _preproc_mat(r_mq135.X, r_mq135.fs)[:, 0]
            xtgs = _preproc_mat(r_tgs.X, r_tgs.fs)[:, 0]
            if rust is not None:
                v4, s4, _ = rust.segment_and_interp_mos(r_mq4.time.tolist(), x4.tolist(), nir_t, 1800.0)
                v135, s135, _ = rust.segment_and_interp_mos(r_mq135.time.tolist(), x135.tolist(), nir_t, 1800.0)
                vtgs, stgs, _ = rust.segment_and_interp_mos(r_tgs.time.tolist(), xtgs.tolist(), nir_t, 1800.0)
            else:
                v4, s4, _ = segment_and_interp_mos(r_mq4.time, x4, nir_t, 1800.0)
                v135, s135, _ = segment_and_interp_mos(r_mq135.time, x135, nir_t, 1800.0)
                vtgs, stgs, _ = segment_and_interp_mos(r_tgs.time, xtgs, nir_t, 1800.0)

            nir_mat = r_nir.X.astype(float)
            dft_rows = None
            if feature_type == "dft_16":
                fused_seq = np.column_stack([v4, v135, vtgs, nir_mat])
                fused_b = fused_seq - np.mean(fused_seq[: min(5, len(fused_seq))], axis=0, keepdims=True)
                pad = np.vstack([np.repeat(fused_b[:1], 31, axis=0), fused_b])
                win = sliding_window_view(pad, 32, axis=0)
                dft_rows = np.abs(np.fft.rfft(win, n=32, axis=2))[:, :, :16].reshape(len(fused_seq), -1)

            nir_lbls = r_nir.metadata.get("labels_series", [])
            for ri in range(len(nir_t)):
                lbl_raw = nir_lbls[ri] if ri < len(nir_lbls) else str(r_nir.label)
                lbl_norm = _norm_ripeness(lbl_raw)
                if lbl_norm == "Other":
                    continue
                if dft_rows is not None:
                    X_rows.append(dft_rows[ri])
                else:
                    nv = nir_mat[ri]
                    ns = float(np.sum(nv)) or 1.0
                    X_rows.append(
                        np.concatenate([
                            [float(v4[ri]), float(v135[ri]), float(vtgs[ri]), float(s4[ri]), float(s135[ri]), float(stgs[ri])],
                            nv,
                            nv / ns,
                        ])
                    )
                y_rows.append(lbl_norm)
                g_rows.append(gi)

        Xf = np.ascontiguousarray(np.asarray(X_rows, dtype=np.float64), dtype=np.float64)
        yf = np.asarray(y_rows)
        gf = np.asarray(g_rows)
        Z = (
            rust.ml_pca_2d(Xf)
            if rust is not None
            else PCA(n_components=2).fit_transform(StandardScaler().fit_transform(Xf))
        )
        gkf = GroupKFold(n_splits=5)
        acc_k, acc_l, cm_labels, cm_values_lda, cm_values_knn = _cv_eval_with_cm(
            Xf, yf, list(gkf.split(Xf, yf, gf)), rust=rust, k=5
        )
        feat_desc = f"16-bin DFT ({Xf.shape[1]}-dim)" if feature_type == "dft_16" else f"Fused MOS+NIR ({Xf.shape[1]}-dim)"
        metrics_lines = [
            f"Fruit Ripeness Fusion (N={len(Xf)} pts, {len(samples)} fruits, 5-fold GroupKFold):",
            f"Preproc: {preproc} | Fitur: {feat_desc}",
            f"  5-fold GroupKFold k-NN (k=5): {np.mean(acc_k):.1f}% +/- {np.std(acc_k):.1f}%",
            f"  5-fold GroupKFold LDA:         {np.mean(acc_l):.1f}% +/- {np.std(acc_l):.1f}%",
        ]
        return {
            "dataset": ds,
            "pca_x": Z[:, 0],
            "pca_y": Z[:, 1],
            "pca_labels": yf.tolist(),
            "bar_labels": ["k-NN (k=5)", "LDA"],
            "bar_values": [float(np.mean(acc_k)), float(np.mean(acc_l))],
            "metrics_text": "\n".join(metrics_lines),
            "feature_matrix": Xf,
            "targets": yf.tolist(),
            "cm_labels": cm_labels,
            "cm_values_lda": cm_values_lda,
            "cm_values_knn": cm_values_knn,
            "cm_subtitle": "semua fold uji (GroupKFold CV)",
        }

    # Filter out invalid saturated records on calibration
    valid_recs = recs
    excluded = 0
    if ds == "calibration":
        valid_recs = [r for r in recs if r.metadata.get("frac_lt_neg1000", 0.0) <= 0.01]
        excluded = len(recs) - len(valid_recs)

    feats = []
    labels = []
    for r in valid_recs:
        Xp = _preproc_mat(r.X, r.fs)
        if feature_type == "dft_16":
            feats.append(_extract_dft_features(Xp, n_bins=16, n_base=5 if len(Xp) < 100 else 10, rust=rust))
        else:
            feats.append(_extract_5_features(Xp, r.fs, n_base=5 if len(Xp) < 100 else 10))
        labels.append(str(r.label))
    X_feat = np.ascontiguousarray(np.vstack(feats), dtype=np.float64)
    y = np.asarray(labels)
    X_sc = StandardScaler().fit_transform(X_feat)
    Z = rust.ml_pca_2d(X_feat) if rust is not None else PCA(n_components=2).fit_transform(X_sc)

    if ds == "nh3_h2":
        Y_reg = np.ascontiguousarray([[r.metadata["nh3_ppm"], r.metadata["h2_ppm"]] for r in valid_recs], dtype=np.float64)
        preds = np.zeros_like(Y_reg)
        if rust is not None:
            for tr, te in LeaveOneOut().split(X_feat):
                preds[te] = rust.ml_ridge_predict(X_feat[tr], Y_reg[tr], X_feat[te], 1.0)
        else:
            reg = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
            for tr, te in LeaveOneOut().split(X_feat):
                preds[te] = reg.fit(X_feat[tr], Y_reg[tr]).predict(X_feat[te])
        r2_a = float(r2_score(Y_reg[:, 0], preds[:, 0]))
        r2_b = float(r2_score(Y_reg[:, 1], preds[:, 1]))
        rm_a = float(np.sqrt(mean_squared_error(Y_reg[:, 0], preds[:, 0])))
        rm_b = float(np.sqrt(mean_squared_error(Y_reg[:, 1], preds[:, 1])))
        metrics_lines = [
            f"NH3/H2 Dual-Target Ridge Regression (LOO CV, N={len(valid_recs)}):",
            f"  NH3: R^2 = {r2_a:.4f}, RMSE = {rm_a:.2f} ppm",
            f"  H2 : R^2 = {r2_b:.4f}, RMSE = {rm_b:.2f} ppm",
        ]
        bar_labels = ["R2 NH3 (%)", "R2 H2 (%)"]
        bar_values = [r2_a * 100.0, r2_b * 100.0]
        cm_subtitle = "Dataset regresi NH3/H2 (bukan klasifikasi)"
    elif ds == "calibration":
        batches = np.array([0 if r.metadata["batch"] == "Dec2021" else 1 for r in valid_recs])
        m1 = batches == 0
        m2 = batches == 1
        X_m1 = np.ascontiguousarray(X_feat[m1], dtype=np.float64)
        y_m1 = y[m1]
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        acc_k, acc_l, cm_labels, cm_values_lda, cm_values_knn = _cv_eval_with_cm(
            X_m1, y_m1, list(skf.split(X_m1, y_m1)), rust=rust, k=5
        )
        cm_subtitle = "semua fold uji (Batch 1, 5-fold CV)"
        if rust is not None:
            _, y_idx = np.unique(y, return_inverse=True)
            y_idx = y_idx.astype(np.int64)
            cross_l = accuracy_score(y_idx[m2], rust.ml_lda_predict(X_feat[m1], y_idx[m1], X_feat[m2])) * 100
            sil_map = {}
            for chem in sorted(set(y)):
                mc = y == chem
                if len(set(batches[mc])) == 2:
                    sil_map[chem] = float(
                        rust.ml_binary_silhouette(
                            np.ascontiguousarray(X_sc[mc], dtype=np.float64),
                            batches[mc].astype(np.int64),
                        )
                    )
        else:
            lda = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
            cross_l = accuracy_score(y[m2], lda.fit(X_feat[m1], y[m1]).predict(X_feat[m2])) * 100
            sil_map = {}
            for chem in sorted(set(y)):
                mc = y == chem
                if len(set(batches[mc])) == 2:
                    sil_map[chem] = float(np.mean(silhouette_samples(X_sc[mc], batches[mc])))
        sorted_sil = sorted(sil_map.items(), key=lambda kv: kv[1])
        bar_labels = [k for k, _ in sorted_sil]
        bar_values = [v for _, v in sorted_sil]
        metrics_lines = [
            f"Calibration 14 Chemicals (excluded {excluded} saturated >1% files):",
            f"Preproc: {preproc} | Fitur: {feature_type} ({X_feat.shape[1]}-dim)",
            f"  Batch 1 (Dec2021) 5-fold k-NN: {np.mean(acc_k):.1f}% +/- {np.std(acc_k):.1f}%",
            f"  Batch 1 (Dec2021) 5-fold LDA : {np.mean(acc_l):.1f}% +/- {np.std(acc_l):.1f}%",
            f"  Cross-batch (Dec2021 -> Apr2022) LDA: {cross_l:.1f}%",
            f"  Lowest drift (best ref): {sorted_sil[0][0]} ({sorted_sil[0][1]:.3f}), {sorted_sil[1][0]} ({sorted_sil[1][1]:.3f})",
        ]
    else:
        # Filter classes with >= 5 samples for 5-fold CV
        counts = {cls: int(np.sum(y == cls)) for cls in set(y)}
        keep_mask = np.array([counts[lbl] >= 5 for lbl in y])
        Xk, yk = np.ascontiguousarray(X_feat[keep_mask], dtype=np.float64), y[keep_mask]
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        acc_k, acc_l, cm_labels, cm_values_lda, cm_values_knn = _cv_eval_with_cm(
            Xk, yk, list(skf.split(Xk, yk)), rust=rust, k=5
        )
        cm_subtitle = "semua fold uji (5-fold CV)"
        metrics_lines = [
            f"{ds.upper()} Classification (N={len(yk)}, classes={len(set(yk))}):",
            f"Preproc: {preproc} | Fitur: {feature_type} ({X_feat.shape[1]}-dim)",
            f"  5-fold Stratified k-NN (k=5): {np.mean(acc_k):.1f}% +/- {np.std(acc_k):.1f}%",
            f"  5-fold Stratified LDA:         {np.mean(acc_l):.1f}% +/- {np.std(acc_l):.1f}%",
        ]
        bar_labels = ["k-NN (k=5)", "LDA"]
        bar_values = [float(np.mean(acc_k)), float(np.mean(acc_l))]

    return {
        "dataset": ds,
        "pca_x": Z[:, 0],
        "pca_y": Z[:, 1],
        "pca_labels": y.tolist(),
        "bar_labels": bar_labels,
        "bar_values": bar_values,
        "metrics_text": "\n".join(metrics_lines),
        "feature_matrix": X_feat,
        "targets": y.tolist(),
        "cm_labels": cm_labels,
        "cm_values_lda": cm_values_lda,
        "cm_values_knn": cm_values_knn,
        "cm_subtitle": cm_subtitle,
    }


def run_bab6_benchmark(n_samples: int = 4096) -> dict[str, Any]:
    """Run live Python vs Rust (PyO3) numerical parity & timing benchmark (Table 6.3)."""
    py_be = backend_mod.get_backend("python")
    rs_be = backend_mod.get_backend("rust")
    rng = np.random.default_rng(7)
    sig = rng.standard_normal(n_samples)
    sig_dft = sig[: min(512, n_samples)]
    h101 = dsp.moving_average_kernel(101)
    b4, a4 = dsp.butter(4, 0.1, fs=1.0, kind="lowpass")

    def _time_op(fn, iters: int) -> tuple[Any, float]:
        out = fn()
        t0 = time.perf_counter()
        for _ in range(iters):
            out = fn()
        return out, ((time.perf_counter() - t0) / iters) * 1000.0

    ops = [
        ("Convolve M=101", lambda: py_be.convolve(sig, h101, "same"), lambda: rs_be.convolve(sig, h101, "same"), 15),
        ("FFT radix-2", lambda: py_be.fft(sig), lambda: rs_be.fft(sig), 15),
        ("DFT O(N^2) N=512", lambda: py_be.dft(sig_dft), lambda: rs_be.dft(sig_dft), 5),
        ("lfilter IIR4", lambda: py_be.lfilter(b4, a4, sig), lambda: rs_be.lfilter(b4, a4, sig), 15),
        ("filtfilt IIR4", lambda: py_be.filtfilt(b4, a4, sig), lambda: rs_be.filtfilt(b4, a4, sig), 10),
        ("Median k=9", lambda: py_be.median_filter(sig, 9), lambda: rs_be.median_filter(sig, 9), 5),
        ("Hampel k=9", lambda: py_be.hampel(sig, 9, 3.0), lambda: rs_be.hampel(sig, 9, 3.0), 5),
    ]

    rows = []
    for name, f_py, f_rs, iters in ops:
        out_py, t_py = _time_op(f_py, iters)
        out_rs, t_rs = _time_op(f_rs, iters)
        max_diff = float(np.max(np.abs(np.asarray(out_py) - np.asarray(out_rs))))
        rows.append(
            {
                "op": name,
                "python_ms": t_py,
                "rust_ms": t_rs,
                "speedup": t_py / t_rs if t_rs > 0 else 0.0,
                "max_diff": max_diff,
            }
        )
    return {"rows": rows}
