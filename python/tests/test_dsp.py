"""Cross-language verification tests: NumPy vs SciPy/NumPy and Rust vs Python (Section 6.4)."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pytest
from scipy import ndimage, signal

ROOT_DIR = Path(__file__).resolve().parents[2]
PYTHON_DIR = ROOT_DIR / "python"
if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

from enose_sps import backend, dsp, pipeline  # noqa: E402

try:
    import enose_dsp  # noqa: E402
except ImportError:
    enose_dsp = None  # type: ignore[assignment]

requires_rust = pytest.mark.skipif(enose_dsp is None, reason="Ekstensi Rust enose_dsp belum dikompilasi (opsional)")


RNG = np.random.default_rng(42)


def _test_signal(n: int = 256) -> np.ndarray:
    t = np.linspace(0.0, 20.0, n, endpoint=False)
    sig = 10.0 + 5.0 * np.sin(2.0 * np.pi * 0.12 * t) + 1.2 * np.cos(2.0 * np.pi * 0.35 * t)
    sig += 0.25 * RNG.standard_normal(n)
    return sig


# --- 1. NumPy vs SciPy / NumPy ---

@pytest.mark.parametrize("mode", ["full", "same", "valid"])
def test_convolve_modes(mode: str) -> None:
    x = RNG.standard_normal(85)
    h = RNG.standard_normal(11)
    got = dsp.convolve(x, h, mode=mode)
    exp = np.convolve(x, h, mode=mode)
    np.testing.assert_allclose(got, exp, rtol=1e-5, atol=1e-8)


def test_dft_vs_numpy() -> None:
    x = RNG.standard_normal(45) + 0.5j * RNG.standard_normal(45)
    np.testing.assert_allclose(dsp.dft(x), np.fft.fft(x), rtol=1e-5, atol=1e-8)


@pytest.mark.parametrize("n,nfft", [(64, None), (60, 64), (60, 1024), (128, 128)])
def test_fft_and_ifft(n: int, nfft: int | None) -> None:
    x = RNG.standard_normal(n)
    got = dsp.fft(x, nfft=nfft)
    exp = np.fft.fft(x, n=nfft if nfft is not None else 1 << (n - 1).bit_length())
    np.testing.assert_allclose(got, exp, rtol=1e-5, atol=1e-8)
    rec = dsp.ifft(got)
    np.testing.assert_allclose(rec[:n].real, x, rtol=1e-5, atol=1e-8)


def test_goertzel_vs_fft() -> None:
    x = RNG.standard_normal(128)
    X = np.fft.fft(x)
    for k in [0, 3, 17, 64]:
        np.testing.assert_allclose(dsp.goertzel(x, k), X[k], rtol=1e-5, atol=1e-8)


@pytest.mark.parametrize("name", ["rect", "hann", "hamming", "blackman"])
def test_windows(name: str) -> None:
    N = 61
    got = dsp.window(name, N)
    if name == "rect":
        exp = np.ones(N)
    elif name == "hann":
        exp = np.hanning(N)
    elif name == "hamming":
        exp = np.hamming(N)
    else:
        exp = np.blackman(N)
    np.testing.assert_allclose(got, exp, rtol=1e-5, atol=1e-8)


@pytest.mark.parametrize(
    "kind,cutoff",
    [("lowpass", 0.15), ("highpass", 0.2), ("bandpass", (0.1, 0.3)), ("bandstop", (0.12, 0.28))],
)
def test_firwin_vs_scipy(kind: str, cutoff: float | tuple[float, float]) -> None:
    numtaps = 41
    fs = 1.0
    got = dsp.fir_design(numtaps, cutoff, fs=fs, kind=kind, win="hamming")
    pass_zero = kind in ("lowpass", "bandstop")
    exp = signal.firwin(numtaps, cutoff, window="hamming", pass_zero=pass_zero, fs=fs)
    np.testing.assert_allclose(got, exp, rtol=1e-5, atol=1e-8)


@pytest.mark.parametrize("order", [1, 2, 4, 5])
@pytest.mark.parametrize("kind", ["lowpass", "highpass"])
def test_butter_vs_scipy(order: int, kind: str) -> None:
    fc = 0.12
    fs = 1.0
    b, a = dsp.butter(order, fc, fs=fs, kind=kind)
    bs, as_ = signal.butter(order, fc, btype=kind, fs=fs)
    np.testing.assert_allclose(b, bs, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(a, as_, rtol=1e-5, atol=1e-8)


def test_lfilter_and_zi_vs_scipy() -> None:
    b, a = dsp.butter(4, 0.08, fs=1.0, kind="lowpass")
    x = _test_signal(200)
    np.testing.assert_allclose(dsp.lfilter(b, a, x), signal.lfilter(b, a, x), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(dsp.lfilter_zi(b, a), signal.lfilter_zi(b, a), rtol=1e-5, atol=1e-8)


def test_filtfilt_vs_scipy() -> None:
    b, a = dsp.butter(4, 0.05, fs=1.0, kind="lowpass")
    x = _test_signal(250)
    np.testing.assert_allclose(dsp.filtfilt(b, a, x), signal.filtfilt(b, a, x), rtol=1e-5, atol=1e-8)


def test_savgol_vs_scipy() -> None:
    x = _test_signal(150)
    for deriv in (0, 1):
        c_got = dsp.savgol_coeffs(11, 2, deriv=deriv, delta=2.0)
        c_exp = signal.savgol_coeffs(11, 2, deriv=deriv, delta=2.0, use="conv")
        np.testing.assert_allclose(c_got, c_exp, rtol=1e-5, atol=1e-8)
        # Interior points match scipy exactly
        y_got = dsp.savgol_filter(x, 11, 2, deriv=deriv, delta=2.0)
        y_exp = signal.savgol_filter(x, 11, 2, deriv=deriv, delta=2.0)
        np.testing.assert_allclose(y_got[6:-6], y_exp[6:-6], rtol=1e-5, atol=1e-8)


def test_median_vs_scipy() -> None:
    x = _test_signal(120)
    x[30] = 50.0
    got = dsp.median_filter(x, k=7)
    exp = ndimage.median_filter(x, size=7, mode="nearest")
    np.testing.assert_allclose(got, exp, rtol=1e-5, atol=1e-8)


def test_welch_vs_scipy() -> None:
    x = _test_signal(512)
    fs = 2.0
    w_arr = dsp.window("hann", 128)
    f_got, p_got = dsp.welch(x, fs=fs, nperseg=128, noverlap=64, win="hann")
    f_exp, p_exp = signal.welch(x, fs=fs, window=w_arr, nperseg=128, noverlap=64, detrend="constant", scaling="density")
    np.testing.assert_allclose(f_got, f_exp, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(p_got, p_exp, rtol=1e-5, atol=1e-8)


# --- 2. Rust vs Python parity ---

@requires_rust
def test_rust_vs_python_conv_and_savgol() -> None:
    x = _test_signal(160)
    h = dsp.gaussian_kernel(2.5)
    for mode in ("full", "same", "valid"):
        np.testing.assert_allclose(enose_dsp.convolve(x.tolist(), h.tolist(), mode), dsp.convolve(x, h, mode), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.moving_average_kernel(15), dsp.moving_average_kernel(15), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.gaussian_kernel(3.0), dsp.gaussian_kernel(3.0), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.savgol_filter(x.tolist(), 11, 2, 1, 2.0), dsp.savgol_filter(x, 11, 2, 1, 2.0), rtol=1e-5, atol=1e-8)
    l_py, r_py = dsp.xcorr(x, x[20:60])
    l_rs, r_rs = enose_dsp.xcorr(x.tolist(), x[20:60].tolist())
    np.testing.assert_array_equal(l_rs, l_py)
    np.testing.assert_allclose(r_rs, r_py, rtol=1e-5, atol=1e-8)


@requires_rust
def test_rust_vs_python_spectral() -> None:
    x = _test_signal(256)
    np.testing.assert_allclose(enose_dsp.dft(x[:40].tolist()), dsp.dft(x[:40]), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.fft(x[:60].tolist(), 256), dsp.fft(x[:60], 256), rtol=1e-5, atol=1e-8)
    X = dsp.fft(x, 256)
    np.testing.assert_allclose(enose_dsp.ifft(X.tolist()), dsp.ifft(X), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.goertzel(x.tolist(), 12), dsp.goertzel(x, 12), rtol=1e-5, atol=1e-8)
    f_py, p_py = dsp.welch(x, fs=1.0, nperseg=64, noverlap=32, win="hann")
    f_rs, p_rs = enose_dsp.welch(x.tolist(), 1.0, 64, 32, "hann")
    np.testing.assert_allclose(f_rs, f_py, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(p_rs, p_py, rtol=1e-5, atol=1e-8)
    sf_py, st_py, s_py = dsp.stft(x, fs=1.0, win="hann", nperseg=64, noverlap=48)
    sf_rs, st_rs, s_rs = enose_dsp.stft(x.tolist(), 1.0, "hann", 64, 48)
    np.testing.assert_allclose(sf_rs, sf_py, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(st_rs, st_py, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(np.asarray(s_rs), s_py, rtol=1e-5, atol=1e-8)


@requires_rust
def test_rust_vs_python_filters_and_features() -> None:
    x = _test_signal(200)
    x[50] = -80.0
    x[120] = 95.0
    for kind, cutoff in [("lowpass", 0.15), ("highpass", 0.2), ("bandpass", (0.1, 0.3)), ("bandstop", (0.12, 0.28))]:
        np.testing.assert_allclose(
            enose_dsp.fir_design(41, cutoff, 1.0, kind, "hamming"),
            dsp.fir_design(41, cutoff, fs=1.0, kind=kind, win="hamming"),
            rtol=1e-5,
            atol=1e-8,
        )
    b, a = dsp.butter(4, 0.08, fs=1.0, kind="lowpass")
    b_rs, a_rs = enose_dsp.butter(4, 0.08, 1.0, "lowpass")
    np.testing.assert_allclose(b_rs, b, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(a_rs, a, rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.lfilter(b.tolist(), a.tolist(), x.tolist()), dsp.lfilter(b, a, x), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.filtfilt(b.tolist(), a.tolist(), x.tolist()), dsp.filtfilt(b, a, x), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.median_filter(x.tolist(), 7), dsp.median_filter(x, 7), rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(enose_dsp.hampel(x.tolist(), 9, 3.0), dsp.hampel(x, 9, 3.0), rtol=1e-5, atol=1e-8)
    for bmode in ("none", "difference", "relative", "fractional"):
        np.testing.assert_allclose(enose_dsp.baseline_correct(x.tolist(), 10, bmode), dsp.baseline_correct(x, 10, bmode), rtol=1e-5, atol=1e-8)
    f_py = dsp.response_features(x, dt=0.5)
    f_rs = enose_dsp.response_features(x.tolist(), 0.5)
    for k, v in f_py.items():
        np.testing.assert_allclose(f_rs[k], v, rtol=1e-5, atol=1e-8)


# --- 3. Full pipeline parity across 9 filters x zero_phase ---

@pytest.mark.parametrize(
    "filt",
    [
        "moving_average",
        "gaussian",
        "savgol",
        "fir_lowpass",
        "fir_highpass",
        "fir_bandpass",
        "fir_bandstop",
        "butter_lowpass",
        "butter_highpass",
        "median",
        "hampel",
    ],
)
@requires_rust
@pytest.mark.parametrize("zero_phase", [True, False])
def test_pipeline_python_vs_rust(filt: str, zero_phase: bool) -> None:
    x = _test_signal(220)
    py_be = backend.get_backend("python")
    rs_be = backend.get_backend("rust")
    res_py = py_be.run(x, fs=1.0, baseline="difference", n_base=10, filt=filt, size=15, cutoff=0.15, order=4, sigma=2.5, zero_phase=zero_phase, win="hann")
    res_rs = rs_be.run(x, fs=1.0, baseline="difference", n_base=10, filt=filt, size=15, cutoff=0.15, order=4, sigma=2.5, zero_phase=zero_phase, win="hann")

    np.testing.assert_allclose(res_rs["filt"], res_py["filt"], rtol=1e-5, atol=1e-8)
    np.testing.assert_allclose(res_rs["spec_y"], res_py["spec_y"], rtol=1e-5, atol=1e-8)
    # Compare magnitude response only above -150 dB floor (Section 6.4)
    mask = res_py["resp_db"] > -150.0
    np.testing.assert_allclose(res_rs["resp_db"][mask], res_py["resp_db"][mask], rtol=1e-4, atol=1e-5)
    for k, v in res_py["features"].items():
        np.testing.assert_allclose(res_rs["features"][k], v, rtol=1e-5, atol=1e-8)
