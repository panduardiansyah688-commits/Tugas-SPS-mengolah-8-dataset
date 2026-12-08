"""Implementation of Chapter 7 Projects P1-P8 across the eight e-nose datasets."""

from __future__ import annotations

import os
from typing import Any

import numpy as np
from sklearn.cluster import KMeans
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.linear_model import Ridge
from sklearn.metrics import accuracy_score, mean_absolute_error, mean_squared_error, r2_score, silhouette_samples
from sklearn.model_selection import GroupKFold, LeaveOneGroupOut, LeaveOneOut, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import dsp, loaders


def _use_rust(engine: str) -> Any | None:
    if engine.strip().lower().startswith("rust"):
        import enose_dsp

        return enose_dsp
    return None


def _apply_cols(X: np.ndarray, fn) -> np.ndarray:
    out = np.empty_like(X, dtype=float)
    for c in range(X.shape[1]):
        out[:, c] = fn(X[:, c])
    return out


# ==============================================================================
# Reusable P1-P8 Signal Processing & Feature Primitives (Python <-> Rust Parity)
# ==============================================================================

def first_sustained_transition(seq: np.ndarray | list[int], target_cls: int, hold: int = 1) -> int | None:
    """Find first index where `seq[i..i+hold]` are all >= `target_cls`."""
    arr = np.asarray(seq, dtype=np.int64)
    h = max(1, int(hold))
    if len(arr) < h:
        return None
    flags = arr >= int(target_cls)
    for i in range(0, len(flags) - h + 1):
        if bool(np.all(flags[i : i + h])):
            return i
    return None


def p1_filter_signal(x: np.ndarray, mode: str) -> np.ndarray:
    """Apply P1 beef filter mode on a single 1D channel (Ts = 60 s)."""
    arr = np.asarray(x, dtype=float)
    mode_l = mode.strip().lower()
    if mode_l == "raw":
        return arr.copy()
    if mode_l == "ma15":
        h = dsp.moving_average_kernel(15)
        return dsp.convolve(dsp._odd_symmetric_pad(arr, 7), h, mode="valid")
    if mode_l == "ma61":
        h = dsp.moving_average_kernel(61)
        return dsp.convolve(dsp._odd_symmetric_pad(arr, 30), h, mode="valid")
    if mode_l == "savgol15":
        return dsp.savgol_filter(arr, 15, 2)
    if mode_l == "butter_zp":
        b, a = dsp.butter(4, 1.0 / (30.0 * 60.0), fs=1.0 / 60.0, kind="lowpass")
        return dsp.filtfilt(b, a, arr)
    if mode_l == "butter_causal":
        b, a = dsp.butter(4, 1.0 / (30.0 * 60.0), fs=1.0 / 60.0, kind="lowpass")
        return dsp.lfilter(b, a, arr)
    if mode_l == "med5_sg15":
        med = dsp.median_filter(arr, 5)
        return dsp.savgol_filter(med, 15, 2)
    if mode_l == "med5_butter_zp":
        med = dsp.median_filter(arr, 5)
        b, a = dsp.butter(4, 1.0 / (30.0 * 60.0), fs=1.0 / 60.0, kind="lowpass")
        return dsp.filtfilt(b, a, med)
    raise ValueError(f"Unsupported P1 filter mode: {mode!r}")


def p2_time_features(col: np.ndarray, dt: float = 2.0) -> np.ndarray:
    """Extract 5 baseline-relative time-domain features on one quantized channel."""
    arr = np.asarray(col, dtype=float)
    if len(arr) == 0:
        return np.zeros(5, dtype=float)
    y0 = float(np.mean(arr[:5]))
    dy = arr - y0
    sl = float(np.max(np.gradient(dy, dt))) if len(dy) > 1 else 0.0
    return np.asarray([float(np.mean(arr)), float(np.max(dy)), float(np.min(dy)), sl, float(np.max(np.abs(dy)))], dtype=float)


def p2_fourier_features(col: np.ndarray, nfft: int = 64, k_keep: int = 16) -> np.ndarray:
    """Extract first `k_keep` Fourier magnitude bins from mean-centered signal."""
    arr = np.asarray(col, dtype=float)
    if len(arr) == 0:
        return np.zeros(k_keep, dtype=float)
    centered = arr - float(np.mean(arr))
    sp = np.abs(dsp.fft(centered, nfft=int(nfft)))[: int(k_keep)]
    return np.asarray(sp, dtype=float)


def p2_integral_features(col: np.ndarray, dt: float = 2.0) -> np.ndarray:
    """Extract 5 segmented trapezoidal integral features on one quantized channel."""
    arr = np.asarray(col, dtype=float)
    n = len(arr)
    if n < 2:
        return np.zeros(5, dtype=float)
    y0 = float(np.mean(arr[:5]))
    dy = arr - y0
    a_all = float(np.sum(0.5 * (dy[:-1] + dy[1:]) * dt))
    a_1 = float(np.sum(0.5 * (dy[: min(n, 19)] + dy[1 : min(n, 20)]) * dt)) if n >= 2 else 0.0
    a_2 = float(np.sum(0.5 * (dy[20 : min(n - 1, 39)] + dy[21 : min(n, 40)]) * dt)) if n > 21 else 0.0
    a_3 = float(np.sum(0.5 * (dy[40 : min(n - 1, 59)] + dy[41 : min(n, 60)]) * dt)) if n > 41 else 0.0
    a_abs = float(np.sum(np.abs(dy) * dt))
    return np.asarray([a_all, a_1, a_2, a_3, a_abs], dtype=float)


def estimate_first_order_tau(col: np.ndarray, peak_thresh: float = 80.0) -> float | None:
    """Estimate first-order 63.2% rise time constant `tau` from one sensor channel."""
    arr = np.asarray(col, dtype=float)
    if len(arr) < 4:
        return None
    dy = arr - float(np.mean(arr[:3]))
    pk = float(np.max(dy))
    if pk <= peak_thresh:
        return None
    ipk = int(np.argmax(dy))
    if not (3 <= ipk <= 90):
        return None
    i63 = int(np.argmax(dy[: ipk + 1] >= 0.632 * pk))
    return float(i63) if i63 > 0 else None


def first_order_compensate(
    col: np.ndarray,
    tau: float,
    window_len: int = 11,
    polyorder: int = 2,
    dt: float = 1.0,
) -> np.ndarray:
    """Compensate first-order dynamics: `c_hat = y_sg + tau * dy_sg/dt`."""
    arr = np.asarray(col, dtype=float)
    ys = dsp.savgol_filter(arr, window_len, polyorder, deriv=0, delta=dt)
    dy = dsp.savgol_filter(arr, window_len, polyorder, deriv=1, delta=dt)
    return ys + float(tau) * dy


def first_order_compensate_smooth(
    col: np.ndarray,
    tau: float,
    window_len: int = 15,
    polyorder: int = 2,
    dt: float = 1.0,
    post_sg_win: int = 7,
) -> np.ndarray:
    """Compensate first-order dynamics with post-smoothing to prevent noise blow-up."""
    raw_c = first_order_compensate(col, tau, window_len=window_len, polyorder=polyorder, dt=dt)
    if post_sg_win >= 3:
        return dsp.savgol_filter(raw_c, post_sg_win, 2, deriv=0, delta=dt)
    return raw_c


def p3_window_features(mat: np.ndarray, t_obs: int) -> np.ndarray:
    """Extract `[pk, area, max_slope, end_v]` per channel over the first `t_obs` samples."""
    sub = np.asarray(mat[:t_obs], dtype=float)
    f: list[float] = []
    for c in range(sub.shape[1]):
        col = sub[:, c]
        dy = col - float(col[0])
        pk = float(np.max(dy))
        area = float(np.sum(0.5 * (dy[:-1] + dy[1:]))) if len(dy) > 1 else 0.0
        sl = float(np.max(np.gradient(dy))) if len(dy) > 1 else 0.0
        end_v = float(dy[-1])
        f.extend([pk, area, sl, end_v])
    return np.asarray(f, dtype=float)


def p3_early_features(mat: np.ndarray, t_obs: int) -> np.ndarray:
    """Extract `[pk, area, tail_mean5, early_mean10]` per channel (noise-safe for c_hat)."""
    sub = np.asarray(mat[:t_obs], dtype=float)
    f: list[float] = []
    rows = len(sub)
    if rows == 0:
        return np.asarray([], dtype=float)
    nb = min(rows, 3)
    tail_n = min(rows, 5)
    early_n = min(rows, 10)
    for c in range(sub.shape[1]):
        col = sub[:, c]
        dy = col - float(np.mean(col[:nb]))
        pk = float(np.max(dy))
        area = float(np.sum(0.5 * (dy[:-1] + dy[1:]))) if rows > 1 else 0.0
        tail_mean = float(np.mean(dy[-tail_n:]))
        early_mean = float(np.mean(dy[:early_n]))
        f.extend([pk, area, tail_mean, early_mean])
    return np.asarray(f, dtype=float)


