use numpy::ndarray::{Array1, Array2};
use numpy::{
    Complex64, IntoPyArray, PyArray1, PyArray2, PyReadonlyArray1, PyReadonlyArray2,
    PyUntypedArrayMethods,
};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyComplex, PyDict};

use crate::complex::Complex;
use crate::conv::{self, Mode};
use crate::features;
use crate::filters;
use crate::ml;
use crate::pipeline;
use crate::projects;
use crate::spectral;

fn err(msg: String) -> PyErr {
    PyValueError::new_err(msg)
}

/// Zero-copy 1D float64 input supporting contiguous NumPy arrays and Python sequence fallbacks.
enum FloatSeq<'py> {
    Array(PyReadonlyArray1<'py, f64>),
    Owned(Vec<f64>),
}

impl<'py> FloatSeq<'py> {
    fn as_slice(&mut self) -> &[f64] {
        if let FloatSeq::Array(arr) = self {
            if arr.as_slice().is_err() {
                let v: Vec<f64> = arr.as_array().iter().copied().collect();
                *self = FloatSeq::Owned(v);
            }
        }
        match self {
            FloatSeq::Array(arr) => arr.as_slice().unwrap(),
            FloatSeq::Owned(v) => v.as_slice(),
        }
    }
}

impl<'py> FromPyObject<'py> for FloatSeq<'py> {
    fn extract_bound(ob: &Bound<'py, PyAny>) -> PyResult<Self> {
        if let Ok(arr) = ob.extract::<PyReadonlyArray1<'py, f64>>() {
            Ok(FloatSeq::Array(arr))
        } else {
            Ok(FloatSeq::Owned(ob.extract::<Vec<f64>>()?))
        }
    }
}

/// Zero-copy 1D int64 input supporting NumPy arrays and Python integer sequences.
enum IntSeq<'py> {
    Array(PyReadonlyArray1<'py, i64>),
    Owned(Vec<i64>),
}

impl<'py> IntSeq<'py> {
    fn as_slice(&mut self) -> &[i64] {
        if let IntSeq::Array(arr) = self {
            if arr.as_slice().is_err() {
                let v: Vec<i64> = arr.as_array().iter().copied().collect();
                *self = IntSeq::Owned(v);
            }
        }
        match self {
            IntSeq::Array(arr) => arr.as_slice().unwrap(),
            IntSeq::Owned(v) => v.as_slice(),
        }
    }
}

impl<'py> FromPyObject<'py> for IntSeq<'py> {
    fn extract_bound(ob: &Bound<'py, PyAny>) -> PyResult<Self> {
        if let Ok(arr) = ob.extract::<PyReadonlyArray1<'py, i64>>() {
            Ok(IntSeq::Array(arr))
        } else {
            Ok(IntSeq::Owned(ob.extract::<Vec<i64>>()?))
        }
    }
}

fn mat2_to_rowmajor(arr: &PyReadonlyArray2<'_, f64>) -> (Vec<f64>, usize, usize) {
    let shape = arr.shape();
    let rows = shape[0];
    let cols = shape[1];
    if let Ok(s) = arr.as_slice() {
        (s.to_vec(), rows, cols)
    } else {
        (arr.as_array().iter().copied().collect(), rows, cols)
    }
}

fn extract_complex_seq(obj: &Bound<'_, PyAny>) -> PyResult<Vec<Complex>> {
    if let Ok(arr) = obj.extract::<PyReadonlyArray1<'_, Complex64>>() {
        if let Ok(s) = arr.as_slice() {
            return Ok(s.iter().map(|c| Complex::new(c.re, c.im)).collect());
        }
        return Ok(arr.as_array().iter().map(|c| Complex::new(c.re, c.im)).collect());
    }
    if let Ok(arr) = obj.extract::<PyReadonlyArray1<'_, f64>>() {
        if let Ok(s) = arr.as_slice() {
            return Ok(s.iter().map(|&v| Complex::from(v)).collect());
        }
        return Ok(arr.as_array().iter().map(|&v| Complex::from(v)).collect());
    }
    let mut out = Vec::new();
    for item_res in obj.try_iter()? {
        let item = item_res?;
        if let Ok(v) = item.extract::<f64>() {
            out.push(Complex::from(v));
        } else if let Ok(c) = item.downcast::<PyComplex>() {
            out.push(Complex::new(c.real(), c.imag()));
        } else {
            let re = item.getattr("real")?.extract::<f64>()?;
            let im = item.getattr("imag")?.extract::<f64>()?;
            out.push(Complex::new(re, im));
        }
    }
    Ok(out)
}

