//! Project-level signal processing and feature extraction primitives (Chapter 7 P1-P8).

use crate::complex::Complex;
use crate::conv::{convolve, moving_average_kernel, odd_symmetric_pad, savgol_filter, Mode};
use crate::filters::{butter, filtfilt, hampel, lfilter, median_filter};
use crate::spectral::{dft, fft};

/// Exact discrete derivative matching `numpy.gradient(y, dt)`.
pub fn gradient_1d(y: &[f64], dt: f64) -> Vec<f64> {
    let n = y.len();
    if n <= 1 {
        return vec![0.0; n];
    }
    let mut g = Vec::with_capacity(n);
    g.push((y[1] - y[0]) / dt);
    for i in 1..(n - 1) {
        g.push((y[i + 1] - y[i - 1]) / (2.0 * dt));
    }
    g.push((y[n - 1] - y[n - 2]) / dt);
    g
}

#[inline]
fn trapz_1d(y: &[f64], dt: f64) -> f64 {
    if y.len() < 2 {
        return 0.0;
    }
    y.windows(2).map(|w| 0.5 * (w[0] + w[1]) * dt).sum()
}

fn median_val(vals: &[f64]) -> f64 {
    if vals.is_empty() {
        return 0.0;
    }
    let mut buf = vals.to_vec();
    buf.sort_by(|a, b| a.total_cmp(b));
    let m = buf.len();
    if m % 2 == 1 {
        buf[m / 2]
    } else {
        0.5 * (buf[m / 2 - 1] + buf[m / 2])
    }
}

// ==============================================================================
// P1: Beef quality filter chains & sustained transition timing
// ==============================================================================

/// Find the first index where `seq[i..i+hold]` are all >= `target_cls`.
pub fn first_sustained_transition(seq: &[i64], target_cls: i64, hold: usize) -> Option<usize> {
    let h = hold.max(1);
    if seq.len() < h {
        return None;
    }
    (0..=seq.len() - h).find(|&i| seq[i..i + h].iter().all(|&v| v >= target_cls))
}

/// Apply one of P1's beef filter modes cleanly on a single sensor column (Ts = 60 s).
pub fn p1_filter_signal(x: &[f64], mode: &str) -> Result<Vec<f64>, String> {
    let mode_l = mode.trim().to_ascii_lowercase();
    match mode_l.as_str() {
        "raw" => Ok(x.to_vec()),
        "ma15" => {
            let h = moving_average_kernel(15)?;
            let pad = odd_symmetric_pad(x, 7);
            convolve(&pad, &h, Mode::Valid)
        }
        "ma61" => {
            let h = moving_average_kernel(61)?;
            let pad = odd_symmetric_pad(x, 30);
            convolve(&pad, &h, Mode::Valid)
        }
        "savgol15" => savgol_filter(x, 15, 2, 0, 1.0),
        "butter_zp" => {
            let (b, a) = butter(4, 1.0 / (30.0 * 60.0), 1.0 / 60.0, "lowpass")?;
            filtfilt(&b, &a, x)
        }
        "butter_causal" => {
            let (b, a) = butter(4, 1.0 / (30.0 * 60.0), 1.0 / 60.0, "lowpass")?;
            lfilter(&b, &a, x)
        }
        "med5_sg15" => {
            let med = median_filter(x, 5)?;
            savgol_filter(&med, 15, 2, 0, 1.0)
        }
        "med5_butter_zp" => {
            let med = median_filter(x, 5)?;
            let (b, a) = butter(4, 1.0 / (30.0 * 60.0), 1.0 / 60.0, "lowpass")?;
            filtfilt(&b, &a, &med)
        }
        other => Err(format!("Unsupported P1 filter mode: {other}")),
    }
}

// ==============================================================================
// P2: Pork quantized data feature extractors (time, Fourier, integral)
// ==============================================================================

