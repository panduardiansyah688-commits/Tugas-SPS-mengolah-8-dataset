"""Unified compute backend abstraction for Python (NumPy) and Rust (PyO3)."""

from __future__ import annotations

from typing import Any

import numpy as np

from . import dsp, pipeline


class PythonBackend:
    """Pure Python/NumPy compute backend."""

    name = "python"
    display_name = "Python (NumPy)"

    def run(
        self,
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
    ) -> dict[str, Any]:
        return pipeline.run(
            x,
            fs=fs,
            baseline=baseline,
            n_base=n_base,
            filt=filt,
            size=size,
            cutoff=cutoff,
            order=order,
            sigma=sigma,
            zero_phase=zero_phase,
            win=win,
            backend="python",
        )

    def convolve(self, x: np.ndarray, h: np.ndarray, mode: str = "full") -> np.ndarray:
        return dsp.convolve(x, h, mode=mode)

    def fft(self, x: np.ndarray, nfft: int | None = None) -> np.ndarray:
        return dsp.fft(x, nfft=nfft)

    def dft(self, x: np.ndarray) -> np.ndarray:
        return dsp.dft(x)

    def lfilter(self, b: np.ndarray, a: np.ndarray, x: np.ndarray) -> np.ndarray:
        return dsp.lfilter(b, a, x)

    def filtfilt(self, b: np.ndarray, a: np.ndarray, x: np.ndarray) -> np.ndarray:
        return dsp.filtfilt(b, a, x)

    def median_filter(self, x: np.ndarray, k: int = 5) -> np.ndarray:
        return dsp.median_filter(x, k=k)

    def hampel(self, x: np.ndarray, k: int = 9, nsigma: float = 3.0) -> np.ndarray:
        return dsp.hampel(x, k=k, nsigma=nsigma)


class RustBackend:
    """Compiled Rust compute backend bridged via PyO3 (enose_dsp)."""

    name = "rust"
    display_name = "Rust (PyO3)"

    def __init__(self) -> None:
        import enose_dsp

        self._mod = enose_dsp

    def run(
        self,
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
    ) -> dict[str, Any]:
        return pipeline.run(
            x,
            fs=fs,
            baseline=baseline,
            n_base=n_base,
            filt=filt,
            size=size,
            cutoff=cutoff,
            order=order,
            sigma=sigma,
            zero_phase=zero_phase,
            win=win,
            backend="rust",
        )

    def convolve(self, x: np.ndarray, h: np.ndarray, mode: str = "full") -> np.ndarray:
        return np.asarray(
            self._mod.convolve(
                np.ascontiguousarray(x, dtype=np.float64),
                np.ascontiguousarray(h, dtype=np.float64),
                mode,
            ),
            dtype=float,
        )

    def fft(self, x: np.ndarray, nfft: int | None = None) -> np.ndarray:
        return np.asarray(self._mod.fft(np.ascontiguousarray(x, dtype=np.complex128), nfft), dtype=np.complex128)

    def dft(self, x: np.ndarray) -> np.ndarray:
        return np.asarray(self._mod.dft(np.ascontiguousarray(x, dtype=np.complex128)), dtype=np.complex128)

    def lfilter(self, b: np.ndarray, a: np.ndarray, x: np.ndarray) -> np.ndarray:
        return np.asarray(
            self._mod.lfilter(
                np.ascontiguousarray(b, dtype=np.float64),
                np.ascontiguousarray(a, dtype=np.float64),
                np.ascontiguousarray(x, dtype=np.float64),
            ),
            dtype=float,
        )

    def filtfilt(self, b: np.ndarray, a: np.ndarray, x: np.ndarray) -> np.ndarray:
        return np.asarray(
            self._mod.filtfilt(
                np.ascontiguousarray(b, dtype=np.float64),
                np.ascontiguousarray(a, dtype=np.float64),
                np.ascontiguousarray(x, dtype=np.float64),
            ),
            dtype=float,
        )

    def median_filter(self, x: np.ndarray, k: int = 5) -> np.ndarray:
        return np.asarray(self._mod.median_filter(np.ascontiguousarray(x, dtype=np.float64), int(k)), dtype=float)

    def hampel(self, x: np.ndarray, k: int = 9, nsigma: float = 3.0) -> np.ndarray:
        return np.asarray(
            self._mod.hampel(np.ascontiguousarray(x, dtype=np.float64), int(k), float(nsigma)),
            dtype=float,
        )


def get_backend(name: str = "python") -> PythonBackend | RustBackend:
    """Return a backend instance matching 'python' or 'rust'."""
    key = name.strip().lower()
    if key.startswith("python"):
        return PythonBackend()
    if key.startswith("rust"):
        return RustBackend()
    raise ValueError(f"Unknown backend: {name!r}")
