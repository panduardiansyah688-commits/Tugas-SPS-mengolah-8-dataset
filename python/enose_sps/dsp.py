"""Pure Python/NumPy DSP algorithms implemented from first principles."""

from __future__ import annotations

import math
import numpy as np


def convolve(x: np.ndarray, h: np.ndarray, mode: str = "full") -> np.ndarray:
    """Direct linear convolution via shift-and-add (Algorithm 1 / Code 2.1)."""
    x = np.asarray(x, dtype=float)
    h = np.asarray(h, dtype=float)
    n, m = len(x), len(h)
    if n == 0 or m == 0:
        return np.array([], dtype=float)
    y = np.zeros(n + m - 1, dtype=float)
    for k in range(m):
        y[k : k + n] += h[k] * x
    if mode == "full":
        return y
    if mode == "same":
        s = (m - 1) // 2
        return y[s : s + n]
    if mode == "valid":
        if n < m:
            raise ValueError("For 'valid' mode, len(x) must be >= len(h)")
        return y[m - 1 : n]
    raise ValueError(f"Unsupported convolution mode: {mode!r}")


def moving_average_kernel(M: int) -> np.ndarray:
    """Uniform moving-average kernel of length M."""
    if M < 1:
        raise ValueError("M must be >= 1")
    return np.full(int(M), 1.0 / float(M), dtype=float)


def gaussian_kernel(sigma: float, radius: int | None = None) -> np.ndarray:
    """Normalized discrete Gaussian smoothing kernel."""
    if sigma <= 0:
        raise ValueError("sigma must be > 0")
    r = max(1, int(math.ceil(3.0 * sigma))) if radius is None else int(radius)
    if r < 1:
        raise ValueError("radius must be >= 1")
    k = np.arange(-r, r + 1, dtype=float)
    h = np.exp(-0.5 * (k / float(sigma)) ** 2)
    h /= h.sum()
    return h


def savgol_coeffs(
    window_length: int,
    polyorder: int,
    deriv: int = 0,
    delta: float = 1.0,
) -> np.ndarray:
    """Savitzky-Golay FIR coefficients in convolution order (Eqs. 2.3-2.4)."""
    w = int(window_length)
    p = int(polyorder)
    d = int(deriv)
    if w < 1 or w % 2 == 0:
        raise ValueError("window_length must be a positive odd integer")
    if p < 0 or p >= w:
        raise ValueError("polyorder must satisfy 0 <= polyorder < window_length")
    if d < 0:
        raise ValueError("deriv must be >= 0")
    if delta <= 0:
        raise ValueError("delta must be > 0")
    if d > p:
        return np.zeros(w, dtype=float)

    m = (w - 1) // 2
    k = np.arange(-m, m + 1, dtype=float)
    # Vandermonde matrix A[i, j] = k[i]^j
    A = np.vander(k, N=p + 1, increasing=True)
    ATA = A.T @ A
    e_d = np.zeros(p + 1, dtype=float)
    e_d[d] = 1.0
    alpha = np.linalg.solve(ATA, e_d)
    # h_dot = A @ alpha; reverse for convolution order
    h_dot = (A @ alpha) * (math.factorial(d) / (float(delta) ** d))
    return h_dot[::-1].copy()


def _odd_symmetric_pad(x: np.ndarray, padlen: int) -> np.ndarray:
    """Extend signal using odd symmetry: x[-k] = 2*x[0] - x[k] (Section 2.1.1)."""
    x = np.asarray(x, dtype=float)
    if padlen <= 0:
        return x.copy()
    n = len(x)
    if n <= 1:
        return np.full(n + 2 * padlen, x[0] if n == 1 else 0.0, dtype=float)
    if padlen >= n:
        # Repeat reflection safely for very short signals
        left = np.array([2.0 * x[0] - x[min(k, n - 1)] for k in range(padlen, 0, -1)], dtype=float)
        right = np.array([2.0 * x[-1] - x[max(0, n - 1 - k)] for k in range(1, padlen + 1)], dtype=float)
    else:
        left = 2.0 * x[0] - x[1 : padlen + 1][::-1]
        right = 2.0 * x[-1] - x[-padlen - 1 : -1][::-1]
    return np.concatenate([left, x, right])