/// Extract 5 baseline-relative time-domain features on one channel.
pub fn p2_time_features(col: &[f64], dt: f64) -> Vec<f64> {
    if col.is_empty() {
        return vec![0.0; 5];
    }
    let nb = col.len().min(5);
    let y0: f64 = col[..nb].iter().sum::<f64>() / (nb as f64);
    let mean_col: f64 = col.iter().sum::<f64>() / (col.len() as f64);
    let dy: Vec<f64> = col.iter().map(|&v| v - y0).collect();
    let max_dy = dy.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let min_dy = dy.iter().copied().fold(f64::INFINITY, f64::min);
    let max_abs_dy = dy.iter().map(|v| v.abs()).fold(0.0_f64, f64::max);
    let grad = gradient_1d(&dy, dt);
    let max_slope = grad.into_iter().fold(f64::NEG_INFINITY, f64::max);
    vec![mean_col, max_dy, min_dy, max_slope, max_abs_dy]
}

/// Extract first `k_keep` Fourier magnitude bins from mean-centered signal.
pub fn p2_fourier_features(col: &[f64], nfft: usize, k_keep: usize) -> Result<Vec<f64>, String> {
    if col.is_empty() {
        return Ok(vec![0.0; k_keep]);
    }
    let mean_c: f64 = col.iter().sum::<f64>() / (col.len() as f64);
    let xc: Vec<Complex> = col.iter().map(|&v| Complex::from(v - mean_c)).collect();
    let sp = fft(&xc, Some(nfft))?;
    let keep = k_keep.min(sp.len());
    Ok(sp[..keep].iter().map(|c| c.abs()).collect())
}

/// Extract 5 segmented trapezoidal integral features on one quantized channel.
pub fn p2_integral_features(col: &[f64], dt: f64) -> Vec<f64> {
    let n = col.len();
    if n < 2 {
        return vec![0.0; 5];
    }
    let nb = n.min(5);
    let y0: f64 = col[..nb].iter().sum::<f64>() / (nb as f64);
    let dy: Vec<f64> = col.iter().map(|&v| v - y0).collect();
    let a_all = trapz_1d(&dy, dt);
    let a_1 = trapz_1d(&dy[..n.min(20)], dt);
    let a_2 = if n > 20 {
        trapz_1d(&dy[20..n.min(40)], dt)
    } else {
        0.0
    };
    let a_3 = if n > 40 {
        trapz_1d(&dy[40..n.min(60)], dt)
    } else {
        0.0
    };
    let a_abs: f64 = dy.iter().map(|&v| v.abs() * dt).sum();
    vec![a_all, a_1, a_2, a_3, a_abs]
}

// ==============================================================================
// P3: Explosives first-order dynamic compensation & observation-window features
// ==============================================================================

/// Estimate first-order 63.2% rise time constant `tau` from one sensor response.
pub fn estimate_first_order_tau(col: &[f64], peak_thresh: f64) -> Option<f64> {
    let n = col.len();
    if n < 4 {
        return None;
    }
    let nb = n.min(3);
    let y0: f64 = col[..nb].iter().sum::<f64>() / (nb as f64);
    let mut ipk = 0usize;
    let mut pk = f64::NEG_INFINITY;
    for (i, &v) in col.iter().enumerate() {
        let d = v - y0;
        if d > pk {
            pk = d;
            ipk = i;
        }
    }
    if pk <= peak_thresh || !(3..=90).contains(&ipk) {
        return None;
    }
    let target = 0.632 * pk;
    for i in 0..=ipk {
        if col[i] - y0 >= target {
            return if i > 0 { Some(i as f64) } else { None };
        }
    }
    None
}

/// Compensate first-order sensor dynamics: `c_hat = y_sg + tau * dy_sg/dt`.
pub fn first_order_compensate(
    col: &[f64],
    tau: f64,
    window_len: usize,
    polyorder: usize,
    dt: f64,
) -> Result<Vec<f64>, String> {
    let ys = savgol_filter(col, window_len, polyorder, 0, dt)?;
    let dy = savgol_filter(col, window_len, polyorder, 1, dt)?;
    Ok(ys.into_iter().zip(dy).map(|(y, d)| y + tau * d).collect())
}