def detect_sg_onsets(
    col: np.ndarray,
    win: int = 9,
    poly: int = 2,
    delta: float = 30.0,
    mad_mult: float = 4.0,
    min_gap: int = 50,
) -> list[int]:
    """Detect exposure cycle onsets via SG derivative exceeding `mad_mult * 1.4826 * MAD`."""
    arr = np.asarray(col, dtype=float)
    if len(arr) < 10:
        return []
    d_sg = dsp.savgol_filter(arr, win, poly, deriv=1, delta=delta)
    mad_d = float(np.median(np.abs(d_sg - np.median(d_sg))))
    thresh = float(mad_mult) * 1.4826 * mad_d
    onsets: list[int] = []
    i = 5
    gap = max(1, int(min_gap))
    while i < len(d_sg) - 5:
        if d_sg[i] > thresh:
            j = i
            while j > 1 and arr[j - 1] <= arr[j]:
                j -= 1
            onsets.append(j)
            i += gap
        else:
            i += 1
    return onsets


def local_normalized_xcorr(x: np.ndarray, tpl: np.ndarray) -> np.ndarray:
    """Sliding-window zero-mean Pearson normalized cross-correlation against `tpl`."""
    x_arr = np.asarray(x, dtype=float)
    t_arr = np.asarray(tpl, dtype=float)
    m = len(t_arr)
    if m == 0 or len(x_arr) < m:
        return np.array([], dtype=float)
    t_ac = t_arr - float(np.mean(t_arr))
    t_norm = float(np.linalg.norm(t_ac))
    if t_norm <= 1e-12:
        return np.zeros(len(x_arr) - m + 1, dtype=float)
    n_pos = len(x_arr) - m + 1
    out = np.zeros(n_pos, dtype=float)
    for s in range(n_pos):
        w_seg = x_arr[s : s + m]
        w_ac = w_seg - float(np.mean(w_seg))
        wn = float(np.linalg.norm(w_ac))
        if wn > 1e-12:
            out[s] = float(np.dot(w_ac, t_ac) / (wn * t_norm))
    return out


def detect_xcorr_peaks(
    r_local: np.ndarray,
    min_corr: float = 0.35,
    half_win: int = 25,
    min_gap: int = 55,
) -> list[int]:
    """Find separated local maxima above `min_corr` in a normalized xcorr curve."""
    arr = np.asarray(r_local, dtype=float)
    n = len(arr)
    if n < 10:
        return []
    peaks: list[int] = []
    idx = 5
    gap = max(1, int(min_gap))
    while idx < n - 5:
        win = arr[max(0, idx - half_win) : min(n, idx + half_win + 1)]
        if abs(float(arr[idx] - np.max(win))) <= 1e-12 and arr[idx] > min_corr:
            peaks.append(idx)
            idx += gap
        else:
            idx += 1
    return peaks