def savgol_filter(
    x: np.ndarray,
    window_length: int,
    polyorder: int,
    deriv: int = 0,
    delta: float = 1.0,
) -> np.ndarray:
    """Apply Savitzky-Golay smoothing or derivative with odd-symmetric edge extension."""
    x = np.asarray(x, dtype=float)
    h = savgol_coeffs(window_length, polyorder, deriv=deriv, delta=delta)
    m = (int(window_length) - 1) // 2
    padded = _odd_symmetric_pad(x, m)
    return convolve(padded, h, mode="valid")


def xcorr(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Normalized cross-correlation r_xy[lag] = sum_n x[n+lag]*y[n] / (||x|| ||y||)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) == 0 or len(y) == 0:
        return np.array([], dtype=int), np.array([], dtype=float)
    raw = convolve(x, y[::-1], mode="full")
    denom = float(np.linalg.norm(x) * np.linalg.norm(y))
    r = raw / denom if denom > 0.0 else np.zeros_like(raw)
    lags = np.arange(-(len(y) - 1), len(x), dtype=int)
    return lags, r


def dft(x: np.ndarray) -> np.ndarray:
    """Direct N-point Discrete Fourier Transform (Eq. 3.1)."""
    x = np.asarray(x, dtype=np.complex128)
    n = len(x)
    if n == 0:
        return np.array([], dtype=np.complex128)
    idx = np.arange(n, dtype=np.int64)
    kn = np.outer(idx, idx) % n
    W = np.exp(-2j * np.pi * kn / n)
    return W @ x


def _is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def fft(x: np.ndarray, nfft: int | None = None) -> np.ndarray:
    """Iterative Cooley-Tukey radix-2 DIT FFT (Algorithm 2), with zero padding."""
    x_arr = np.asarray(x, dtype=np.complex128)
    if nfft is None:
        n = 1 if len(x_arr) <= 1 else 1 << (len(x_arr) - 1).bit_length()
    else:
        n = int(nfft)
        if n <= 0:
            raise ValueError("nfft must be > 0")

    buf = np.zeros(n, dtype=np.complex128)
    copy_len = min(len(x_arr), n)
    buf[:copy_len] = x_arr[:copy_len]

    if n == 1:
        return buf
    if not _is_power_of_two(n):
        return dft(buf)

    bits = n.bit_length() - 1
    # Bit-reversal permutation
    idx = np.arange(n, dtype=np.int64)
    rev = np.zeros(n, dtype=np.int64)
    for b in range(bits):
        rev = (rev << 1) | ((idx >> b) & 1)
    buf = buf[rev]

    # log2(N) butterfly stages
    size = 2
    while size <= n:
        half = size // 2
        twiddles = np.exp(-2j * np.pi * np.arange(half) / size)
        for start in range(0, n, size):
            top = buf[start : start + half].copy()
            bot = buf[start + half : start + size] * twiddles
            buf[start : start + half] = top + bot
            buf[start + half : start + size] = top - bot
        size *= 2
    return buf


def ifft(X: np.ndarray) -> np.ndarray:
    """Inverse DFT/FFT via conjugation identity."""
    X_arr = np.asarray(X, dtype=np.complex128)
    n = len(X_arr)
    if n == 0:
        return np.array([], dtype=np.complex128)
    return np.conj(fft(np.conj(X_arr), nfft=n)) / float(n)


def goertzel(x: np.ndarray, k: float) -> complex:
    """Single-bin DFT via Goertzel second-order recursion (Eq. 3.5)."""
    x_arr = np.asarray(x, dtype=float)
    n = len(x_arr)
    if n == 0:
        return 0j
    w = 2.0 * math.pi * float(k) / float(n)
    coeff = 2.0 * math.cos(w)
    s1 = 0.0
    s2 = 0.0
    for xi in x_arr:
        s0 = float(xi) + coeff * s1 - s2
        s2 = s1
        s1 = s0
    s_n = coeff * s1 - s2
    twiddle = complex(math.cos(w), -math.sin(w))
    return complex(s_n) - twiddle * s1