fn to_pyarray1<'py>(py: Python<'py>, data: Vec<f64>) -> Bound<'py, PyArray1<f64>> {
    Array1::from_vec(data).into_pyarray(py)
}

fn to_pyarray1_i64<'py>(py: Python<'py>, data: Vec<i64>) -> Bound<'py, PyArray1<i64>> {
    Array1::from_vec(data).into_pyarray(py)
}

fn to_pyarray2<'py>(py: Python<'py>, data: Vec<f64>, rows: usize, cols: usize) -> PyResult<Bound<'py, PyArray2<f64>>> {
    let arr = Array2::from_shape_vec((rows, cols), data).map_err(|e| err(e.to_string()))?;
    Ok(arr.into_pyarray(py))
}

fn complex_vec_to_py<'py>(py: Python<'py>, data: &[Complex]) -> Bound<'py, PyArray1<Complex64>> {
    let vec: Vec<Complex64> = data.iter().map(|c| Complex64::new(c.re, c.im)).collect();
    Array1::from_vec(vec).into_pyarray(py)
}

#[pyfunction]
#[pyo3(signature = (x, h, mode = "full"))]
fn convolve<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    mut h: FloatSeq<'py>,
    mode: &str,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let m = Mode::parse(mode).map_err(err)?;
    let out = conv::convolve(x.as_slice(), h.as_slice(), m).map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
fn moving_average_kernel<'py>(py: Python<'py>, m: usize) -> PyResult<Bound<'py, PyArray1<f64>>> {
    Ok(to_pyarray1(py, conv::moving_average_kernel(m).map_err(err)?))
}

#[pyfunction]
#[pyo3(signature = (sigma, radius = None))]
fn gaussian_kernel<'py>(py: Python<'py>, sigma: f64, radius: Option<usize>) -> PyResult<Bound<'py, PyArray1<f64>>> {
    Ok(to_pyarray1(py, conv::gaussian_kernel(sigma, radius).map_err(err)?))
}

#[pyfunction]
#[pyo3(signature = (window_length, polyorder, deriv = 0, delta = 1.0))]
fn savgol_coeffs<'py>(
    py: Python<'py>,
    window_length: usize,
    polyorder: usize,
    deriv: usize,
    delta: f64,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    Ok(to_pyarray1(
        py,
        conv::savgol_coeffs(window_length, polyorder, deriv, delta).map_err(err)?,
    ))
}

#[pyfunction]
#[pyo3(signature = (x, window_length, polyorder, deriv = 0, delta = 1.0))]
fn savgol_filter<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    window_length: usize,
    polyorder: usize,
    deriv: usize,
    delta: f64,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = conv::savgol_filter(x.as_slice(), window_length, polyorder, deriv, delta).map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
fn xcorr<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    mut y: FloatSeq<'py>,
) -> (Bound<'py, PyArray1<i64>>, Bound<'py, PyArray1<f64>>) {
    let (lags, corr) = conv::xcorr(x.as_slice(), y.as_slice());
    (to_pyarray1_i64(py, lags), to_pyarray1(py, corr))
}

#[pyfunction]
fn dft<'py>(py: Python<'py>, x: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyArray1<Complex64>>> {
    let xc = extract_complex_seq(x)?;
    let res = spectral::dft(&xc);
    Ok(complex_vec_to_py(py, &res))
}

#[pyfunction]
#[pyo3(signature = (x, nfft = None))]
fn fft<'py>(
    py: Python<'py>,
    x: &Bound<'py, PyAny>,
    nfft: Option<usize>,
) -> PyResult<Bound<'py, PyArray1<Complex64>>> {
    let xc = extract_complex_seq(x)?;
    let res = spectral::fft(&xc, nfft).map_err(err)?;
    Ok(complex_vec_to_py(py, &res))
}

#[pyfunction]
fn ifft<'py>(py: Python<'py>, x: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyArray1<Complex64>>> {
    let xc = extract_complex_seq(x)?;
    let res = spectral::ifft(&xc).map_err(err)?;
    Ok(complex_vec_to_py(py, &res))
}