/// Extract `[pk, area, max_slope, end_v]` per channel over the first `t_obs` rows.
pub fn p3_window_features_flat(mat_flat: &[f64], n_rows: usize, n_cols: usize, t_obs: usize) -> Vec<f64> {
    let rows = t_obs.min(n_rows);
    let mut out = Vec::with_capacity(n_cols * 4);
    if rows == 0 || n_cols == 0 || mat_flat.len() < rows * n_cols {
        return out;
    }
    for c in 0..n_cols {
        let y0 = mat_flat[c];
        let mut dy = Vec::with_capacity(rows);
        for r in 0..rows {
            dy.push(mat_flat[r * n_cols + c] - y0);
        }
        let pk = dy.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let area = trapz_1d(&dy, 1.0);
        let max_slope = if rows > 1 {
            gradient_1d(&dy, 1.0)
                .into_iter()
                .fold(f64::NEG_INFINITY, f64::max)
        } else {
            0.0
        };
        let end_v = dy[rows - 1];
        out.extend_from_slice(&[pk, area, max_slope, end_v]);
    }
    out
}

/// Extract `[pk, area, tail_mean5, early_mean10]` per channel (noise-safe for compensated signals).
pub fn p3_early_features_flat(mat_flat: &[f64], n_rows: usize, n_cols: usize, t_obs: usize) -> Vec<f64> {
    let rows = t_obs.min(n_rows);
    let mut out = Vec::with_capacity(n_cols * 4);
    if rows == 0 || n_cols == 0 || mat_flat.len() < rows * n_cols {
        return out;
    }
    let nb = rows.min(3);
    let tail_n = rows.min(5);
    let early_n = rows.min(10);
    for c in 0..n_cols {
        let mut y0 = 0.0;
        for r in 0..nb {
            y0 += mat_flat[r * n_cols + c];
        }
        y0 /= nb as f64;
        let mut dy = Vec::with_capacity(rows);
        for r in 0..rows {
            dy.push(mat_flat[r * n_cols + c] - y0);
        }
        let pk = dy.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let area = trapz_1d(&dy, 1.0);
        let tail_mean: f64 = dy[rows - tail_n..].iter().sum::<f64>() / (tail_n as f64);
        let early_mean: f64 = dy[..early_n].iter().sum::<f64>() / (early_n as f64);
        out.extend_from_slice(&[pk, area, tail_mean, early_mean]);
    }
    out
}

/// Compensate first-order dynamics with optional post-smoothing (`post_sg_win >= 3`).
pub fn first_order_compensate_smooth(
    col: &[f64],
    tau: f64,
    window_len: usize,
    polyorder: usize,
    dt: f64,
    post_sg_win: usize,
) -> Result<Vec<f64>, String> {
    let raw_c = first_order_compensate(col, tau, window_len, polyorder, dt)?;
    if post_sg_win >= 3 {
        savgol_filter(&raw_c, post_sg_win, 2, 0, dt)
    } else {
        Ok(raw_c)
    }
}

// ==============================================================================
// P4: Polymer exposure onset detection & local normalized cross-correlation
// ==============================================================================

/// Find separated local maxima above `min_corr` in a normalized xcorr curve.
pub fn detect_xcorr_peaks(
    r_local: &[f64],
    min_corr: f64,
    half_win: usize,
    min_gap: usize,
) -> Vec<usize> {
    let n = r_local.len();
    if n < 10 {
        return Vec::new();
    }
    let mut peaks = Vec::new();
    let mut idx = 5usize;
    let gap = min_gap.max(1);
    while idx < n.saturating_sub(5) {
        let lo = idx.saturating_sub(half_win);
        let hi = (idx + half_win + 1).min(n);
        let wmax = r_local[lo..hi].iter().copied().fold(f64::NEG_INFINITY, f64::max);
        if (r_local[idx] - wmax).abs() <= 1e-12 && r_local[idx] > min_corr {
            peaks.push(idx);
            idx += gap;
        } else {
            idx += 1;
        }
    }
    peaks
}