def window(name: str, N: int) -> np.ndarray:
    """Generate analysis window: rect, hann, hamming, or blackman (Eqs. 3.6-3.8)."""
    n_len = int(N)
    if n_len < 1:
        raise ValueError("N must be >= 1")
    if n_len == 1:
        return np.ones(1, dtype=float)
    key = name.strip().lower()
    if key in ("rect", "rectangular", "boxcar"):
        return np.ones(n_len, dtype=float)
    n = np.arange(n_len, dtype=float)
    denom = float(n_len - 1)
    if key in ("hann", "hanning"):
        return 0.5 - 0.5 * np.cos(2.0 * np.pi * n / denom)
    if key == "hamming":
        return 0.54 - 0.46 * np.cos(2.0 * np.pi * n / denom)
    if key == "blackman":
        return (
            0.42
            - 0.5 * np.cos(2.0 * np.pi * n / denom)
            + 0.08 * np.cos(4.0 * np.pi * n / denom)
        )
    raise ValueError(f"Unsupported window name: {name!r}")


def magnitude_spectrum(
    x: np.ndarray,
    fs: float = 1.0,
    win: str = "hann",
) -> tuple[np.ndarray, np.ndarray]:
    """Single-sided amplitude spectrum (dB) of mean-centered windowed signal."""
    x_arr = np.asarray(x, dtype=float)
    n = len(x_arr)
    if n == 0:
        return np.array([], dtype=float), np.array([], dtype=float)
    w = window(win, n)
    w_sum = float(np.sum(w))
    xw = (x_arr - np.mean(x_arr)) * w
    spec = dft(xw) if not _is_power_of_two(n) else fft(xw, nfft=n)
    half = n // 2 + 1
    freqs = np.arange(half, dtype=float) * (float(fs) / float(n))
    mag = np.abs(spec[:half]) / (w_sum if w_sum > 0 else 1.0)
    if half > 2:
        end = half - 1 if n % 2 == 0 else half
        mag[1:end] *= 2.0
    mag_db = 20.0 * np.log10(np.maximum(mag, 1e-12))
    return freqs, mag_db


def periodogram(
    x: np.ndarray,
    fs: float = 1.0,
    win: str = "hann",
) -> tuple[np.ndarray, np.ndarray]:
    """One-sided windowed periodogram PSD (Eq. 3.9)."""
    x_arr = np.asarray(x, dtype=float)
    n = len(x_arr)
    if n == 0:
        return np.array([], dtype=float), np.array([], dtype=float)
    w = window(win, n)
    xw = (x_arr - np.mean(x_arr)) * w
    spec = fft(xw, nfft=n) if _is_power_of_two(n) else dft(xw)
    half = n // 2 + 1
    freqs = np.arange(half, dtype=float) * (float(fs) / float(n))
    denom = float(fs) * float(np.sum(w**2))
    psd = (np.abs(spec[:half]) ** 2) / denom
    if n % 2 == 0:
        if half > 2:
            psd[1:-1] *= 2.0
    else:
        if half > 1:
            psd[1:] *= 2.0
    return freqs, psd