#[pyfunction]
fn goertzel<'py>(py: Python<'py>, mut x: FloatSeq<'py>, k: f64) -> Bound<'py, PyComplex> {
    let c = spectral::goertzel(x.as_slice(), k);
    PyComplex::from_doubles(py, c.re, c.im)
}

#[pyfunction]
fn window<'py>(py: Python<'py>, name: &str, n: usize) -> PyResult<Bound<'py, PyArray1<f64>>> {
    Ok(to_pyarray1(py, spectral::window(name, n).map_err(err)?))
}

#[pyfunction]
#[pyo3(signature = (x, fs = 1.0, win = "hann"))]
fn magnitude_spectrum<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    fs: f64,
    win: &str,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
    let (f, m) = spectral::magnitude_spectrum(x.as_slice(), fs, win).map_err(err)?;
    Ok((to_pyarray1(py, f), to_pyarray1(py, m)))
}

#[pyfunction]
#[pyo3(signature = (x, fs = 1.0, win = "hann"))]
fn periodogram<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    fs: f64,
    win: &str,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
    let (f, p) = spectral::periodogram(x.as_slice(), fs, win).map_err(err)?;
    Ok((to_pyarray1(py, f), to_pyarray1(py, p)))
}

#[pyfunction]
#[pyo3(signature = (x, fs = 1.0, nperseg = 256, noverlap = None, win = "hann"))]
fn welch<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    fs: f64,
    nperseg: usize,
    noverlap: Option<usize>,
    win: &str,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
    let (f, p) = spectral::welch(x.as_slice(), fs, nperseg, noverlap, win).map_err(err)?;
    Ok((to_pyarray1(py, f), to_pyarray1(py, p)))
}

#[pyfunction]
#[pyo3(signature = (x, fs = 1.0, win = "hann", nperseg = 128, noverlap = None))]
fn stft<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    fs: f64,
    win: &str,
    nperseg: usize,
    noverlap: Option<usize>,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>, Bound<'py, PyArray2<Complex64>>)> {
    let (freqs, times, s_mat) = spectral::stft(x.as_slice(), fs, win, nperseg, noverlap).map_err(err)?;
    let rows = s_mat.len();
    let cols = if rows > 0 { s_mat[0].len() } else { 0 };
    let flat: Vec<Complex64> = s_mat
        .into_iter()
        .flat_map(|row| row.into_iter().map(|c| Complex64::new(c.re, c.im)))
        .collect();
    let arr = Array2::from_shape_vec((rows, cols), flat).map_err(|e| err(e.to_string()))?;
    Ok((to_pyarray1(py, freqs), to_pyarray1(py, times), arr.into_pyarray(py)))
}

#[pyfunction]
#[pyo3(signature = (numtaps, cutoff, fs = 1.0, kind = "lowpass", win = "hamming"))]
fn fir_design<'py>(
    py: Python<'py>,
    numtaps: usize,
    cutoff: &Bound<'py, PyAny>,
    fs: f64,
    kind: &str,
    win: &str,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let cutoffs: Vec<f64> = if let Ok(v) = cutoff.extract::<f64>() {
        vec![v]
    } else {
        cutoff.extract::<Vec<f64>>()?
    };
    Ok(to_pyarray1(
        py,
        filters::fir_design(numtaps, &cutoffs, fs, kind, win).map_err(err)?,
    ))
}

#[pyfunction]
#[pyo3(signature = (order, cutoff, fs = 1.0, kind = "lowpass"))]
fn butter<'py>(
    py: Python<'py>,
    order: usize,
    cutoff: f64,
    fs: f64,
    kind: &str,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
    let (b, a) = filters::butter(order, cutoff, fs, kind).map_err(err)?;
    Ok((to_pyarray1(py, b), to_pyarray1(py, a)))
}

#[pyfunction]
fn lfilter_zi<'py>(
    py: Python<'py>,
    mut b: FloatSeq<'py>,
    mut a: FloatSeq<'py>,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    Ok(to_pyarray1(
        py,
        filters::lfilter_zi(b.as_slice(), a.as_slice()).map_err(err)?,
    ))
}