/// Detect exposure cycle onsets via SG derivative exceeding `mad_mult * 1.4826 * MAD`.
pub fn detect_sg_onsets(
    col: &[f64],
    win: usize,
    poly: usize,
    delta: f64,
    mad_mult: f64,
    min_gap: usize,
) -> Result<Vec<usize>, String> {
    let n = col.len();
    if n < 10 {
        return Ok(Vec::new());
    }
    let d_sg = savgol_filter(col, win, poly, 1, delta)?;
    let med = median_val(&d_sg);
    let devs: Vec<f64> = d_sg.iter().map(|&v| (v - med).abs()).collect();
    let mad_d = median_val(&devs);
    let thresh = mad_mult * 1.4826 * mad_d;

    let mut onsets = Vec::new();
    let mut i = 5usize;
    let gap = min_gap.max(1);
    while i < n.saturating_sub(5) {
        if d_sg[i] > thresh {
            let mut j = i;
            while j > 1 && col[j - 1] <= col[j] {
                j -= 1;
            }
            onsets.push(j);
            i += gap;
        } else {
            i += 1;
        }
    }
    Ok(onsets)
}

/// Sliding-window local zero-mean Pearson normalized cross-correlation against `tpl`.
pub fn local_normalized_xcorr(x: &[f64], tpl: &[f64]) -> Vec<f64> {
    let m = tpl.len();
    if m == 0 || x.len() < m {
        return Vec::new();
    }
    let tpl_mean: f64 = tpl.iter().sum::<f64>() / (m as f64);
    let tpl_ac: Vec<f64> = tpl.iter().map(|&v| v - tpl_mean).collect();
    let tpl_norm = tpl_ac.iter().map(|&v| v * v).sum::<f64>().sqrt();
    if tpl_norm <= 1e-12 {
        return vec![0.0; x.len() - m + 1];
    }

    let n_pos = x.len() - m + 1;
    let mut out = vec![0.0; n_pos];
    for s in 0..n_pos {
        let seg = &x[s..s + m];
        let seg_mean: f64 = seg.iter().sum::<f64>() / (m as f64);
        let mut dot = 0.0;
        let mut norm_sq = 0.0;
        for (xi, ti) in seg.iter().zip(&tpl_ac) {
            let xa = xi - seg_mean;
            dot += xa * ti;
            norm_sq += xa * xa;
        }
        let wn = norm_sq.sqrt();
        if wn > 1e-12 {
            out[s] = dot / (wn * tpl_norm);
        }
    }
    out
}

// ==============================================================================
// P5: Thermal modulation staircase voltage-axis features (raw, SG d/dV, DFT)
// ==============================================================================

/// Extract `(raw, sg_deriv_dV, windowed_dft_voltage_mag)` for a row-major `(n_v x n_ch)` OB matrix.
pub fn p5_voltage_features_win_flat(
    mat_flat: &[f64],
    n_v: usize,
    n_ch: usize,
    win: usize,
    poly: usize,
    dv: f64,
    k_keep: usize,
    dft_win: &str,
) -> Result<(Vec<f64>, Vec<f64>, Vec<f64>), String> {
    if mat_flat.len() < n_v * n_ch || n_v == 0 || n_ch == 0 {
        return Err("Invalid OB matrix dimensions".into());
    }
    let w_arr = crate::spectral::window(dft_win, n_v)?;
    let mut f_raw = Vec::with_capacity(n_v * n_ch);
    let mut f_sg = Vec::with_capacity(n_v * n_ch);
    let keep = k_keep.min(n_v);
    let mut f_dft = Vec::with_capacity(keep * n_ch);

    for c in 0..n_ch {
        let mut col = Vec::with_capacity(n_v);
        for r in 0..n_v {
            col.push(mat_flat[r * n_ch + c]);
        }
        f_raw.extend_from_slice(&col);
        let deriv_col = savgol_filter(&col, win, poly, 1, dv)?;
        f_sg.extend_from_slice(&deriv_col);

        let col_c: Vec<Complex> = col
            .iter()
            .zip(&w_arr)
            .map(|(&v, &wi)| Complex::from(v * wi))
            .collect();
        let spec = dft(&col_c);
        for v in spec[..keep].iter() {
            f_dft.push(v.abs());
        }
    }
    Ok((f_raw, f_sg, f_dft))
}

