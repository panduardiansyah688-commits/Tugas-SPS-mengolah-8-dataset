"""Signal processing pipeline chaining baseline, filtering, spectrum, and features."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from . import dsp


def _ensure_odd_ge3(size: int) -> int:
    s = max(3, int(size))
    return s + 1 if s % 2 == 0 else s


def _linear_apply(b: np.ndarray, a: np.ndarray, x: np.ndarray, zero_phase: bool) -> np.ndarray:
    if zero_phase:
        return dsp.filtfilt(b, a, x)
    return dsp.lfilter(b, a, x)


def run(
    x: np.ndarray,
    fs: float = 1.0,
    baseline: str = "none",
    n_base: int = 10,
    filt: str = "butter_lowpass",
    size: int = 21,
    cutoff: float = 0.1,
    order: int = 4,
    sigma: float = 3.0,
    zero_phase: bool = True,
    win: str = "hann",
    backend: str = "python",
) -> dict[str, Any]:
    """Run the full e-nose signal processing pipeline on a 1D sensor signal."""
    x_arr = np.asarray(x, dtype=float)
    if len(x_arr) == 0:
        raise ValueError("Empty signal")
    fs_safe = float(fs) if fs > 0 else 1.0

    if backend == "rust":
        import enose_dsp

        out = enose_dsp.run_pipeline(
            np.ascontiguousarray(x_arr, dtype=np.float64),
            fs_safe,
            baseline,
            int(n_base),
            filt,
            int(size),
            float(cutoff),
            int(order),
            float(sigma),
            bool(zero_phase),
            win,
        )
        for key in ("time", "base", "filt", "spec_f", "spec_x", "spec_y", "resp_f", "resp_db"):
            out[key] = np.asarray(out[key], dtype=float)
        return out

    if backend != "python":
        raise ValueError(f"Unsupported backend: {backend!r}")

    t0 = time.perf_counter()
    dt = 1.0 / fs_safe
    t_axis = np.arange(len(x_arr), dtype=float) * dt
    base = dsp.baseline_correct(x_arr, n_base=int(n_base), mode=baseline)

    nyq = 0.5 * fs_safe
    frac = max(0.01, min(0.98, float(cutoff)))
    fc = frac * nyq
    fk = filt.strip().lower()

    n_resp = 256
    taps_b = 1
    taps_a = 1

    if fk == "none":
        filtered = base.copy()
        resp_f = np.linspace(0.0, nyq, n_resp, endpoint=False)
        resp_db = np.zeros(n_resp, dtype=float)
    elif fk == "moving_average":
        m = max(1, int(size))
        b = dsp.moving_average_kernel(m)
        a = np.array([1.0], dtype=float)
        taps_b = len(b)
        if zero_phase:
            filtered = dsp.filtfilt(b, a, base)
        else:
            pad = dsp._odd_symmetric_pad(base, (m - 1) // 2)
            half = (m - 1) // 2
            filtered = dsp.convolve(pad, b, mode="same")[half : half + len(base)]
        resp_f, H = dsp.freqz(b, a, n=n_resp, fs=fs_safe)
        scale = 40.0 if zero_phase else 20.0
        resp_db = scale * np.log10(np.maximum(np.abs(H), 1e-12))
    elif fk == "gaussian":
        sig = max(0.2, float(sigma))
        b = dsp.gaussian_kernel(sig)
        a = np.array([1.0], dtype=float)
        taps_b = len(b)
        filtered = _linear_apply(b, a, base, zero_phase)
        resp_f, H = dsp.freqz(b, a, n=n_resp, fs=fs_safe)
        scale = 40.0 if zero_phase else 20.0
        resp_db = scale * np.log10(np.maximum(np.abs(H), 1e-12))
    elif fk == "savgol":
        k = _ensure_odd_ge3(size)
        p = min(2, k - 1)
        b = dsp.savgol_coeffs(k, p, deriv=0, delta=dt)
        a = np.array([1.0], dtype=float)
        taps_b = len(b)
        if zero_phase:
            filtered = dsp.filtfilt(b, a, base)
        else:
            pad = dsp._odd_symmetric_pad(base, (k - 1) // 2)
            filtered = dsp.convolve(pad, b, mode="valid")
        resp_f, H = dsp.freqz(b, a, n=n_resp, fs=fs_safe)
        scale = 40.0 if zero_phase else 20.0
        resp_db = scale * np.log10(np.maximum(np.abs(H), 1e-12))
    elif fk == "fir_lowpass":
        k = _ensure_odd_ge3(size)
        b = dsp.fir_design(k, fc, fs=fs_safe, kind="lowpass", win="hamming")
        a = np.array([1.0], dtype=float)
        taps_b = len(b)
        filtered = _linear_apply(b, a, base, zero_phase)
        resp_f, H = dsp.freqz(b, a, n=n_resp, fs=fs_safe)
        scale = 40.0 if zero_phase else 20.0
        resp_db = scale * np.log10(np.maximum(np.abs(H), 1e-12))
    elif fk == "fir_highpass":
        k = _ensure_odd_ge3(size)
        b = dsp.fir_design(k, fc, fs=fs_safe, kind="highpass", win="hamming")
        a = np.array([1.0], dtype=float)
        taps_b = len(b)
        filtered = _linear_apply(b, a, base, zero_phase)
        resp_f, H = dsp.freqz(b, a, n=n_resp, fs=fs_safe)
        scale = 40.0 if zero_phase else 20.0
        resp_db = scale * np.log10(np.maximum(np.abs(H), 1e-12))
    elif fk == "fir_bandpass":
        k = _ensure_odd_ge3(size)
        f1 = max(0.005 * nyq, 0.75 * fc)
        f2 = max(f1 + 0.01 * nyq, min(0.98 * nyq, 1.25 * fc))
        b = dsp.fir_design(k, (f1, f2), fs=fs_safe, kind="bandpass", win="hamming")
        a = np.array([1.0], dtype=float)
        taps_b = len(b)
        filtered = _linear_apply(b, a, base, zero_phase)
        resp_f, H = dsp.freqz(b, a, n=n_resp, fs=fs_safe)
        scale = 40.0 if zero_phase else 20.0
        resp_db = scale * np.log10(np.maximum(np.abs(H), 1e-12))
    elif fk == "fir_bandstop":
        k = _ensure_odd_ge3(size)
        f1 = max(0.005 * nyq, 0.75 * fc)
        f2 = max(f1 + 0.01 * nyq, min(0.98 * nyq, 1.25 * fc))
        b = dsp.fir_design(k, (f1, f2), fs=fs_safe, kind="bandstop", win="hamming")
        a = np.array([1.0], dtype=float)
        taps_b = len(b)
        filtered = _linear_apply(b, a, base, zero_phase)
        resp_f, H = dsp.freqz(b, a, n=n_resp, fs=fs_safe)
        scale = 40.0 if zero_phase else 20.0
        resp_db = scale * np.log10(np.maximum(np.abs(H), 1e-12))
    elif fk == "butter_lowpass":
        ord_n = max(1, min(8, int(order)))
        b, a = dsp.butter(ord_n, fc, fs=fs_safe, kind="lowpass")
        taps_b, taps_a = len(b), len(a)
        filtered = _linear_apply(b, a, base, zero_phase)
        resp_f, H = dsp.freqz(b, a, n=n_resp, fs=fs_safe)
        scale = 40.0 if zero_phase else 20.0
        resp_db = scale * np.log10(np.maximum(np.abs(H), 1e-12))
    elif fk == "butter_highpass":
        ord_n = max(1, min(8, int(order)))
        b, a = dsp.butter(ord_n, fc, fs=fs_safe, kind="highpass")
        taps_b, taps_a = len(b), len(a)
        filtered = _linear_apply(b, a, base, zero_phase)
        resp_f, H = dsp.freqz(b, a, n=n_resp, fs=fs_safe)
        scale = 40.0 if zero_phase else 20.0
        resp_db = scale * np.log10(np.maximum(np.abs(H), 1e-12))
    elif fk == "median":
        k = _ensure_odd_ge3(size)
        taps_b = k
        filtered = dsp.median_filter(base, k=k)
        resp_f = np.linspace(0.0, nyq, n_resp, endpoint=False)
        resp_db = np.zeros(n_resp, dtype=float)
    elif fk == "hampel":
        k = _ensure_odd_ge3(size)
        ns = max(0.5, float(sigma))
        taps_b = k
        filtered = dsp.hampel(base, k=k, nsigma=ns)
        resp_f = np.linspace(0.0, nyq, n_resp, endpoint=False)
        resp_db = np.zeros(n_resp, dtype=float)
    else:
        raise ValueError(f"Unsupported filter type: {filt!r}")

    spec_f, spec_x = dsp.magnitude_spectrum(base, fs=fs_safe, win=win)
    _, spec_y = dsp.magnitude_spectrum(filtered, fs=fs_safe, win=win)
    features = dsp.response_features(filtered, dt=dt)

    var_f = float(np.var(filtered))
    mse = float(np.mean((base - filtered) ** 2))
    if mse > 1e-24 and var_f > 0.0:
        snr_db = float(10.0 * np.log10(var_f / mse))
    elif mse <= 1e-24:
        snr_db = float("inf")
    else:
        snr_db = 0.0

    compute_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "time": t_axis,
        "base": base,
        "filt": filtered,
        "spec_f": spec_f,
        "spec_x": spec_x,
        "spec_y": spec_y,
        "resp_f": resp_f,
        "resp_db": resp_db,
        "features": features,
        "snr_db": snr_db,
        "taps_b": taps_b,
        "taps_a": taps_a,
        "compute_ms": compute_ms,
    }