#[pyfunction]
#[pyo3(signature = (b, a, x, zi = None))]
fn lfilter<'py>(
    py: Python<'py>,
    mut b: FloatSeq<'py>,
    mut a: FloatSeq<'py>,
    mut x: FloatSeq<'py>,
    mut zi: Option<FloatSeq<'py>>,
) -> PyResult<Py<PyAny>> {
    let has_zi = zi.is_some();
    let (y, zf) = filters::lfilter_state(
        b.as_slice(),
        a.as_slice(),
        x.as_slice(),
        zi.as_mut().map(|z| z.as_slice()),
    )
    .map_err(err)?;
    if has_zi {
        Ok((to_pyarray1(py, y), to_pyarray1(py, zf))
            .into_pyobject(py)?
            .into_any()
            .unbind())
    } else {
        Ok(to_pyarray1(py, y).into_any().unbind())
    }
}

#[pyfunction]
fn filtfilt<'py>(
    py: Python<'py>,
    mut b: FloatSeq<'py>,
    mut a: FloatSeq<'py>,
    mut x: FloatSeq<'py>,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = filters::filtfilt(b.as_slice(), a.as_slice(), x.as_slice()).map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
#[pyo3(signature = (b, a, n = 512, fs = 1.0))]
fn freqz<'py>(
    py: Python<'py>,
    mut b: FloatSeq<'py>,
    mut a: FloatSeq<'py>,
    n: usize,
    fs: f64,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<Complex64>>)> {
    let (freqs, h) = filters::freqz(b.as_slice(), a.as_slice(), n, fs).map_err(err)?;
    Ok((to_pyarray1(py, freqs), complex_vec_to_py(py, &h)))
}

#[pyfunction]
#[pyo3(signature = (x, k = 5))]
fn median_filter<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    k: usize,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = filters::median_filter(x.as_slice(), k).map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
#[pyo3(signature = (x, k = 9, nsigma = 3.0))]
fn hampel<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    k: usize,
    nsigma: f64,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = filters::hampel(x.as_slice(), k, nsigma).map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
#[pyo3(signature = (x, n_base = 10, mode = "none"))]
fn baseline_correct<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    n_base: usize,
    mode: &str,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = features::baseline_correct(x.as_slice(), n_base, mode).map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
#[pyo3(signature = (x, dt = 1.0))]
fn response_features<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    dt: f64,
) -> PyResult<Bound<'py, PyDict>> {
    let f = features::response_features(x.as_slice(), dt);
    let d = PyDict::new(py);
    d.set_item("peak", f.peak)?;
    d.set_item("t_peak", f.t_peak)?;
    d.set_item("steady_state", f.steady_state)?;
    d.set_item("area", f.area)?;
    d.set_item("max_slope", f.max_slope)?;
    d.set_item("min_slope", f.min_slope)?;
    d.set_item("rise_time_10_90", f.rise_time_10_90)?;
    d.set_item("energy", f.energy)?;
    d.set_item("spectral_centroid_bin", f.spectral_centroid_bin)?;
    Ok(d)
}

#[pyfunction]
#[pyo3(signature = (x, fs = 1.0, baseline = "none", n_base = 10, filt = "butter_lowpass", size = 21, cutoff = 0.1, order = 4, sigma = 3.0, zero_phase = true, win = "hann"))]
#[allow(clippy::too_many_arguments)]
fn run_pipeline<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    fs: f64,
    baseline: &str,
    n_base: usize,
    filt: &str,
    size: usize,
    cutoff: f64,
    order: usize,
    sigma: f64,
    zero_phase: bool,
    win: &str,
) -> PyResult<Bound<'py, PyDict>> {
    let res = pipeline::run_pipeline(
        x.as_slice(),
        fs,
        baseline,
        n_base,
        filt,
        size,
        cutoff,
        order,
        sigma,
        zero_phase,
        win,
    )
    .map_err(err)?;
    let d = PyDict::new(py);
    d.set_item("time", to_pyarray1(py, res.time))?;
    d.set_item("base", to_pyarray1(py, res.base))?;
    d.set_item("filt", to_pyarray1(py, res.filt))?;
    d.set_item("spec_f", to_pyarray1(py, res.spec_f))?;
    d.set_item("spec_x", to_pyarray1(py, res.spec_x))?;
    d.set_item("spec_y", to_pyarray1(py, res.spec_y))?;
    d.set_item("resp_f", to_pyarray1(py, res.resp_f))?;
    d.set_item("resp_db", to_pyarray1(py, res.resp_db))?;
    let fdict = PyDict::new(py);
    fdict.set_item("peak", res.features.peak)?;
    fdict.set_item("t_peak", res.features.t_peak)?;
    fdict.set_item("steady_state", res.features.steady_state)?;
    fdict.set_item("area", res.features.area)?;
    fdict.set_item("max_slope", res.features.max_slope)?;
    fdict.set_item("min_slope", res.features.min_slope)?;
    fdict.set_item("rise_time_10_90", res.features.rise_time_10_90)?;
    fdict.set_item("energy", res.features.energy)?;
    fdict.set_item("spectral_centroid_bin", res.features.spectral_centroid_bin)?;
    d.set_item("features", fdict)?;
    d.set_item("snr_db", res.snr_db)?;
    d.set_item("taps_b", res.taps_b)?;
    d.set_item("taps_a", res.taps_a)?;
    d.set_item("compute_ms", res.compute_ms)?;
    Ok(d)
}