/// Extract `(raw, sg_deriv_dV, dft_voltage_mag)` for a row-major `(n_v x n_ch)` OB matrix.
pub fn p5_voltage_features_flat(
    mat_flat: &[f64],
    n_v: usize,
    n_ch: usize,
    win: usize,
    poly: usize,
    dv: f64,
    k_keep: usize,
) -> Result<(Vec<f64>, Vec<f64>, Vec<f64>), String> {
    p5_voltage_features_win_flat(mat_flat, n_v, n_ch, win, poly, dv, k_keep, "rect")
}

// ==============================================================================
// P6: Calibration bad-point interpolation + despike/SG + 5-feature extraction
// ==============================================================================

/// Linearly interpolate points strictly below `sat_thresh` using valid indices.
pub fn interpolate_bad_points(col: &[f64], sat_thresh: f64) -> Vec<f64> {
    let n = col.len();
    if n == 0 {
        return Vec::new();
    }
    let good_idx: Vec<usize> = col
        .iter()
        .enumerate()
        .filter_map(|(i, &v)| if v >= sat_thresh { Some(i) } else { None })
        .collect();
    if good_idx.is_empty() {
        return vec![0.0; n];
    }
    if good_idx.len() == n {
        return col.to_vec();
    }

    let mut out = col.to_vec();
    let mut g_pos = 0usize;
    for (i, &v) in col.iter().enumerate() {
        if v >= sat_thresh {
            continue;
        }
        while g_pos + 1 < good_idx.len() && good_idx[g_pos + 1] < i {
            g_pos += 1;
        }
        let g0 = good_idx[0];
        let g_last = *good_idx.last().unwrap();
        if i <= g0 {
            out[i] = col[g0];
        } else if i >= g_last {
            out[i] = col[g_last];
        } else {
            let left = good_idx[g_pos];
            let right = good_idx[g_pos + 1];
            let t = ((i - left) as f64) / ((right - left) as f64);
            out[i] = col[left] + t * (col[right] - col[left]);
        }
    }
    out
}

/// Clean one calibration channel (`interp < sat_thresh` + despike + SG) and extract 5 features.
pub fn p6_clean_and_extract_channel(
    col: &[f64],
    sat_thresh: f64,
    despike_mode: &str,
    k: usize,
    nsigma: f64,
    sg_win: usize,
    n_base: usize,
) -> Result<Vec<f64>, String> {
    if col.is_empty() {
        return Ok(vec![0.0; 5]);
    }
    let interp = interpolate_bad_points(col, sat_thresh);
    let dp = match despike_mode.trim().to_ascii_lowercase().as_str() {
        "median" => median_filter(&interp, k)?,
        "hampel" => hampel(&interp, k, nsigma)?,
        "none" => interp,
        other => return Err(format!("Unsupported despike mode: {other}")),
    };
    let smooth = savgol_filter(&dp, sg_win, 2, 0, 1.0)?;

    let nb = n_base.max(1).min(smooth.len());
    let y0: f64 = smooth[..nb].iter().sum::<f64>() / (nb as f64);
    let mean_y: f64 = smooth.iter().sum::<f64>() / (smooth.len() as f64);
    let dy: Vec<f64> = smooth.iter().map(|&v| v - y0).collect();
    let max_dy = dy.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let min_dy = dy.iter().copied().fold(f64::INFINITY, f64::min);
    let area = trapz_1d(&dy, 1.0);
    let max_slope = gradient_1d(&dy, 1.0)
        .into_iter()
        .fold(f64::NEG_INFINITY, f64::max);
    Ok(vec![mean_y, max_dy, min_dy, area, max_slope])
}