def p5_voltage_features(
    X: np.ndarray,
    win: int = 5,
    poly: int = 2,
    dv: float = 0.2,
    k_keep: int = 8,
    dft_win: str = "rect",
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Extract `(raw, sg_deriv_dV, windowed_dft_voltage_mag)` along staircase heater voltage."""
    mat = np.asarray(X, dtype=float)
    w_arr = dsp.window(dft_win, mat.shape[0])
    f_raw = mat.T.ravel()
    f_sg = _apply_cols(mat, lambda c: dsp.savgol_filter(c, win, poly, deriv=1, delta=dv)).T.ravel()
    keep = min(int(k_keep), mat.shape[0])
    f_dft = np.hstack([np.abs(dsp.dft(mat[:, c] * w_arr))[:keep] for c in range(mat.shape[1])])
    return f_raw, f_sg, f_dft


def interpolate_bad_points(col: np.ndarray, sat_thresh: float = -1000.0) -> np.ndarray:
    """Linearly interpolate samples strictly below `sat_thresh` using valid indices."""
    arr = np.asarray(col, dtype=float).copy()
    bad = arr < float(sat_thresh)
    if not bad.any():
        return arr
    good = ~bad
    if not good.any():
        return np.zeros_like(arr)
    arr[bad] = np.interp(np.where(bad)[0], np.where(good)[0], arr[good])
    return arr


def p6_clean_and_extract_channel(
    col: np.ndarray,
    sat_thresh: float = -1000.0,
    despike_mode: str = "hampel",
    k: int = 9,
    nsigma: float = 3.0,
    sg_win: int = 11,
    n_base: int = 60,
) -> np.ndarray:
    """Clean one calibration channel (`interp < sat_thresh` + despike + SG) and extract 5 features."""
    arr = np.asarray(col, dtype=float)
    if len(arr) == 0:
        return np.zeros(5, dtype=float)
    interp = interpolate_bad_points(arr, sat_thresh)
    dm = despike_mode.strip().lower()
    if dm == "median":
        dp = dsp.median_filter(interp, k)
    elif dm == "hampel":
        dp = dsp.hampel(interp, k, nsigma)
    elif dm == "none":
        dp = interp
    else:
        raise ValueError(f"Unsupported despike mode: {despike_mode!r}")
    smooth = dsp.savgol_filter(dp, sg_win, 2, deriv=0, delta=1.0)
    nb = max(1, min(int(n_base), len(smooth)))
    y0 = float(np.mean(smooth[:nb]))
    dy = smooth - y0
    area = float(np.sum(0.5 * (dy[:-1] + dy[1:]))) if len(dy) > 1 else 0.0
    sl = float(np.max(np.gradient(dy))) if len(dy) > 1 else 0.0
    return np.asarray([float(np.mean(smooth)), float(np.max(dy)), float(np.min(dy)), area, sl], dtype=float)


def p7_mixture_features_channel(col: np.ndarray, sg_win: int = 21, sg_poly: int = 2) -> tuple[float, float]:
    """Smooth mixture channel with Savitzky-Golay and extract `(log1p(peak), area)`."""
    arr = np.asarray(col, dtype=float)
    if len(arr) == 0:
        return 0.0, 0.0
    ys = dsp.savgol_filter(arr, sg_win, sg_poly)
    pk = float(np.max(np.abs(ys)))
    area = float(np.sum(0.5 * (ys[:-1] + ys[1:]))) if len(ys) > 1 else 0.0
    return float(np.log1p(pk)), area


def segment_and_interp_mos(
    t: np.ndarray,
    v: np.ndarray,
    target_times: np.ndarray | list[float],
    max_gap_s: float = 1800.0,
) -> tuple[np.ndarray, np.ndarray, int]:
    """Segment irregular MOS series at `dt > max_gap_s` and interpolate `(val, slope)` per target."""
    t_arr = np.asarray(t, dtype=float)
    v_arr = np.asarray(v, dtype=float)
    targets = np.asarray(target_times, dtype=float)
    n = min(len(t_arr), len(v_arr))
    if n == 0:
        return np.zeros(len(targets), dtype=float), np.zeros(len(targets), dtype=float), 0

    t_arr = t_arr[:n]
    v_arr = v_arr[:n]
    gaps = np.where(np.diff(t_arr) > float(max_gap_s))[0] + 1 if n > 1 else np.array([], dtype=int)
    starts = np.concatenate([[0], gaps])
    ends = np.concatenate([gaps, [n]])
    n_sessions = len(starts)

    vals = np.empty(len(targets), dtype=float)
    slopes = np.empty(len(targets), dtype=float)
    for idx_t, target_t in enumerate(targets):
        best_val = float(np.interp(target_t, t_arr, v_arr))
        best_slope = 0.0
        best_dist = float("inf")
        for s_i, e_i in zip(starts, ends):
            ts = t_arr[s_i:e_i]
            vs = v_arr[s_i:e_i]
            if ts[0] <= target_t <= ts[-1]:
                best_val = float(np.interp(target_t, ts, vs))
                best_slope = float((vs[-1] - vs[0]) / max(ts[-1] - ts[0], 1.0))
                break
            d = min(abs(float(target_t) - ts[0]), abs(float(target_t) - ts[-1]))
            if d < best_dist:
                best_dist = d
                best_val = float(vs[-1] if target_t > ts[-1] else vs[0])
                best_slope = float((vs[-1] - vs[0]) / max(ts[-1] - ts[0], 1.0)) if len(ts) > 1 else 0.0
        vals[idx_t] = best_val
        slopes[idx_t] = best_slope
    return vals, slopes, n_sessions


# ==============================================================================
# P1: Penyaringan pembusukan daging (beef)
# ==============================================================================
def run_p1_beef(datasets_root: str | os.PathLike[str], engine: str = "python") -> dict[str, Any]:
    """Compare single and multi-stage filter chains preserving transition timing under 12-fold LOCO."""
    recs = loaders.load_beef(datasets_root)
    rust_mod = _use_rust(engine)

    def _filter_chain(X: np.ndarray, mode: str) -> np.ndarray:
        if mode == "raw":
            return X.copy()
        if rust_mod is not None:
            return _apply_cols(X, lambda c: np.asarray(rust_mod.p1_filter_signal(c.tolist(), mode), dtype=float))
        return _apply_cols(X, lambda c: p1_filter_signal(c, mode))

    chains = [
        ("Raw", "raw"),
        ("MA M=15", "ma15"),
        ("MA M=61", "ma61"),
        ("SG (15,2)", "savgol15"),
        ("Butter LP ZP", "butter_zp"),
        ("Butter LP causal", "butter_causal"),
        ("Med5 -> SG(15,2)", "med5_sg15"),
        ("Med5 -> Butter ZP", "med5_butter_zp"),
    ]

    logo = LeaveOneGroupOut()
    chain_metrics = []
    tender_curves: dict[str, list[float]] = {}
    tender_true_trans: list[float] = []
    tender_minutes: list[float] = []
    hold = 5

    for label, key in chains:
        X_list, y_list, g_list, m_list = [], [], [], []
        for ci, r in enumerate(recs):
            Xf = _filter_chain(r.X, key)
            X_list.append(Xf)
            y_list.append(r.metadata["quality_label"])
            g_list.append(np.full(len(Xf), ci))
            m_list.append(r.metadata["minutes"])
            if "Tenderloin" in r.name:
                tender_curves[label] = Xf[:, 0].tolist()
                if not tender_minutes:
                    tender_minutes = r.metadata["minutes"].tolist()
                    ql = r.metadata["quality_label"]
                    tender_true_trans = [
                        float(r.metadata["minutes"][i])
                        for i in range(1, len(ql))
                        if ql[i] != ql[i - 1]
                    ]

        Xb = np.vstack(X_list)
        yb = np.concatenate(y_list)
        gb = np.concatenate(g_list)
        mb = np.concatenate(m_list)

        accs = []
        abs_errs = []
        signed_errs = []
        hits = 0
        total_trans = 0
        lda = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
        for tr, te in logo.split(Xb, yb, gb):
            lda.fit(Xb[tr], yb[tr])
            yp = lda.predict(Xb[te])
            accs.append(accuracy_score(yb[te], yp) * 100.0)
            yt = yb[te]
            mt = mb[te]
            yt_l = yt.tolist() if rust_mod is not None else yt
            yp_l = yp.tolist() if rust_mod is not None else yp
            for cls_thr in (2, 3, 4):
                if rust_mod is not None:
                    i_true = rust_mod.first_sustained_transition(yt_l, cls_thr, hold)
                    i_pred = rust_mod.first_sustained_transition(yp_l, cls_thr, hold)
                else:
                    i_true = first_sustained_transition(yt_l, cls_thr, hold=hold)
                    i_pred = first_sustained_transition(yp_l, cls_thr, hold=hold)
                if i_true is not None:
                    total_trans += 1
                    if i_pred is not None:
                        hits += 1
                        dt_s = float(mt[i_pred]) - float(mt[i_true])
                        abs_errs.append(abs(dt_s))
                        signed_errs.append(dt_s)

        chain_metrics.append({
            "chain": label,
            "loco_acc": float(np.mean(accs)),
            "loco_std": float(np.std(accs)),
            "hits": hits,
            "total": total_trans,
            "mean_trans_err_min": float(np.mean(abs_errs)) if abs_errs else float("nan"),
            "mean_signed_dt_min": float(np.mean(signed_errs)) if signed_errs else float("nan"),
        })

    eng_lbl = "Rust (PyO3)" if rust_mod is not None else "Python (NumPy)"
    lines = [
        f"P1. Beef Filter Chains & TVC Transition Timing (12-fold LOCO, hold={hold}, {eng_lbl})",
        f"{'Filter Chain':18s} {'LOCO Acc':>13s} {'Hits':>6s} {'|dt| (min)':>11s} {'Signed dt':>10s}",
        "-" * 62,
    ]
    for cm in chain_metrics:
        lines.append(
            f"{cm['chain']:18s} {cm['loco_acc']:5.1f}%+/-{cm['loco_std']:4.1f}% "
            f"{cm['hits']:2d}/{cm['total']:<2d} {cm['mean_trans_err_min']:8.1f} m {cm['mean_signed_dt_min']:+8.1f} m"
        )
    lines.append(f"Tenderloin true TVC transitions (min): {tender_true_trans}")

    return {
        "project": "P1",
        "title": "P1: Beef Filter Chains & TVC Transition Error",
        "summary": "\n".join(lines),
        "metrics": chain_metrics,
        "plot1": {
            "title": "Tenderloin MQ135: MA61 vs Med5->SG vs Causal Butter",
            "xLabel": "time (min)",
            "yLabel": "MQ135",
            "xs": tender_minutes,
            "ys1": tender_curves.get("MA M=61", []),
            "ys2": tender_curves.get("Med5 -> SG(15,2)", []),
            "ys3": tender_curves.get("Butter LP causal", []),
            "label1": "MA M=61 (smears)",
            "label2": "Med5->SG(15,2)",
            "label3": "Butter causal",
            "markerXs": tender_true_trans,
            "markerYs": [
                tender_curves["Med5 -> SG(15,2)"][min(int(tm), len(tender_minutes) - 1)]
                for tm in tender_true_trans
            ],
        },
        "plot2_bar": {
            "title": "Mean |Transition Timing Error| vs TVC (min, lower = better)",
            "labels": [cm["chain"] for cm in chain_metrics],
            "values": [cm["mean_trans_err_min"] for cm in chain_metrics],
        },
    }


# ==============================================================================
# P2: Deteksi pemalsuan pada data terkuantisasi (pork)
# ==============================================================================
def run_p2_pork(datasets_root: str | os.PathLike[str], engine: str = "python") -> dict[str, Any]:
    """Compare Time, Hann-Fourier, SG-smoothed, and Integral features; random vs replicate-block CV & re-quantized dither."""
    recs = loaders.load_pork(datasets_root)
    rust_mod = _use_rust(engine)
    y = np.array([r.label for r in recs])
    blk_groups = np.array([(int(r.metadata["rep"]) - 1) // 12 for r in recs])
    dt = 2.0

    def _feat_time(X: np.ndarray, smooth_sg: bool = False) -> np.ndarray:
        cols = []
        for c in range(X.shape[1]):
            col = X[:, c]
            if smooth_sg:
                col = (
                    np.asarray(rust_mod.savgol_filter(col.tolist(), 11, 2, 0, dt), dtype=float)
                    if rust_mod is not None
                    else dsp.savgol_filter(col, 11, 2, deriv=0, delta=dt)
                )
            if rust_mod is not None:
                cols.append(np.asarray(rust_mod.p2_time_features(col.tolist(), dt), dtype=float))
            else:
                cols.append(p2_time_features(col, dt))
        return np.concatenate(cols)

    def _feat_fourier_hann(X: np.ndarray, k_keep: int = 16) -> np.ndarray:
        cols = []
        n_samp = len(X)
        w = (
            np.asarray(rust_mod.window("hann", n_samp), dtype=float)
            if rust_mod is not None
            else dsp.window("hann", n_samp)
        )
        for c in range(X.shape[1]):
            col_c = (X[:, c] - float(np.mean(X[:, c]))) * w
            if rust_mod is not None:
                cols.append(np.asarray(rust_mod.p2_fourier_features(col_c.tolist(), 64, k_keep), dtype=float))
            else:
                cols.append(p2_fourier_features(col_c, 64, k_keep))
        return np.concatenate(cols)

    def _feat_integral(X: np.ndarray) -> np.ndarray:
        if rust_mod is not None:
            return np.concatenate([np.asarray(rust_mod.p2_integral_features(X[:, c].tolist(), dt), dtype=float) for c in range(X.shape[1])])
        return np.concatenate([p2_integral_features(X[:, c], dt) for c in range(X.shape[1])])

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    gkf = GroupKFold(n_splits=5)
    lda = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
    knn = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))

    def _eval_rand(Xf: np.ndarray) -> tuple[float, float]:
        al, ak = [], []
        for tr, te in skf.split(Xf, y):
            al.append(accuracy_score(y[te], lda.fit(Xf[tr], y[tr]).predict(Xf[te])) * 100.0)
            ak.append(accuracy_score(y[te], knn.fit(Xf[tr], y[tr]).predict(Xf[te])) * 100.0)
        return float(np.mean(al)), float(np.mean(ak))

    def _eval_blk(Xf: np.ndarray) -> tuple[float, float]:
        al, ak = [], []
        for tr, te in gkf.split(Xf, y, blk_groups):
            al.append(accuracy_score(y[te], lda.fit(Xf[tr], y[tr]).predict(Xf[te])) * 100.0)
            ak.append(accuracy_score(y[te], knn.fit(Xf[tr], y[tr]).predict(Xf[te])) * 100.0)
        return float(np.mean(al)), float(np.mean(ak))

    # Compare baseline schemes (random CV vs replicate-block CV)
    Xt0 = np.vstack([_feat_time(r.X, False) for r in recs])
    Xt_sg = np.vstack([_feat_time(r.X, True) for r in recs])
    Xf0 = np.vstack([_feat_fourier_hann(r.X) for r in recs])
    Xi0 = np.vstack([_feat_integral(r.X) for r in recs])

    base_rows = [
        ("Time (Raw)", *_eval_rand(Xt0), *_eval_blk(Xt0)),
        ("Time (SG 11,2)", *_eval_rand(Xt_sg), *_eval_blk(Xt_sg)),
        ("Fourier (Hann 16)", *_eval_rand(Xf0), *_eval_blk(Xf0)),
        ("Integral (5/ch)", *_eval_rand(Xi0), *_eval_blk(Xi0)),
    ]

    dither_levels = [0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0]
    acc_time_add, acc_time_req, acc_int_add = [], [], []
    rng = np.random.default_rng(123)
    for sig in dither_levels:
        if sig == 0.0:
            acc_time_add.append(base_rows[0][1])
            acc_time_req.append(base_rows[0][1])
            acc_int_add.append(base_rows[3][1])
        else:
            noises = [rng.uniform(-sig, sig, size=r.X.shape) for r in recs]
            X_add = [r.X + nz for r, nz in zip(recs, noises)]
            X_req = [np.round(r.X + nz) for r, nz in zip(recs, noises)]
            acc_time_add.append(_eval_rand(np.vstack([_feat_time(Xm, False) for Xm in X_add]))[0])
            acc_time_req.append(_eval_rand(np.vstack([_feat_time(Xm, False) for Xm in X_req]))[0])
            acc_int_add.append(_eval_rand(np.vstack([_feat_integral(Xm) for Xm in X_add]))[0])

    lines = [
        "P2. Pork Quantized Features & Replicate-Block vs Random CV (420 rec, 7 classes)",
        f"{'Feature Set':18s} {'Rand LDA/kNN':>14s} {'RepBlk LDA/kNN':>16s}",
        "-" * 52,
    ]
    for nm, rl, rk, bl, bk in base_rows:
        lines.append(f"{nm:18s} {rl:5.1f}%/{rk:5.1f}%   {bl:5.1f}%/{bk:5.1f}%")
    lines.append("Synthetic Dither (Additive vs Re-quantized round(x+u)) LDA:")
    for s, at, aq, ai in zip(dither_levels, acc_time_add, acc_time_req, acc_int_add):
        lines.append(f"  sig={s:.2f}: TimeAdd={at:5.1f}%, TimeReQ={aq:5.1f}%, Integral={ai:5.1f}%")

    return {
        "project": "P2",
        "title": "P2: Pork Quantization, Replicate CV & Dither",
        "summary": "\n".join(lines),
        "plot1": {
            "title": "LDA 5-Fold Accuracy: Additive vs Re-Quantized Synthetic Dither",
            "xLabel": "dither half-width (ADC counts)",
            "yLabel": "5-fold accuracy (%)",
            "xs": dither_levels,
            "ys1": acc_time_add,
            "ys2": acc_time_req,
            "ys3": acc_int_add,
            "label1": "Time (additive dither)",
            "label2": "Time (re-quantized round)",
            "label3": "Integral (additive)",
        },
        "plot2_bar": {
            "title": "Baseline Feature Comparison: Random vs Replicate-Block LDA (%)",
            "labels": [f"{r[0]} (Rand)" for r in base_rows] + [f"{r[0]} (RepBlk)" for r in base_rows],
            "values": [r[1] for r in base_rows] + [r[3] for r in base_rows],
        },
    }


# ==============================================================================
# P3: Keputusan cepat bahan peledak (explosives)
# ==============================================================================
def run_p3_explosives(datasets_root: str | os.PathLike[str], engine: str = "python") -> dict[str, Any]:
    """Leakage-free fold-wise tau estimation & smoothed first-order compensation for fast decision."""
    recs = loaders.load_explosives(datasets_root)
    rust_mod = _use_rust(engine)
    y = np.array([1 if r.label == "Explosives" else 0 for r in recs])

    def _early_feats(mat: np.ndarray, T: int) -> np.ndarray:
        if rust_mod is not None:
            return np.asarray(
                rust_mod.p3_early_features_flat(mat[:T].ravel().tolist(), min(T, mat.shape[0]), mat.shape[1], T),
                dtype=float,
            )
        return p3_early_features(mat, T)

    t_obs_list = [10, 15, 20, 30, 45, 60, 90, 120, 180, 300]
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    lda = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
    knn = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))

    # Estimate per-channel taus strictly inside each training fold (zero leakage)
    fold_taus: list[list[float]] = []
    fold_comp_mats: list[list[np.ndarray]] = []
    splits = list(skf.split(np.zeros(len(recs)), y))

    for tr, _ in splits:
        taus = []
        for c in range(6):
            ts = []
            for idx in tr:
                if y[idx] != 1:
                    continue
                val = (
                    rust_mod.estimate_first_order_tau(recs[idx].X[:, c].tolist(), 80.0)
                    if rust_mod is not None
                    else estimate_first_order_tau(recs[idx].X[:, c], 80.0)
                )
                if val is not None:
                    ts.append(float(val))
            taus.append(float(np.clip(np.median(ts), 2.0, 12.0)) if ts else 6.0)
        fold_taus.append(taus)

        mats = []
        for r in recs:
            Xc = np.empty_like(r.X, dtype=float)
            for c in range(6):
                col = r.X[:, c]
                Xc[:, c] = (
                    np.asarray(rust_mod.first_order_compensate_smooth(col.tolist(), taus[c], 15, 2, 1.0, 7), dtype=float)
                    if rust_mod is not None
                    else first_order_compensate_smooth(col, taus[c], window_len=15, polyorder=2, dt=1.0, post_sg_win=7)
                )
            mats.append(Xc)
        fold_comp_mats.append(mats)

    mean_fold_taus = np.mean(np.asarray(fold_taus), axis=0).tolist()
    X_raw_list = [r.X for r in recs]

    acc_raw_knn, acc_comp_knn = [], []
    acc_raw_lda, acc_comp_lda = [], []

    for T in t_obs_list:
        Fr = np.vstack([_early_feats(m, T) for m in X_raw_list])
        rk, ck, rl, cl = [], [], [], []
        for f_idx, (tr, te) in enumerate(splits):
            Fc = np.vstack([_early_feats(m, T) for m in fold_comp_mats[f_idx]])
            rk.append(accuracy_score(y[te], knn.fit(Fr[tr], y[tr]).predict(Fr[te])) * 100.0)
            ck.append(accuracy_score(y[te], knn.fit(Fc[tr], y[tr]).predict(Fc[te])) * 100.0)
            rl.append(accuracy_score(y[te], lda.fit(Fr[tr], y[tr]).predict(Fr[te])) * 100.0)
            cl.append(accuracy_score(y[te], lda.fit(Fc[tr], y[tr]).predict(Fc[te])) * 100.0)
        acc_raw_knn.append(float(np.mean(rk)))
        acc_comp_knn.append(float(np.mean(ck)))
        acc_raw_lda.append(float(np.mean(rl)))
        acc_comp_lda.append(float(np.mean(cl)))

    idx30 = t_obs_list.index(30)
    lines = [
        "P3. Fast Explosives Decision via Smoothed 1st-Order Compensation (Fold-safe tau)",
        f"Mean training-fold tau MOX1..6 (s): {[round(v, 1) for v in mean_fold_taus]}",
        "At T_obs = 30 s (noise-safe early transient features):",
        f"  Measured y(t)          : LDA {acc_raw_lda[idx30]:.1f}% | k-NN {acc_raw_knn[idx30]:.1f}%",
        f"  Compensated SG + post  : LDA {acc_comp_lda[idx30]:.1f}% | k-NN {acc_comp_knn[idx30]:.1f}%",
        "Observation Curve (LDA / k-NN):",
    ]
    for T, rl, cl, rk, ck in zip(t_obs_list, acc_raw_lda, acc_comp_lda, acc_raw_knn, acc_comp_knn):
        lines.append(f"  T={T:3d}s: Raw LDA={rl:5.1f}% (kNN={rk:5.1f}%) | Comp LDA={cl:5.1f}% (kNN={ck:5.1f}%)")

    sample_t = list(range(60))
    sample_y = X_raw_list[3][:60, 3].tolist()
    sample_c = fold_comp_mats[0][3][:60, 3].tolist()

    return {
        "project": "P3",
        "title": "P3: Fast Explosives Decision & 1st-Order Compensation",
        "summary": "\n".join(lines),
        "plot1": {
            "title": "Accuracy vs Observation Window T_obs (Fold-Safe Compensation)",
            "xLabel": "observation duration (s)",
            "yLabel": "5-fold accuracy (%)",
            "xs": [float(t) for t in t_obs_list],
            "ys1": acc_raw_lda,
            "ys2": acc_comp_lda,
            "ys3": acc_comp_knn,
            "label1": "Measured LDA",
            "label2": "Compensated LDA",
            "label3": "Compensated k-NN",
        },
        "plot2_line": {
            "title": "Sample expl_003 MOX4 (First 60 s)",
            "xLabel": "time (s)",
            "yLabel": "response",
            "xs": [float(t) for t in sample_t],
            "ys1": sample_y,
            "ys2": sample_c,
            "label1": "measured y",
            "label2": "compensated c_hat",
        },
    }


# ==============================================================================
# P4: Siklus paparan larik polimer (polymer array)
# ==============================================================================
def run_p4_polymer(datasets_root: str | os.PathLike[str], engine: str = "python") -> dict[str, Any]:
    """Use SG derivative + xcorr segmentation directly to phase-align 47 cycles, cluster vapors & regress conc."""
    poly = loaders.load_polymer(datasets_root)[0]
    rust_mod = _use_rust(engine)
    X = poly.X
    t_h = poly.time / 3600.0

    r0 = np.median(X[:20], axis=0)
    X_rel = (X - r0) / np.maximum(r0, 1e-6)

    # 1) SG derivative onset detection on IDA1-S1
    sg_onsets = (
        list(rust_mod.detect_sg_onsets(X[:, 0].tolist(), 9, 2, 30.0, 4.0, 50))
        if rust_mod is not None
        else detect_sg_onsets(X[:, 0], 9, 2, 30.0, 4.0, 50)
    )

    # 2) Local normalized xcorr cycle segmentation across array mean
    mean_arr = np.mean(np.abs(X_rel), axis=1)
    n_tpl = np.arange(80, dtype=float)
    tpl = np.where(n_tpl < 40, 1.0 - np.exp(-n_tpl / 10.0), np.exp(-(n_tpl - 40.0) / 10.0))
    r_local = (
        np.asarray(rust_mod.local_normalized_xcorr(mean_arr.tolist(), tpl.tolist()), dtype=float)
        if rust_mod is not None
        else local_normalized_xcorr(mean_arr, tpl)
    )
    xc_starts = (
        list(rust_mod.detect_xcorr_peaks(r_local.tolist(), 0.35, 25, 55))
        if rust_mod is not None
        else detect_xcorr_peaks(r_local, 0.35, 25, 55)
    )

    # 3A) Direct clustering CV on the auto-detected xcorr cycle segments
    xc_norms = []
    for s in xc_starts:
        if s + 80 <= len(X_rel):
            seg = X_rel[s : s + 80]
            b0 = np.mean(seg[:4], axis=0)
            dR = np.maximum(np.max(seg - b0, axis=0), 0.0)
            nrm = float(np.linalg.norm(dR))
            xc_norms.append(dR / nrm if nrm > 1e-12 else dR)
    F_xc = np.asarray(xc_norms, dtype=float)
    km = KMeans(n_clusters=4, n_init=20, random_state=42)
    xc_clusters = km.fit_predict(F_xc)
    skf5 = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    lda = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
    xc_accs = [
        accuracy_score(xc_clusters[te], lda.fit(F_xc[tr], xc_clusters[tr]).predict(F_xc[te])) * 100.0
        for tr, te in skf5.split(F_xc, xc_clusters)
    ]

    # 3B) Estimate exact cycle phase phi0 from xcorr starts & align 80-sample staircase grid automatically
    mods = np.asarray(xc_starts, dtype=int) % 80
    mods = np.where(mods > 40, mods - 80, mods)
    phi0 = max(0, int(round(float(np.median(mods))))) if len(mods) > 0 else 0
    grid_starts = list(range(phi0, len(X_rel) - 80 + 1, 80))
    F_grid = np.asarray(
        [np.max(X_rel[s : s + 80] - np.mean(X_rel[s : s + 4], axis=0), axis=0) for s in grid_starts],
        dtype=float,
    )
    amps = np.mean(np.maximum(F_grid, 0.0), axis=1)

    # Automatically locate top 4 separated staircase peak cycles (>=8 cycles apart, skipping initial purge <=5)
    peak_cands = sorted(range(6, len(amps)), key=lambda i: amps[i], reverse=True)
    block_peaks: list[int] = []
    for cand in peak_cands:
        if all(abs(cand - p) >= 8 for p in block_peaks):
            block_peaks.append(cand)
            if len(block_peaks) == 4:
                break
    block_peaks.sort()
    block_ranges = [(p - 8, p + 1) for p in block_peaks]

    conc_levels = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 5.0, 10.0, 20.0]
    F_block_list, X_block_unit, yc_list, gc_list = [], [], [], []
    for bi, (s_i, e_i) in enumerate(block_ranges):
        for step_i, ci in enumerate(range(s_i, e_i)):
            raw_v = np.maximum(F_grid[ci], 0.0)
            nrm = float(np.linalg.norm(raw_v))
            F_block_list.append(np.log1p(raw_v))
            X_block_unit.append(raw_v / nrm if nrm > 1e-12 else raw_v)
            yc_list.append(np.log10(conc_levels[step_i]))
            gc_list.append(bi)

    F_log = np.asarray(F_block_list, dtype=float)
    X_bu = np.asarray(X_block_unit, dtype=float)
    yc = np.asarray(yc_list, dtype=float)
    gc = np.asarray(gc_list)

    block_vap_accs = [
        accuracy_score(gc[te], lda.fit(X_bu[tr], gc[tr]).predict(X_bu[te])) * 100.0
        for tr, te in skf5.split(X_bu, gc)
    ]

    # Fold-safe sensor selection (inside CV fold -> zero leakage!) + Ridge log10(conc) regression
    preds_log = np.zeros_like(yc)
    reg = make_pipeline(StandardScaler(), Ridge(alpha=10.0))
    kf_conc = StratifiedKFold(n_splits=4, shuffle=True, random_state=42)
    for tr, te in kf_conc.split(F_log, gc):
        top_tr = np.argsort(np.std(F_log[tr], axis=0))[-16:]
        preds_log[te] = reg.fit(F_log[tr][:, top_tr], yc[tr]).predict(F_log[te][:, top_tr])
    r2_log = float(r2_score(yc, preds_log))
    rmse_log = float(np.sqrt(mean_squared_error(yc, preds_log)))

    within_r2s = []
    for bi in range(4):
        mb = gc == bi
        top_b = np.argsort(np.std(F_log[mb], axis=0))[-8:]
        mean_log_resp = np.mean(F_log[mb][:, top_b], axis=1)
        if np.std(mean_log_resp) > 1e-12:
            corr = float(np.corrcoef(mean_log_resp, yc[mb])[0, 1])
            within_r2s.append(corr * corr)
    mean_within_r2 = float(np.mean(within_r2s)) if within_r2s else 0.0

    lines = [
        "P4. Polymer Array Auto-Segmentation, Vapor Classification & Conc. Regression",
        f"SG deriv (4*MAD) onsets: {len(sg_onsets)} | xcorr cycles: {len(xc_starts)} (phase phi0={phi0})",
        f"Auto-aligned 4 staircase block peaks: {block_peaks} ({len(grid_starts)} total aligned cycles)",
        f"Auto-segmented xcorr 4-cluster LDA CV : {np.mean(xc_accs):.1f}% +/- {np.std(xc_accs):.1f}%",
        f"Phase-aligned 4-block Vapor LDA CV     : {np.mean(block_vap_accs):.1f}% +/- {np.std(block_vap_accs):.1f}%",
        "Log10-Conc Regression (fold-safe top-16 sensors, 0.5-20% P/P0):",
        f"  Within-block log-log R^2 (mean)      : {mean_within_r2:.3f}",
        f"  Aligned cross-block Ridge log10 R^2  : {r2_log:.3f} | RMSE = {rmse_log:.3f} dec",
    ]

    return {
        "project": "P4",
        "title": "P4: Polymer Auto-Segmentation & Concentration Regression",
        "summary": "\n".join(lines),
        "plot1": {
            "title": "IDA1-S1 Resistance & SG Onset + Xcorr Phase Segmentation",
            "xLabel": "time (h)",
            "yLabel": "R (kOhm)",
            "xs": t_h.tolist(),
            "ys1": [],
            "ys2": (X[:, 0] / 1000.0).tolist(),
            "label2": "IDA1-S1",
            "markerXs": [float(t_h[s]) for s in xc_starts if s < len(t_h)],
            "markerYs": [float(X[s, 0] / 1000.0) for s in xc_starts if s < len(t_h)],
        },
        "plot2_scatter": {
            "title": "Phase-Aligned True vs Predicted Log10 Conc. (4-Fold CV)",
            "xLabel": "true log10(% P/P0)",
            "yLabel": "predicted log10(% P/P0)",
            "xs": yc.tolist(),
            "ys": preds_log.tolist(),
            "labels": [f"Block {b + 1}" for b in gc],
        },
    }


# ==============================================================================
# P5: Modulasi termal sebagai sinyal (OB)
# ==============================================================================
def run_p5_ob(datasets_root: str | os.PathLike[str], engine: str = "python") -> dict[str, Any]:
    """Compare raw 450-dim, SG d/dV, and DFT along heater voltage across bins K and Hann window."""
    recs = loaders.load_ob(datasets_root)
    rust_mod = _use_rust(engine)
    y = np.array([r.label for r in recs])

    def _build_feats(k_keep: int, dft_win: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        raw_rows, sg_rows, dft_rows = [], [], []
        for r in recs:
            if rust_mod is not None:
                fr, fs_v, fd = rust_mod.p5_voltage_features_win_flat(
                    r.X.ravel().tolist(), r.X.shape[0], r.X.shape[1], 5, 2, 0.2, k_keep, dft_win
                )
                raw_rows.append(np.asarray(fr, dtype=float))
                sg_rows.append(np.asarray(fs_v, dtype=float))
                dft_rows.append(np.asarray(fd, dtype=float))
            else:
                fr, fs_v, fd = p5_voltage_features(r.X, win=5, poly=2, dv=0.2, k_keep=k_keep, dft_win=dft_win)
                raw_rows.append(fr)
                sg_rows.append(fs_v)
                dft_rows.append(fd)
        return np.vstack(raw_rows), np.vstack(sg_rows), np.vstack(dft_rows)

    X_raw, X_sg, X_dft_rect8 = _build_feats(8, "rect")
    _, _, X_dft_rect4 = _build_feats(4, "rect")
    _, _, X_dft_hann8 = _build_feats(8, "hann")
    X_comb = np.hstack([X_sg, X_dft_rect8])

    skf = StratifiedKFold(n_splits=9, shuffle=True, random_state=42)
    lda = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
    knn = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))

    def _cv9(Xf: np.ndarray) -> tuple[float, float]:
        al, ak = [], []
        for tr, te in skf.split(Xf, y):
            al.append(accuracy_score(y[te], lda.fit(Xf[tr], y[tr]).predict(Xf[te])) * 100.0)
            ak.append(accuracy_score(y[te], knn.fit(Xf[tr], y[tr]).predict(Xf[te])) * 100.0)
        return float(np.mean(al)), float(np.mean(ak))

    res = [
        ("Raw (450-dim)", *_cv9(X_raw)),
        ("SG Deriv d/dV (450)", *_cv9(X_sg)),
        ("DFT Rect K=4 (120)", *_cv9(X_dft_rect4)),
        ("DFT Rect K=8 (240)", *_cv9(X_dft_rect8)),
        ("DFT Hann K=8 (240)", *_cv9(X_dft_hann8)),
        ("SG Deriv + DFT8", *_cv9(X_comb)),
    ]

    lines = [
        "P5. Staircase Thermal Modulation (99 samples, 11 odors, 9-fold CV)",
        f"{'Feature Set':22s} {'LDA Acc':>10s} {'k-NN Acc':>10s}",
        "-" * 46,
    ]
    for name, al, ak in res:
        lines.append(f"{name:22s} {al:9.1f}% {ak:9.1f}%")

    r0 = recs[0]
    return {
        "project": "P5",
        "title": "P5: Thermal Modulation Signals (Heater Voltage Sweep)",
        "summary": "\n".join(lines),
        "plot1": {
            "title": "Sample OB_000 Response vs Heater Voltage (S01, S02, S03)",
            "xLabel": "heater voltage (V)",
            "yLabel": "response",
            "xs": r0.time.tolist(),
            "ys1": r0.X[:, 0].tolist(),
            "ys2": r0.X[:, 1].tolist(),
            "ys3": r0.X[:, 2].tolist(),
            "label1": "S01",
            "label2": "S02",
            "label3": "S03",
        },
        "plot2_bar": {
            "title": "9-Fold Stratified CV Accuracy (LDA %)",
            "labels": [n for n, _, _ in res],
            "values": [al for _, al, _ in res],
        },
    }


# ==============================================================================
# P6: Kompensasi drift (calibration)
# ==============================================================================
def run_p6_calibration(datasets_root: str | os.PathLike[str], engine: str = "python") -> dict[str, Any]:
    """Clean calibration dataset (Hampel vs Median), compute batch silhouettes, & evaluate non-ref gases."""
    recs = loaders.load_calibration(datasets_root)
    rust_mod = _use_rust(engine)
    valid_recs = [r for r in recs if r.metadata["frac_lt_neg1000"] <= 0.01]
    excluded = len(recs) - len(valid_recs)

    def _extract_matrix(despike_mode: str, k_win: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        feats, labels, batches = [], [], []
        for r in valid_recs:
            f_row = []
            for c in range(r.X.shape[1]):
                if rust_mod is not None:
                    f_ch = rust_mod.p6_clean_and_extract_channel(
                        r.X[:, c].tolist(), -1000.0, despike_mode, k_win, 3.0, 11, 60
                    )
                else:
                    f_ch = p6_clean_and_extract_channel(
                        r.X[:, c], -1000.0, despike_mode, k_win, 3.0, 11, 60
                    )
                f_row.extend(f_ch)
            feats.append(f_row)
            labels.append(str(r.label))
            batches.append(0 if r.metadata["batch"] == "Dec2021" else 1)
        return np.asarray(feats, dtype=float), np.asarray(labels), np.asarray(batches)

    Fh, y, b = _extract_matrix("hampel", 9)
    # Also test Median(k=7)+SG (Chapter 4.6) when Rust module is available or explicitly requested
    rust_fast = rust_mod if rust_mod is not None else _use_rust("rust" if True else engine)
    try:
        Fm = np.asarray([
            [
                v
                for c in range(r.X.shape[1])
                for v in rust_fast.p6_clean_and_extract_channel(r.X[:, c].tolist(), -1000.0, "median", 7, 3.0, 11, 60)
            ]
            for r in valid_recs
        ], dtype=float)
    except Exception:
        Fm = _extract_matrix("median", 7)[0]

    m1 = b == 0
    m2 = b == 1
    Fh1, y1, Fh2, y2 = Fh[m1], y[m1], Fh[m2], y[m2]
    Fm1, Fm2 = Fm[m1], Fm[m2]

    F_sc = StandardScaler().fit_transform(Fh)
    sil_map = {}
    for chem in sorted(set(y)):
        mc = y == chem
        if len(set(b[mc])) == 2:
            sil_map[chem] = float(np.mean(silhouette_samples(F_sc[mc], b[mc])))
    sorted_sil = sorted(sil_map.items(), key=lambda kv: kv[1])
    low_ref = sorted_sil[0][0]
    low_ref2 = sorted_sil[1][0]
    high_ref = sorted_sil[-1][0]

    def _eval_nonref(F_tr: np.ndarray, F_te: np.ndarray, holdout_chems: list[str]) -> tuple[float, float]:
        nonref = ~np.isin(y2, holdout_chems)
        lda = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
        knn = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))
        a_l = accuracy_score(y2[nonref], lda.fit(F_tr, y1).predict(F_te[nonref])) * 100.0
        a_k = accuracy_score(y2[nonref], knn.fit(F_tr, y1).predict(F_te[nonref])) * 100.0
        return float(a_l), float(a_k)

    def _ratio(F_tr: np.ndarray, F_te: np.ndarray, ref_chems: list[str]) -> np.ndarray:
        mu1 = np.mean(F_tr[np.isin(y1, ref_chems)], axis=0)
        mu2 = np.mean(F_te[np.isin(y2, ref_chems)], axis=0)
        scale = np.clip(np.where(np.abs(mu2) > 1e-6, mu1 / mu2, 1.0), 0.2, 5.0)
        return F_te * scale

    def _shift(F_tr: np.ndarray, F_te: np.ndarray, ref_chems: list[str]) -> np.ndarray:
        delta = np.mean(F_tr[np.isin(y1, ref_chems)], axis=0) - np.mean(F_te[np.isin(y2, ref_chems)], axis=0)
        return F_te + delta

    res_none = _eval_nonref(Fh1, Fh2, [low_ref, low_ref2])
    res_high_hampel = _eval_nonref(Fh1, _ratio(Fh1, Fh2, [high_ref]), [high_ref])
    res_low_hampel = _eval_nonref(Fh1, _ratio(Fh1, Fh2, [low_ref]), [low_ref])
    res_dual_hampel = _eval_nonref(Fh1, _ratio(Fh1, Fh2, [low_ref, low_ref2]), [low_ref, low_ref2])
    res_shift_hampel = _eval_nonref(Fh1, _shift(Fh1, Fh2, [low_ref, low_ref2]), [low_ref, low_ref2])
    res_low_median = _eval_nonref(Fm1, _ratio(Fm1, Fm2, [low_ref]), [low_ref])

    lines = [
        f"P6. Drift Compensation (Excluded {excluded} >1% sat; eval STRICTLY on non-ref gases)",
        f"Lowest-sil (stable)  : {low_ref} ({sorted_sil[0][1]:.3f}), {low_ref2} ({sorted_sil[1][1]:.3f})",
        f"Highest-sil (drifted): {high_ref} ({sorted_sil[-1][1]:.3f})",
        "Non-Reference Test Accuracy (Train Dec2021 -> Test Apr2022):",
        f"  1) Hampel+SG Uncorrected          : LDA {res_none[0]:5.1f}% | k-NN {res_none[1]:5.1f}%",
        f"  2) Hampel High-sil ({high_ref[:10]})  : LDA {res_high_hampel[0]:5.1f}% | k-NN {res_high_hampel[1]:5.1f}%",
        f"  3) Hampel Low-sil  ({low_ref[:10]})  : LDA {res_low_hampel[0]:5.1f}% | k-NN {res_low_hampel[1]:5.1f}%",
        f"  4) Median7+SG Low-sil ({low_ref[:8]}): LDA {res_low_median[0]:5.1f}% | k-NN {res_low_median[1]:5.1f}%",
        f"  5) Hampel Dual stable ratio       : LDA {res_dual_hampel[0]:5.1f}% | k-NN {res_dual_hampel[1]:5.1f}%",
        f"  6) Hampel Dual stable shift       : LDA {res_shift_hampel[0]:5.1f}% | k-NN {res_shift_hampel[1]:5.1f}%",
    ]

    return {
        "project": "P6",
        "title": "P6: Inter-Batch Drift Compensation via Reference Gases",
        "summary": "\n".join(lines),
        "plot1_bar": {
            "title": "Inter-Batch Silhouette per Chemical (low = stable reference)",
            "labels": [k for k, _ in sorted_sil],
            "values": [v for _, v in sorted_sil],
        },
        "plot2_bar": {
            "title": "Non-Ref Cross-Batch k-NN Accuracy (%)",
            "labels": [
                "Uncorr",
                f"High ({high_ref[:6]})",
                f"Hampel ({low_ref[:6]})",
                f"Med7 ({low_ref[:6]})",
                "Dual Ratio",
                "Dual Shift",
            ],
            "values": [
                res_none[1],
                res_high_hampel[1],
                res_low_hampel[1],
                res_low_median[1],
                res_dual_hampel[1],
                res_shift_hampel[1],
            ],
        },
    }


# ==============================================================================
# P7: Regresi campuran gas (NH3/H2)
# ==============================================================================
def run_p7_nh3_h2(datasets_root: str | os.PathLike[str], engine: str = "python") -> dict[str, Any]:
    """Dual-target Ridge regression, Jackknife+ & regime uncertainty, and multi-seed MC robustness."""
    recs = loaders.load_nh3_h2(datasets_root)
    rust_mod = _use_rust(engine)

    def _extract_nh_feats(X_mat: np.ndarray) -> np.ndarray:
        feat = []
        for c in range(X_mat.shape[1]):
            if rust_mod is not None:
                lp, area = rust_mod.p7_mixture_features_channel(X_mat[:, c].tolist(), 21, 2)
            else:
                lp, area = p7_mixture_features_channel(X_mat[:, c], 21, 2)
            feat.extend([lp, area])
        return np.asarray(feat, dtype=float)

    X_base = np.ascontiguousarray(np.vstack([_extract_nh_feats(r.X) for r in recs]), dtype=np.float64)
    Y = np.ascontiguousarray([[r.metadata["nh3_ppm"], r.metadata["h2_ppm"]] for r in recs], dtype=np.float64)

    loo = LeaveOneOut()
    preds = np.zeros_like(Y)
    if rust_mod is not None:
        for tr, te in loo.split(X_base):
            preds[te] = rust_mod.ml_ridge_predict(X_base[tr], Y[tr], X_base[te], 1.0)
    else:
        reg = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
        for tr, te in loo.split(X_base):
            preds[te] = reg.fit(X_base[tr], Y[tr]).predict(X_base[te])

    abs_res_nh3 = np.abs(preds[:, 0] - Y[:, 0])
    abs_res_h2 = np.abs(preds[:, 1] - Y[:, 1])
    # 95% conformal/Jackknife quantile prediction bound & regime heteroscedasticity
    pi95_nh3 = float(np.quantile(abs_res_nh3, 0.95))
    pi95_h2 = float(np.quantile(abs_res_h2, 0.95))
    r2_nh3 = float(r2_score(Y[:, 0], preds[:, 0]))
    r2_h2 = float(r2_score(Y[:, 1], preds[:, 1]))
    rmse_nh3 = float(np.sqrt(mean_squared_error(Y[:, 0], preds[:, 0])))
    rmse_h2 = float(np.sqrt(mean_squared_error(Y[:, 1], preds[:, 1])))
    mae_nh3 = float(mean_absolute_error(Y[:, 0], preds[:, 0]))
    mae_h2 = float(mean_absolute_error(Y[:, 1], preds[:, 1]))

    mean_ppm = 0.5 * (Y[:, 0] + Y[:, 1])
    low_m = mean_ppm < 50.0
    mid_m = (mean_ppm >= 50.0) & (mean_ppm <= 150.0)
    hi_m = mean_ppm > 150.0
    reg_err = [
        float(np.sqrt(mean_squared_error(Y[m], preds[m]))) if m.any() else 0.0
        for m in (low_m, mid_m, hi_m)
    ]

    # Multi-seed Monte Carlo (10 seeds) noise & bidirectional sensitivity drift test
    rng = np.random.default_rng(77)
    pert_levels = [0.0, 0.02, 0.05, 0.10, 0.15, 0.20]
    noise_mean, noise_std = [], []
    drift_up_curve, drift_dn_curve = [], []
    n_mc = 10

    # Pre-fit 35 LOO models for clean speed
    loo_models = []
    for tr, te in loo.split(X_base):
        m_fit = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(X_base[tr], Y[tr])
        loo_models.append((int(te[0]), m_fit))

    for lvl in pert_levels:
        if lvl == 0.0:
            base_rmse = float(np.sqrt(mean_squared_error(Y, preds)))
            noise_mean.append(base_rmse)
            noise_std.append(0.0)
            drift_up_curve.append(base_rmse)
            drift_dn_curve.append(base_rmse)
        else:
            mc_vals = []
            for _ in range(n_mc):
                p_n = np.zeros_like(Y)
                for idx_te, m_fit in loo_models:
                    xn = recs[idx_te].X + rng.normal(0.0, lvl, size=recs[idx_te].X.shape)
                    p_n[idx_te] = m_fit.predict(_extract_nh_feats(xn)[None, :])[0]
                mc_vals.append(float(np.sqrt(mean_squared_error(Y, p_n))))
            noise_mean.append(float(np.mean(mc_vals)))
            noise_std.append(float(np.std(mc_vals)))

            p_up = np.zeros_like(Y)
            p_dn = np.zeros_like(Y)
            for idx_te, m_fit in loo_models:
                raw_x = recs[idx_te].X
                p_up[idx_te] = m_fit.predict(_extract_nh_feats(raw_x * (1.0 + lvl) + 0.5 * lvl)[None, :])[0]
                p_dn[idx_te] = m_fit.predict(_extract_nh_feats(raw_x * (1.0 - 0.5 * lvl))[None, :])[0]
            drift_up_curve.append(float(np.sqrt(mean_squared_error(Y, p_up))))
            drift_dn_curve.append(float(np.sqrt(mean_squared_error(Y, p_dn))))

    lines = [
        "P7. NH3/H2 Ridge LOO Uncertainty & 10-Seed Noise/Drift Stress Test",
        f"NH3: R^2={r2_nh3:.4f}, RMSE={rmse_nh3:.2f}, MAE={mae_nh3:.2f}, 95% LOO PI=+/-{pi95_nh3:.1f} ppm",
        f"H2 : R^2={r2_h2:.4f}, RMSE={rmse_h2:.2f}, MAE={mae_h2:.2f}, 95% LOO PI=+/-{pi95_h2:.1f} ppm",
        f"Regime RMSE (Low<50 / Mid / High>150 ppm): {reg_err[0]:.1f} / {reg_err[1]:.1f} / {reg_err[2]:.1f} ppm",
        "Stress Test (Combined RMSE ppm vs perturbation level):",
    ]
    for lv, nm, ns, du, dd in zip(pert_levels, noise_mean, noise_std, drift_up_curve, drift_dn_curve):
        lines.append(f"  {lv*100:3.0f}%: Noise={nm:4.1f}+/-{ns:3.1f} | Drift+={du:5.1f} | Drift-={dd:5.1f} ppm")

    return {
        "project": "P7",
        "title": "P7: NH3/H2 Uncertainty & Noise/Drift Robustness",
        "summary": "\n".join(lines),
        "plot1_scatter": {
            "title": "True vs Predicted Concentration (ppm, LOO CV)",
            "xLabel": "true concentration (ppm)",
            "yLabel": "predicted (ppm)",
            "xs": np.concatenate([Y[:, 0], Y[:, 1]]).tolist(),
            "ys": np.concatenate([preds[:, 0], preds[:, 1]]).tolist(),
            "labels": ["NH3"] * len(Y) + ["H2"] * len(Y),
        },
        "plot2": {
            "title": "RMSE under Synthetic Noise (10-MC) & Bidirectional Drift",
            "xLabel": "perturbation level (sigma / fractional drift)",
            "yLabel": "combined RMSE (ppm)",
            "xs": pert_levels,
            "ys1": noise_mean,
            "ys2": drift_up_curve,
            "ys3": drift_dn_curve,
            "label1": "Noise (10-seed mean)",
            "label2": "Gain Drift +",
            "label3": "Decay Drift -",
        },
    }


# ==============================================================================
# P8: Fusi gas dan NIR dengan cuplikan tidak seragam (fruit)
# ==============================================================================
def run_p8_fruit(datasets_root: str | os.PathLike[str], engine: str = "python") -> dict[str, Any]:
    """Compare Naive Global vs Session-Segmented MOS-NIR alignment under 5-Fold GroupKFold."""
    fruit_recs = loaders.load_fruit(datasets_root)
    rust_mod = _use_rust(engine)

    samples: dict[tuple[str, str], dict[str, loaders.Recording]] = {}
    for r in fruit_recs:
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

    X_mos_global, X_mos_seg, X_nir_list, y_list, g_list = [], [], [], [], []
    session_counts = []
    skipped_other = 0
    apple1_t_mos, apple1_dt_mos = [], []

    for gi, ((comm, sname), sdict) in enumerate(sorted(samples.items())):
        if not {"mq4", "mq135", "tgs2602", "as7263"}.issubset(sdict.keys()):
            continue
        r_mq4 = sdict["mq4"]
        r_mq135 = sdict["mq135"]
        r_tgs = sdict["tgs2602"]
        r_nir = sdict["as7263"]

        if len(r_mq4.time) > 1 and comm == "Apple" and sname == "apple1":
            apple1_t_mos = (r_mq4.time[1:] / 3600.0).tolist()
            apple1_dt_mos = (np.diff(r_mq4.time) / 60.0).tolist()

        nir_t = r_nir.time.tolist()
        if rust_mod is not None:
            v4_a, s4_a, n_sess = rust_mod.segment_and_interp_mos(r_mq4.time.tolist(), r_mq4.X[:, 0].tolist(), nir_t, 1800.0)
            v135_a, s135_a, _ = rust_mod.segment_and_interp_mos(r_mq135.time.tolist(), r_mq135.X[:, 0].tolist(), nir_t, 1800.0)
            vtgs_a, stgs_a, _ = rust_mod.segment_and_interp_mos(r_tgs.time.tolist(), r_tgs.X[:, 0].tolist(), nir_t, 1800.0)
        else:
            v4_a, s4_a, n_sess = segment_and_interp_mos(r_mq4.time, r_mq4.X[:, 0], nir_t, 1800.0)
            v135_a, s135_a, _ = segment_and_interp_mos(r_mq135.time, r_mq135.X[:, 0], nir_t, 1800.0)
            vtgs_a, stgs_a, _ = segment_and_interp_mos(r_tgs.time, r_tgs.X[:, 0], nir_t, 1800.0)

        v4_g = np.interp(nir_t, r_mq4.time, r_mq4.X[:, 0])
        v135_g = np.interp(nir_t, r_mq135.time, r_mq135.X[:, 0])
        vtgs_g = np.interp(nir_t, r_tgs.time, r_tgs.X[:, 0])

        if len(r_mq4.time) > 1:
            session_counts.append(int(n_sess))

        nir_lbls = r_nir.metadata["labels_series"]
        for row_i in range(len(r_nir.time)):
            lbl_norm = _norm_ripeness(nir_lbls[row_i])
            if lbl_norm == "Other":
                skipped_other += 1
                continue
            nir_vec = r_nir.X[row_i].astype(float)
            nir_sum = float(np.sum(nir_vec)) or 1.0
            nir_norm = nir_vec / nir_sum

            X_mos_global.append([float(v4_g[row_i]), float(v135_g[row_i]), float(vtgs_g[row_i])])
            X_mos_seg.append([float(v4_a[row_i]), float(v135_a[row_i]), float(vtgs_a[row_i]), float(s4_a[row_i]), float(s135_a[row_i]), float(stgs_a[row_i])])
            X_nir_list.append(np.concatenate([nir_vec, nir_norm]))
            y_list.append(lbl_norm)
            g_list.append(gi)

    Xg = np.asarray(X_mos_global, dtype=float)
    X_mos = np.asarray(X_mos_seg, dtype=float)
    X_nir = np.asarray(X_nir_list, dtype=float)
    X_fus_global = np.hstack([Xg, X_nir])
    X_fus = np.hstack([X_mos, X_nir])
    y = np.asarray(y_list)
    g = np.asarray(g_list)

    gkf = GroupKFold(n_splits=5)
    lda = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
    knn = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))

    def _gcv(Xf: np.ndarray) -> tuple[float, float]:
        al, ak = [], []
        for tr, te in gkf.split(Xf, y, g):
            al.append(accuracy_score(y[te], lda.fit(Xf[tr], y[tr]).predict(Xf[te])) * 100.0)
            ak.append(accuracy_score(y[te], knn.fit(Xf[tr], y[tr]).predict(Xf[te])) * 100.0)
        return float(np.mean(al)), float(np.mean(ak))

    res_gmos = _gcv(Xg)
    res_mos = _gcv(X_mos)
    res_nir = _gcv(X_nir)
    res_gfus = _gcv(X_fus_global)
    res_fus = _gcv(X_fus)

    lines = [
        f"P8. Irregular MOS+NIR Alignment ({len(samples)} fruits, {len(y)} NIR pts, skipped={skipped_other})",
        f"Mean segmented MOS sessions/sample (gap > 30 min): {np.mean(session_counts):.1f}",
        "5-Fold GroupKFold Accuracy (zero leakage across physical fruits):",
        f"  Global Interp MOS only      : LDA {res_gmos[0]:5.1f}% | k-NN {res_gmos[1]:5.1f}%",
        f"  Session-Seg MOS + slope     : LDA {res_mos[0]:5.1f}% | k-NN {res_mos[1]:5.1f}%",
        f"  NIR only (6-ch + norm)      : LDA {res_nir[0]:5.1f}% | k-NN {res_nir[1]:5.1f}%",
        f"  Fusion Global MOS + NIR     : LDA {res_gfus[0]:5.1f}% | k-NN {res_gfus[1]:5.1f}%",
        f"  Fusion Session-Seg MOS+NIR  : LDA {res_fus[0]:5.1f}% | k-NN {res_fus[1]:5.1f}%",
    ]

    return {
        "project": "P8",
        "title": "P8: Irregular MOS + NIR Session Segmentation & Fusion",
        "summary": "\n".join(lines),
        "plot1": {
            "title": "Apple1 MQ4 Inter-Sample Gap dt (min) Showing Session Breaks",
            "xLabel": "time (h)",
            "yLabel": "dt (min)",
            "xs": apple1_t_mos,
            "ys1": [],
            "ys2": apple1_dt_mos,
            "label2": "dt (min)",
        },
        "plot2_bar": {
            "title": "5-Fold GroupKFold Ripeness Accuracy (LDA %)",
            "labels": ["Global MOS", "Seg MOS", "NIR Only", "Global Fusion", "Seg Fusion"],
            "values": [res_gmos[0], res_mos[0], res_nir[0], res_gfus[0], res_fus[0]],
        },
    }


def run_project(
    project_id: str,
    datasets_root: str | os.PathLike[str],
    engine: str = "python",
) -> dict[str, Any]:
    """Dispatch P1-P8 by ID using either 'python' or 'rust' DSP engine."""
    pid = project_id.strip().upper()
    dispatch = {
        "P1": run_p1_beef,
        "P2": run_p2_pork,
        "P3": run_p3_explosives,
        "P4": run_p4_polymer,
        "P5": run_p5_ob,
        "P6": run_p6_calibration,
        "P7": run_p7_nh3_h2,
        "P8": run_p8_fruit,
    }
    if pid not in dispatch:
        raise ValueError(f"Unknown project ID: {project_id!r}")
    out = dispatch[pid](datasets_root, engine=engine)
    out["engine"] = "rust" if _use_rust(engine) is not None else "python"
    return out