#[pyfunction]
#[pyo3(signature = (seq, target_cls, hold = 1))]
fn first_sustained_transition(mut seq: IntSeq<'_>, target_cls: i64, hold: usize) -> Option<usize> {
    projects::first_sustained_transition(seq.as_slice(), target_cls, hold)
}

#[pyfunction]
fn p1_filter_signal<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    mode: &str,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = projects::p1_filter_signal(x.as_slice(), mode).map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
#[pyo3(signature = (col, dt = 2.0))]
fn p2_time_features<'py>(py: Python<'py>, mut col: FloatSeq<'py>, dt: f64) -> Bound<'py, PyArray1<f64>> {
    to_pyarray1(py, projects::p2_time_features(col.as_slice(), dt))
}

#[pyfunction]
#[pyo3(signature = (col, nfft = 64, k_keep = 16))]
fn p2_fourier_features<'py>(
    py: Python<'py>,
    mut col: FloatSeq<'py>,
    nfft: usize,
    k_keep: usize,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = projects::p2_fourier_features(col.as_slice(), nfft, k_keep).map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
#[pyo3(signature = (col, dt = 2.0))]
fn p2_integral_features<'py>(py: Python<'py>, mut col: FloatSeq<'py>, dt: f64) -> Bound<'py, PyArray1<f64>> {
    to_pyarray1(py, projects::p2_integral_features(col.as_slice(), dt))
}

#[pyfunction]
#[pyo3(signature = (col, peak_thresh = 80.0))]
fn estimate_first_order_tau(mut col: FloatSeq<'_>, peak_thresh: f64) -> Option<f64> {
    projects::estimate_first_order_tau(col.as_slice(), peak_thresh)
}

#[pyfunction]
#[pyo3(signature = (col, tau, window_len = 11, polyorder = 2, dt = 1.0))]
fn first_order_compensate<'py>(
    py: Python<'py>,
    mut col: FloatSeq<'py>,
    tau: f64,
    window_len: usize,
    polyorder: usize,
    dt: f64,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = projects::first_order_compensate(col.as_slice(), tau, window_len, polyorder, dt).map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
fn p3_window_features_flat<'py>(
    py: Python<'py>,
    mut mat_flat: FloatSeq<'py>,
    n_rows: usize,
    n_cols: usize,
    t_obs: usize,
) -> Bound<'py, PyArray1<f64>> {
    to_pyarray1(
        py,
        projects::p3_window_features_flat(mat_flat.as_slice(), n_rows, n_cols, t_obs),
    )
}

#[pyfunction]
fn p3_early_features_flat<'py>(
    py: Python<'py>,
    mut mat_flat: FloatSeq<'py>,
    n_rows: usize,
    n_cols: usize,
    t_obs: usize,
) -> Bound<'py, PyArray1<f64>> {
    to_pyarray1(
        py,
        projects::p3_early_features_flat(mat_flat.as_slice(), n_rows, n_cols, t_obs),
    )
}

#[pyfunction]
#[pyo3(signature = (col, tau, window_len = 15, polyorder = 2, dt = 1.0, post_sg_win = 7))]
fn first_order_compensate_smooth<'py>(
    py: Python<'py>,
    mut col: FloatSeq<'py>,
    tau: f64,
    window_len: usize,
    polyorder: usize,
    dt: f64,
    post_sg_win: usize,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = projects::first_order_compensate_smooth(
        col.as_slice(),
        tau,
        window_len,
        polyorder,
        dt,
        post_sg_win,
    )
    .map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