// ==============================================================================
// P7: NH3/H2 dual-target mixture features
// ==============================================================================

/// Smooth channel with Savitzky-Golay and extract `(log1p(peak), area)`.
pub fn p7_mixture_features_channel(
    col: &[f64],
    sg_win: usize,
    sg_poly: usize,
) -> Result<(f64, f64), String> {
    if col.is_empty() {
        return Ok((0.0, 0.0));
    }
    let ys = savgol_filter(col, sg_win, sg_poly, 0, 1.0)?;
    let pk = ys.iter().map(|v| v.abs()).fold(0.0_f64, f64::max);
    let area = trapz_1d(&ys, 1.0);
    Ok(((1.0 + pk).ln(), area))
}

// ==============================================================================
// P8: Irregular fruit MOS session segmentation & NIR timestamp interpolation
// ==============================================================================

#[inline]
fn linear_interp_sorted(ts: &[f64], vs: &[f64], target_t: f64) -> f64 {
    let n = ts.len();
    if n == 0 {
        return 0.0;
    }
    if n == 1 || target_t <= ts[0] {
        return vs[0];
    }
    if target_t >= ts[n - 1] {
        return vs[n - 1];
    }
    let pos = ts.partition_point(|&ti| ti <= target_t);
    let i1 = pos.min(n - 1);
    let i0 = i1.saturating_sub(1);
    let denom = ts[i1] - ts[i0];
    if denom.abs() <= 1e-12 {
        vs[i0]
    } else {
        vs[i0] + ((target_t - ts[i0]) / denom) * (vs[i1] - vs[i0])
    }
}