def welch(
    x: np.ndarray,
    fs: float = 1.0,
    nperseg: int = 256,
    noverlap: int | None = None,
    win: str = "hann",
) -> tuple[np.ndarray, np.ndarray]:
    """Welch's averaged modified periodogram PSD."""
    x_arr = np.asarray(x, dtype=float)
    nperseg = min(int(nperseg), len(x_arr))
    if nperseg < 1:
        raise ValueError("Signal too short for Welch PSD")
    if noverlap is None:
        noverlap = nperseg // 2
    step = nperseg - int(noverlap)
    if step < 1:
        raise ValueError("noverlap must be < nperseg")

    w = window(win, nperseg)
    denom = float(fs) * float(np.sum(w**2))
    half = nperseg // 2 + 1
    freqs = np.arange(half, dtype=float) * (float(fs) / float(nperseg))
    acc = np.zeros(half, dtype=float)
    count = 0
    for start in range(0, len(x_arr) - nperseg + 1, step):
        seg = x_arr[start : start + nperseg]
        seg_w = (seg - np.mean(seg)) * w
        spec = fft(seg_w, nfft=nperseg) if _is_power_of_two(nperseg) else dft(seg_w)
        p = (np.abs(spec[:half]) ** 2) / denom
        if nperseg % 2 == 0:
            if half > 2:
                p[1:-1] *= 2.0
        else:
            if half > 1:
                p[1:] *= 2.0
        acc += p
        count += 1
    if count == 0:
        return freqs, acc
    return freqs, acc / float(count)