#[pyo3(signature = (r_local, min_corr = 0.35, half_win = 25, min_gap = 55))]
fn detect_xcorr_peaks(
    mut r_local: FloatSeq<'_>,
    min_corr: f64,
    half_win: usize,
    min_gap: usize,
) -> Vec<usize> {
    projects::detect_xcorr_peaks(r_local.as_slice(), min_corr, half_win, min_gap)
}

#[pyfunction]
#[pyo3(signature = (col, win = 9, poly = 2, delta = 30.0, mad_mult = 4.0, min_gap = 50))]
fn detect_sg_onsets(
    mut col: FloatSeq<'_>,
    win: usize,
    poly: usize,
    delta: f64,
    mad_mult: f64,
    min_gap: usize,
) -> PyResult<Vec<usize>> {
    projects::detect_sg_onsets(col.as_slice(), win, poly, delta, mad_mult, min_gap).map_err(err)
}

#[pyfunction]
fn local_normalized_xcorr<'py>(
    py: Python<'py>,
    mut x: FloatSeq<'py>,
    mut tpl: FloatSeq<'py>,
) -> Bound<'py, PyArray1<f64>> {
    to_pyarray1(
        py,
        projects::local_normalized_xcorr(x.as_slice(), tpl.as_slice()),
    )
}

#[pyfunction]
#[pyo3(signature = (mat_flat, n_v, n_ch, win = 5, poly = 2, dv = 0.2, k_keep = 8))]
fn p5_voltage_features_flat<'py>(
    py: Python<'py>,
    mut mat_flat: FloatSeq<'py>,
    n_v: usize,
    n_ch: usize,
    win: usize,
    poly: usize,
    dv: f64,
    k_keep: usize,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
    let (a, b, c) =
        projects::p5_voltage_features_flat(mat_flat.as_slice(), n_v, n_ch, win, poly, dv, k_keep)
            .map_err(err)?;
    Ok((to_pyarray1(py, a), to_pyarray1(py, b), to_pyarray1(py, c)))
}

#[pyfunction]
#[pyo3(signature = (mat_flat, n_v, n_ch, win = 5, poly = 2, dv = 0.2, k_keep = 8, dft_win = "rect"))]
#[allow(clippy::too_many_arguments)]
fn p5_voltage_features_win_flat<'py>(
    py: Python<'py>,
    mut mat_flat: FloatSeq<'py>,
    n_v: usize,
    n_ch: usize,
    win: usize,
    poly: usize,
    dv: f64,
    k_keep: usize,
    dft_win: &str,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
    let (a, b, c) = projects::p5_voltage_features_win_flat(
        mat_flat.as_slice(),
        n_v,
        n_ch,
        win,
        poly,
        dv,
        k_keep,
        dft_win,
    )
    .map_err(err)?;
    Ok((to_pyarray1(py, a), to_pyarray1(py, b), to_pyarray1(py, c)))
}

#[pyfunction]
#[pyo3(signature = (col, sat_thresh = -1000.0))]
fn interpolate_bad_points<'py>(
    py: Python<'py>,
    mut col: FloatSeq<'py>,
    sat_thresh: f64,
) -> Bound<'py, PyArray1<f64>> {
    to_pyarray1(
        py,
        projects::interpolate_bad_points(col.as_slice(), sat_thresh),
    )
}

#[pyfunction]
#[pyo3(signature = (col, sat_thresh = -1000.0, despike_mode = "hampel", k = 9, nsigma = 3.0, sg_win = 11, n_base = 60))]
fn p6_clean_and_extract_channel<'py>(
    py: Python<'py>,
    mut col: FloatSeq<'py>,
    sat_thresh: f64,
    despike_mode: &str,
    k: usize,
    nsigma: f64,
    sg_win: usize,
    n_base: usize,
) -> PyResult<Bound<'py, PyArray1<f64>>> {
    let out = projects::p6_clean_and_extract_channel(
        col.as_slice(),
        sat_thresh,
        despike_mode,
        k,
        nsigma,
        sg_win,
        n_base,
    )
    .map_err(err)?;
    Ok(to_pyarray1(py, out))
}