/// Segment irregular MOS recording at `dt > max_gap_s`, then interpolate `(value, slope)`
/// for each target timestamp `target_times`. Returns `(vals, slopes, n_sessions)`.
pub fn segment_and_interp_mos(
    t: &[f64],
    v: &[f64],
    target_times: &[f64],
    max_gap_s: f64,
) -> (Vec<f64>, Vec<f64>, usize) {
    let n = t.len().min(v.len());
    if n == 0 {
        return (vec![0.0; target_times.len()], vec![0.0; target_times.len()], 0);
    }

    let mut segments: Vec<(usize, usize)> = Vec::new();
    let mut start = 0usize;
    for i in 0..n.saturating_sub(1) {
        if t[i + 1] - t[i] > max_gap_s {
            segments.push((start, i + 1));
            start = i + 1;
        }
    }
    segments.push((start, n));
    let n_sessions = segments.len();

    let mut out_vals = Vec::with_capacity(target_times.len());
    let mut out_slopes = Vec::with_capacity(target_times.len());

    for &target_t in target_times {
        let mut best_val = linear_interp_sorted(&t[..n], &v[..n], target_t);
        let mut best_slope = 0.0;
        let mut best_dist = f64::INFINITY;
        for &(s_i, e_i) in &segments {
            let ts = &t[s_i..e_i];
            let vs = &v[s_i..e_i];
            if ts[0] <= target_t && target_t <= ts[ts.len() - 1] {
                best_val = linear_interp_sorted(ts, vs, target_t);
                let denom = (ts[ts.len() - 1] - ts[0]).max(1.0);
                best_slope = (vs[vs.len() - 1] - vs[0]) / denom;
                break;
            }
            let d = (target_t - ts[0]).abs().min((target_t - ts[ts.len() - 1]).abs());
            if d < best_dist {
                best_dist = d;
                best_val = if target_t > ts[ts.len() - 1] {
                    vs[vs.len() - 1]
                } else {
                    vs[0]
                };
                best_slope = if ts.len() > 1 {
                    let denom = (ts[ts.len() - 1] - ts[0]).max(1.0);
                    (vs[vs.len() - 1] - vs[0]) / denom
                } else {
                    0.0
                };
            }
        }
        out_vals.push(best_val);
        out_slopes.push(best_slope);
    }

    (out_vals, out_slopes, n_sessions)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_p1_to_p8_primitives() {
        assert_eq!(first_sustained_transition(&[1, 1, 2, 1, 2, 2, 2, 3], 2, 3), Some(4));
        let sig: Vec<f64> = (0..180).map(|i| 20.0 + (i as f64 * 0.1).sin()).collect();
        for mode in ["raw", "ma15", "ma61", "savgol15", "butter_zp", "butter_causal", "med5_sg15", "med5_butter_zp"] {
            let out = p1_filter_signal(&sig, mode).unwrap();
            assert_eq!(out.len(), sig.len());
        }
        let tf = p2_time_features(&sig[..60], 2.0);
        assert_eq!(tf.len(), 5);
        let ff = p2_fourier_features(&sig[..60], 64, 16).unwrap();
        assert_eq!(ff.len(), 16);
        let itg = p2_integral_features(&sig[..60], 2.0);
        assert_eq!(itg.len(), 5);

        let pulse: Vec<f64> = (0..220)
            .map(|i| 10.0 + 50.0 * (1.0 - (-(i as f64) / 8.0).exp()) * (-(i as f64) / 60.0).exp())
            .collect();
        let tau = estimate_first_order_tau(&pulse, 15.0).unwrap();
        assert!(tau > 0.0);
        let comp = first_order_compensate_smooth(&pulse, tau, 15, 2, 1.0, 7).unwrap();
        assert_eq!(comp.len(), pulse.len());
        let early = p3_early_features_flat(&pulse[..30], 30, 1, 30);
        assert_eq!(early.len(), 4);

        let r = local_normalized_xcorr(&pulse, &pulse[..40]);
        assert_eq!(r.len(), pulse.len() - 40 + 1);
        let _peaks = detect_xcorr_peaks(&r, 0.2, 10, 20);

        let vmat = vec![15.0; 15 * 4];
        let (f_raw, f_sg, f_dft) = p5_voltage_features_win_flat(&vmat, 15, 4, 5, 2, 0.2, 8, "hann").unwrap();
        assert_eq!(f_raw.len(), 60);
        assert_eq!(f_sg.len(), 60);
        assert_eq!(f_dft.len(), 32);

        let mut bad = vec![5.0; 120];
        bad[40] = -5000.0;
        let interp = interpolate_bad_points(&bad, -1000.0);
        assert!((interp[40] - 5.0).abs() < 1e-9);
        let p6f = p6_clean_and_extract_channel(&bad, -1000.0, "hampel", 9, 3.0, 11, 20).unwrap();
        assert_eq!(p6f.len(), 5);
        let (lp, ar) = p7_mixture_features_channel(&sig, 21, 2).unwrap();
        assert!(lp.is_finite() && ar.is_finite());

        let (sv, ss, nseg) = segment_and_interp_mos(
            &[0.0, 60.0, 120.0, 10000.0, 10060.0],
            &[10.0, 12.0, 14.0, 20.0, 22.0],
            &[30.0, 5000.0, 10030.0],
            1800.0,
        );
        assert_eq!(nseg, 2);
        assert!((sv[0] - 11.0).abs() < 1e-9 && (sv[1] - 14.0).abs() < 1e-9 && (sv[2] - 21.0).abs() < 1e-9 && ss[2] > 0.0);
    }
}