def stft(
    x: np.ndarray,
    fs: float = 1.0,
    win: str = "hann",
    nperseg: int = 128,
    noverlap: int | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Short-Time Fourier Transform (Eq. 3.10). Returns (freqs, times, S)."""
    x_arr = np.asarray(x, dtype=float)
    nperseg = int(nperseg)
    if noverlap is None:
        noverlap = nperseg // 2
    hop = nperseg - int(noverlap)
    if hop < 1:
        raise ValueError("noverlap must be < nperseg")

    w = window(win, nperseg)
    half = nperseg // 2 + 1
    freqs = np.arange(half, dtype=float) * (float(fs) / float(nperseg))
    starts = list(range(0, max(0, len(x_arr) - nperseg + 1), hop))
    times = np.array([(s + nperseg / 2.0) / float(fs) for s in starts], dtype=float)
    S = np.zeros((half, len(starts)), dtype=np.complex128)
    use_fft = _is_power_of_two(nperseg)
    for col, s in enumerate(starts):
        frame = x_arr[s : s + nperseg] * w
        spec = fft(frame, nfft=nperseg) if use_fft else dft(frame)
        S[:, col] = spec[:half]
    return freqs, times, S


def _ideal_lp_kernel(numtaps: int, cutoff: float, fs: float) -> np.ndarray:
    M = numtaps - 1
    fc_norm = 2.0 * float(cutoff) / float(fs)
    n = np.arange(numtaps, dtype=float)
    return fc_norm * np.sinc(fc_norm * (n - 0.5 * M))


def fir_design(
    numtaps: int,
    cutoff: float | tuple[float, float] | list[float],
    fs: float = 1.0,
    kind: str = "lowpass",
    win: str = "hamming",
) -> np.ndarray:
    """Windowed-sinc FIR filter design (Section 4.2), matching scipy.signal.firwin."""
    numtaps = int(numtaps)
    if numtaps < 1:
        raise ValueError("numtaps must be >= 1")
    kind_l = kind.strip().lower()
    if kind_l in ("highpass", "bandstop") and numtaps % 2 == 0:
        raise ValueError(f"numtaps must be odd for {kind_l} FIR filter")

    w = window(win, numtaps)
    M = numtaps - 1
    mid = M // 2

    if kind_l == "lowpass":
        fc = float(cutoff)  # type: ignore[arg-type]
        if not (0.0 < fc < fs / 2.0):
            raise ValueError("cutoff must be in (0, fs/2)")
        h = _ideal_lp_kernel(numtaps, fc, fs) * w
        h /= np.sum(h)
        return h

    if kind_l == "highpass":
        fc = float(cutoff)  # type: ignore[arg-type]
        if not (0.0 < fc < fs / 2.0):
            raise ValueError("cutoff must be in (0, fs/2)")
        h_lp = _ideal_lp_kernel(numtaps, fc, fs) * w
        # Note: spectral inversion on windowed LP
        h = -h_lp
        h[mid] += 1.0
        # Normalize at Nyquist (omega = pi -> (-1)^n)
        gain_nyq = float(np.sum(h * ((-1.0) ** np.arange(numtaps))))
        h /= gain_nyq
        return h

    if kind_l in ("bandpass", "bandstop"):
        if isinstance(cutoff, (int, float)):
            raise ValueError(f"{kind_l} requires (f1, f2) cutoff tuple")
        f1, f2 = float(cutoff[0]), float(cutoff[1])
        if not (0.0 < f1 < f2 < fs / 2.0):
            raise ValueError("cutoff must satisfy 0 < f1 < f2 < fs/2")
        h_lp1 = _ideal_lp_kernel(numtaps, f1, fs)
        h_lp2 = _ideal_lp_kernel(numtaps, f2, fs)
        if kind_l == "bandpass":
            h = (h_lp2 - h_lp1) * w
            f_center = 0.5 * (f1 + f2)
            omega_c = 2.0 * np.pi * f_center / float(fs)
            gain = float(np.abs(np.sum(h * np.exp(-1j * omega_c * np.arange(numtaps)))))
            h /= gain
            return h
        else:
            h = -(h_lp2 - h_lp1) * w
            h[mid] += 1.0
            h /= float(np.sum(h))
            return h

    raise ValueError(f"Unsupported FIR filter kind: {kind!r}")


def butter(
    order: int,
    cutoff: float,
    fs: float = 1.0,
    kind: str = "lowpass",
) -> tuple[np.ndarray, np.ndarray]:
    """IIR Butterworth filter via bilinear transform with prewarping (Eqs. 4.3-4.5)."""
    order = int(order)
    if order < 1:
        raise ValueError("order must be >= 1")
    fc = float(cutoff)
    fs = float(fs)
    if not (0.0 < fc < fs / 2.0):
        raise ValueError("cutoff must satisfy 0 < cutoff < fs/2")
    kind_l = kind.strip().lower()
    if kind_l not in ("lowpass", "highpass"):
        raise ValueError(f"Unsupported Butterworth kind: {kind!r}")

    fs2 = 2.0 * fs
    omega_c = 2.0 * math.pi * fc / fs
    wc = fs2 * math.tan(0.5 * omega_c)

    k = np.arange(1, order + 1, dtype=float)
    proto = np.exp(1j * np.pi * (2.0 * k + order - 1.0) / (2.0 * order))

    if kind_l == "lowpass":
        p_s = wc * proto
        z_d = np.full(order, -1.0 + 0j)
    else:
        p_s = wc / proto
        z_d = np.full(order, 1.0 + 0j)

    p_d = (fs2 + p_s) / (fs2 - p_s)
    # Build monic polynomials in z^-1: prod(1 - r * z^-1) == np.poly(roots)
    b = np.real(np.poly(z_d)).astype(float)
    a = np.real(np.poly(p_d)).astype(float)

    if kind_l == "lowpass":
        gain = float(np.sum(a) / np.sum(b))
    else:
        alt = (-1.0) ** np.arange(order + 1)
        gain = float(np.sum(a * alt) / np.sum(b * alt))
    b = b * gain
    return b, a


def lfilter_zi(b: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Steady-state initial condition z_ss for unit step input (Section 4.5.1)."""
    b = np.asarray(b, dtype=float)
    a = np.asarray(a, dtype=float)
    if a[0] == 0.0:
        raise ValueError("a[0] must be non-zero")
    b = b / a[0]
    a = a / a[0]
    n = max(len(a), len(b))
    if n <= 1:
        return np.array([], dtype=float)
    if len(b) < n:
        b = np.pad(b, (0, n - len(b)))
    if len(a) < n:
        a = np.pad(a, (0, n - len(a)))

    # (I - A^T) z = b[1:] - a[1:] * b[0]
    m = n - 1
    I_minus_AT = np.eye(m, dtype=float)
    I_minus_AT[:, 0] += a[1:]
    for i in range(m - 1):
        I_minus_AT[i, i + 1] -= 1.0
    rhs = b[1:] - a[1:] * b[0]
    return np.linalg.solve(I_minus_AT, rhs)


def lfilter(
    b: np.ndarray,
    a: np.ndarray,
    x: np.ndarray,
    zi: np.ndarray | None = None,
) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
    """Direct Form II Transposed IIR/FIR difference equation (Eqs. 4.6-4.8)."""
    b = np.asarray(b, dtype=float)
    a = np.asarray(a, dtype=float)
    x_arr = np.asarray(x, dtype=float)
    if a[0] == 0.0:
        raise ValueError("a[0] must be non-zero")
    b = b / a[0]
    a = a / a[0]

    n = max(len(b), len(a))
    if len(b) < n:
        b = np.pad(b, (0, n - len(b)))
    if len(a) < n:
        a = np.pad(a, (0, n - len(a)))

    y = np.empty(len(x_arr), dtype=float)
    if n == 1:
        y[:] = b[0] * x_arr
        return (y, np.array([], dtype=float)) if zi is not None else y

    z = np.zeros(n - 1, dtype=float) if zi is None else np.asarray(zi, dtype=float).copy()
    if len(z) != n - 1:
        raise ValueError(f"zi length must be {n - 1}, got {len(z)}")

    for i, xi in enumerate(x_arr):
        yi = b[0] * xi + z[0]
        for k in range(1, n - 1):
            z[k - 1] = b[k] * xi + z[k] - a[k] * yi
        z[n - 2] = b[n - 1] * xi - a[n - 1] * yi
        y[i] = yi

    if zi is not None:
        return y, z
    return y


def filtfilt(b: np.ndarray, a: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Zero-phase forward-backward filter with odd-symmetric padding and lfilter_zi."""
    b = np.asarray(b, dtype=float)
    a = np.asarray(a, dtype=float)
    x_arr = np.asarray(x, dtype=float)
    ntaps = max(len(a), len(b))
    padlen = 3 * ntaps
    if len(x_arr) <= padlen:
        padlen = max(0, len(x_arr) - 1)
    if len(x_arr) < 2:
        return x_arr.copy()

    ext = _odd_symmetric_pad(x_arr, padlen)
    zi = lfilter_zi(b, a)

    y_fwd, _ = lfilter(b, a, ext, zi=zi * ext[0])
    y_rev = y_fwd[::-1]
    y_bwd, _ = lfilter(b, a, y_rev, zi=zi * y_rev[0])
    out = y_bwd[::-1]
    return out[padlen : padlen + len(x_arr)].copy()


def freqz(
    b: np.ndarray,
    a: np.ndarray,
    n: int = 512,
    fs: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Frequency response H(e^{j omega}) evaluated on [0, fs/2)."""
    b = np.asarray(b, dtype=float)
    a = np.asarray(a, dtype=float)
    freqs = np.linspace(0.0, float(fs) / 2.0, int(n), endpoint=False)
    omega = 2.0 * np.pi * freqs / float(fs)
    z_inv_b = np.exp(-1j * np.outer(omega, np.arange(len(b))))
    z_inv_a = np.exp(-1j * np.outer(omega, np.arange(len(a))))
    H = (z_inv_b @ b) / (z_inv_a @ a)
    return freqs, H


def median_filter(x: np.ndarray, k: int = 5) -> np.ndarray:
    """1D sliding median filter with edge clamping."""
    x_arr = np.asarray(x, dtype=float)
    k = int(k)
    if k < 1 or k % 2 == 0:
        raise ValueError("k must be a positive odd integer")
    n = len(x_arr)
    if n == 0 or k == 1:
        return x_arr.copy()
    hw = k // 2
    padded = np.pad(x_arr, hw, mode="edge")
    out = np.empty(n, dtype=float)
    for i in range(n):
        out[i] = float(np.median(padded[i : i + k]))
    return out


def hampel(x: np.ndarray, k: int = 9, nsigma: float = 3.0) -> np.ndarray:
    """Hampel outlier filter using sliding median and 1.4826 * MAD (Eq. 4.9)."""
    x_arr = np.asarray(x, dtype=float)
    k = int(k)
    if k < 1 or k % 2 == 0:
        raise ValueError("k must be a positive odd integer")
    n = len(x_arr)
    if n == 0 or k == 1:
        return x_arr.copy()
    hw = k // 2
    padded = np.pad(x_arr, hw, mode="edge")
    out = x_arr.copy()
    thresh_scale = float(nsigma) * 1.4826
    for i in range(n):
        win_slice = padded[i : i + k]
        med = float(np.median(win_slice))
        mad = float(np.median(np.abs(win_slice - med)))
        if abs(x_arr[i] - med) > thresh_scale * mad:
            out[i] = med
    return out


def baseline_correct(
    x: np.ndarray,
    n_base: int = 10,
    mode: str = "none",
) -> np.ndarray:
    """Baseline manipulation: none, difference, relative, or fractional."""
    x_arr = np.asarray(x, dtype=float)
    if len(x_arr) == 0:
        return x_arr.copy()
    mode_l = mode.strip().lower()
    if mode_l == "none":
        return x_arr.copy()
    nb = max(1, min(int(n_base), len(x_arr)))
    y0 = float(np.mean(x_arr[:nb]))
    if mode_l == "difference":
        return x_arr - y0
    if mode_l == "relative":
        return x_arr / y0 if abs(y0) > 1e-12 else x_arr - y0
    if mode_l == "fractional":
        return (x_arr - y0) / y0 if abs(y0) > 1e-12 else x_arr - y0
    raise ValueError(f"Unsupported baseline mode: {mode!r}")


def response_features(x: np.ndarray, dt: float = 1.0) -> dict[str, float]:
    """Extract 9 transient and spectral features from a 1D sensor signal (Section 5.1)."""
    y = np.asarray(x, dtype=float)
    n = len(y)
    if n == 0:
        return {
            "peak": 0.0,
            "t_peak": 0.0,
            "steady_state": 0.0,
            "area": 0.0,
            "max_slope": 0.0,
            "min_slope": 0.0,
            "rise_time_10_90": 0.0,
            "energy": 0.0,
            "spectral_centroid_bin": 0.0,
        }

    abs_y = np.abs(y)
    idx_peak = int(np.argmax(abs_y))
    peak = float(abs_y[idx_peak])
    t_peak = float(idx_peak) * float(dt)

    tail_n = max(1, n // 10)
    steady_state = float(np.mean(y[-tail_n:]))
    area = float(np.sum(0.5 * (y[:-1] + y[1:]) * float(dt))) if n > 1 else float(y[0] * dt)

    if n > 1:
        grad = np.gradient(y, float(dt))
        max_slope = float(np.max(grad))
        min_slope = float(np.min(grad))
    else:
        max_slope = 0.0
        min_slope = 0.0

    # 10% - 90% rise time up to peak
    if idx_peak == 0 or peak == 0.0:
        rise_time = 0.0
    else:
        y0 = abs_y[0]
        span = abs_y[idx_peak] - y0
        if span <= 1e-12:
            rise_time = 0.0
        else:
            lvl10 = y0 + 0.1 * span
            lvl90 = y0 + 0.9 * span
            sub = abs_y[: idx_peak + 1]
            idx10 = int(np.argmax(sub >= lvl10))
            idx90 = int(np.argmax(sub >= lvl90))
            rise_time = float(max(0, idx90 - idx10)) * float(dt)

    energy = float(np.sum(y**2))

    # Spectral centroid in FFT bins over 0..nfft//2 of zero-mean signal
    y_ac = y - float(np.mean(y))
    nfft = 1 if n <= 1 else 1 << (n - 1).bit_length()
    spec = fft(y_ac, nfft=nfft)
    half = nfft // 2 + 1
    mags = np.abs(spec[:half])
    mag_sum = float(np.sum(mags))
    if mag_sum > 1e-15:
        bins = np.arange(half, dtype=float)
        centroid = float(np.sum(bins * mags) / mag_sum)
    else:
        centroid = 0.0

    return {
        "peak": peak,
        "t_peak": t_peak,
        "steady_state": steady_state,
        "area": area,
        "max_slope": max_slope,
        "min_slope": min_slope,
        "rise_time_10_90": rise_time,
        "energy": energy,
        "spectral_centroid_bin": centroid,
    }