#[pyfunction]
#[pyo3(signature = (col, sg_win = 21, sg_poly = 2))]
fn p7_mixture_features_channel(
    mut col: FloatSeq<'_>,
    sg_win: usize,
    sg_poly: usize,
) -> PyResult<(f64, f64)> {
    projects::p7_mixture_features_channel(col.as_slice(), sg_win, sg_poly).map_err(err)
}

#[pyfunction]
#[pyo3(signature = (t, v, target_times, max_gap_s = 1800.0))]
fn segment_and_interp_mos<'py>(
    py: Python<'py>,
    mut t: FloatSeq<'py>,
    mut v: FloatSeq<'py>,
    mut target_times: FloatSeq<'py>,
    max_gap_s: f64,
) -> (Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>, usize) {
    let (vals, slopes, nseg) = projects::segment_and_interp_mos(
        t.as_slice(),
        v.as_slice(),
        target_times.as_slice(),
        max_gap_s,
    );
    (to_pyarray1(py, vals), to_pyarray1(py, slopes), nseg)
}

// --- Pure Rust ML Algorithms (StandardScaler, PCA, k-NN, LDA, Ridge, Silhouette) ---

#[pyfunction]
fn ml_pca_2d<'py>(
    py: Python<'py>,
    x: PyReadonlyArray2<'py, f64>,
) -> PyResult<Bound<'py, PyArray2<f64>>> {
    let (flat, rows, cols) = mat2_to_rowmajor(&x);
    let proj = ml::pca_2d(&flat, rows, cols).map_err(err)?;
    to_pyarray2(py, proj, rows, 2)
}

#[pyfunction]
#[pyo3(signature = (train_x, train_y, test_x, k = 5))]
fn ml_knn_predict<'py>(
    py: Python<'py>,
    train_x: PyReadonlyArray2<'py, f64>,
    mut train_y: IntSeq<'py>,
    test_x: PyReadonlyArray2<'py, f64>,
    k: usize,
) -> PyResult<Bound<'py, PyArray1<i64>>> {
    let (xtr, n_tr, d) = mat2_to_rowmajor(&train_x);
    let (xte, n_te, d2) = mat2_to_rowmajor(&test_x);
    if d != d2 {
        return Err(err("Feature dimension mismatch in ml_knn_predict".into()));
    }
    let preds = ml::knn_predict(&xtr, train_y.as_slice(), &xte, n_tr, n_te, d, k).map_err(err)?;
    Ok(to_pyarray1_i64(py, preds))
}

#[pyfunction]
fn ml_lda_predict<'py>(
    py: Python<'py>,
    train_x: PyReadonlyArray2<'py, f64>,
    mut train_y: IntSeq<'py>,
    test_x: PyReadonlyArray2<'py, f64>,
) -> PyResult<Bound<'py, PyArray1<i64>>> {
    let (xtr, n_tr, d) = mat2_to_rowmajor(&train_x);
    let (xte, n_te, d2) = mat2_to_rowmajor(&test_x);
    if d != d2 {
        return Err(err("Feature dimension mismatch in ml_lda_predict".into()));
    }
    let preds = ml::lda_predict(&xtr, train_y.as_slice(), &xte, n_tr, n_te, d).map_err(err)?;
    Ok(to_pyarray1_i64(py, preds))
}

#[pyfunction]
#[pyo3(signature = (train_x, train_y, test_x, alpha = 1.0))]
fn ml_ridge_predict<'py>(
    py: Python<'py>,
    train_x: PyReadonlyArray2<'py, f64>,
    train_y: PyReadonlyArray2<'py, f64>,
    test_x: PyReadonlyArray2<'py, f64>,
    alpha: f64,
) -> PyResult<Bound<'py, PyArray2<f64>>> {
    let (xtr, n_tr, d) = mat2_to_rowmajor(&train_x);
    let (ytr, n_y, n_targets) = mat2_to_rowmajor(&train_y);
    let (xte, n_te, d2) = mat2_to_rowmajor(&test_x);
    if n_tr != n_y || d != d2 {
        return Err(err("Dimension mismatch in ml_ridge_predict".into()));
    }
    let preds = ml::ridge_predict(&xtr, &ytr, &xte, n_tr, n_te, d, n_targets, alpha).map_err(err)?;
    to_pyarray2(py, preds, n_te, n_targets)
}

#[pyfunction]
fn ml_binary_silhouette(
    x: PyReadonlyArray2<'_, f64>,
    mut labels: IntSeq<'_>,
) -> PyResult<f64> {
    let (flat, n, d) = mat2_to_rowmajor(&x);
    ml::binary_silhouette_mean(&flat, labels.as_slice(), n, d).map_err(err)
}

#[pymodule]
fn enose_dsp(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(convolve, m)?)?;
    m.add_function(wrap_pyfunction!(moving_average_kernel, m)?)?;
    m.add_function(wrap_pyfunction!(gaussian_kernel, m)?)?;
    m.add_function(wrap_pyfunction!(savgol_coeffs, m)?)?;
    m.add_function(wrap_pyfunction!(savgol_filter, m)?)?;
    m.add_function(wrap_pyfunction!(xcorr, m)?)?;
    m.add_function(wrap_pyfunction!(dft, m)?)?;
    m.add_function(wrap_pyfunction!(fft, m)?)?;
    m.add_function(wrap_pyfunction!(ifft, m)?)?;
    m.add_function(wrap_pyfunction!(goertzel, m)?)?;
    m.add_function(wrap_pyfunction!(window, m)?)?;
    m.add_function(wrap_pyfunction!(magnitude_spectrum, m)?)?;
    m.add_function(wrap_pyfunction!(periodogram, m)?)?;
    m.add_function(wrap_pyfunction!(welch, m)?)?;
    m.add_function(wrap_pyfunction!(stft, m)?)?;
    m.add_function(wrap_pyfunction!(fir_design, m)?)?;
    m.add_function(wrap_pyfunction!(butter, m)?)?;
    m.add_function(wrap_pyfunction!(lfilter_zi, m)?)?;
    m.add_function(wrap_pyfunction!(lfilter, m)?)?;
    m.add_function(wrap_pyfunction!(filtfilt, m)?)?;
    m.add_function(wrap_pyfunction!(freqz, m)?)?;
    m.add_function(wrap_pyfunction!(median_filter, m)?)?;
    m.add_function(wrap_pyfunction!(hampel, m)?)?;
    m.add_function(wrap_pyfunction!(baseline_correct, m)?)?;
    m.add_function(wrap_pyfunction!(response_features, m)?)?;
    m.add_function(wrap_pyfunction!(run_pipeline, m)?)?;
    m.add_function(wrap_pyfunction!(first_sustained_transition, m)?)?;
    m.add_function(wrap_pyfunction!(p1_filter_signal, m)?)?;
    m.add_function(wrap_pyfunction!(p2_time_features, m)?)?;
    m.add_function(wrap_pyfunction!(p2_fourier_features, m)?)?;
    m.add_function(wrap_pyfunction!(p2_integral_features, m)?)?;
    m.add_function(wrap_pyfunction!(estimate_first_order_tau, m)?)?;
    m.add_function(wrap_pyfunction!(first_order_compensate, m)?)?;
    m.add_function(wrap_pyfunction!(p3_window_features_flat, m)?)?;
    m.add_function(wrap_pyfunction!(p3_early_features_flat, m)?)?;
    m.add_function(wrap_pyfunction!(first_order_compensate_smooth, m)?)?;
    m.add_function(wrap_pyfunction!(detect_sg_onsets, m)?)?;
    m.add_function(wrap_pyfunction!(detect_xcorr_peaks, m)?)?;
    m.add_function(wrap_pyfunction!(local_normalized_xcorr, m)?)?;
    m.add_function(wrap_pyfunction!(p5_voltage_features_flat, m)?)?;
    m.add_function(wrap_pyfunction!(p5_voltage_features_win_flat, m)?)?;
    m.add_function(wrap_pyfunction!(interpolate_bad_points, m)?)?;
    m.add_function(wrap_pyfunction!(p6_clean_and_extract_channel, m)?)?;
    m.add_function(wrap_pyfunction!(p7_mixture_features_channel, m)?)?;
    m.add_function(wrap_pyfunction!(segment_and_interp_mos, m)?)?;
    m.add_function(wrap_pyfunction!(ml_pca_2d, m)?)?;
    m.add_function(wrap_pyfunction!(ml_knn_predict, m)?)?;
    m.add_function(wrap_pyfunction!(ml_lda_predict, m)?)?;
    m.add_function(wrap_pyfunction!(ml_ridge_predict, m)?)?;
    m.add_function(wrap_pyfunction!(ml_binary_silhouette, m)?)?;
    Ok(())
}
