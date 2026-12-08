use std::time::Instant;

use crate::conv::{gaussian_kernel, moving_average_kernel, odd_symmetric_pad, savgol_coeffs, Mode, convolve};
use crate::features::{baseline_correct, response_features, ResponseFeatures};
use crate::filters::{butter, filtfilt, fir_design, freqz, hampel, lfilter, median_filter};
use crate::spectral::magnitude_spectrum;

#[derive(Clone, Debug)]
pub struct PipelineResult {
    pub time: Vec<f64>,
    pub base: Vec<f64>,
    pub filt: Vec<f64>,
    pub spec_f: Vec<f64>,
    pub spec_x: Vec<f64>,
    pub spec_y: Vec<f64>,
    pub resp_f: Vec<f64>,
    pub resp_db: Vec<f64>,
    pub features: ResponseFeatures,
    pub snr_db: f64,
    pub taps_b: usize,
    pub taps_a: usize,
    pub compute_ms: f64,
}

fn ensure_odd_ge3(size: usize) -> usize {
    let s = size.max(3);
    if s % 2 == 0 {
        s + 1
    } else {
        s
    }
}

fn linear_apply(b: &[f64], a: &[f64], x: &[f64], zero_phase: bool) -> Result<Vec<f64>, String> {
    if zero_phase {
        filtfilt(b, a, x)
    } else if a.len() == 1 && (a[0] - 1.0).abs() < 1e-12 {
        // Odd-symmetric pad for causal FIR? No, causal lfilter matches DF-II-T
        lfilter(b, a, x)
    } else {
        lfilter(b, a, x)
    }
}

#[allow(clippy::too_many_arguments)]
pub fn run_pipeline(
    x: &[f64],
    fs: f64,
    baseline: &str,
    n_base: usize,
    filt_kind: &str,
    size: usize,
    cutoff_frac: f64,
    order: usize,
    sigma: f64,
    zero_phase: bool,
    spec_win: &str,
) -> Result<PipelineResult, String> {
    let t0 = Instant::now();
    if x.is_empty() {
        return Err("Empty signal".into());
    }
    let fs_safe = if fs > 0.0 { fs } else { 1.0 };
    let dt = 1.0 / fs_safe;
    let time: Vec<f64> = (0..x.len()).map(|i| (i as f64) * dt).collect();
    let base = baseline_correct(x, n_base, baseline)?;

    let nyq = 0.5 * fs_safe;
    let frac = cutoff_frac.clamp(0.01, 0.98);
    let fc = frac * nyq;
    let fk = filt_kind.trim().to_ascii_lowercase();

    let n_resp = 256usize;
    let mut taps_b = 1usize;
    let mut taps_a = 1usize;
    let (filt, resp_f, resp_db): (Vec<f64>, Vec<f64>, Vec<f64>) = match fk.as_str() {
        "none" => {
            let rf: Vec<f64> = (0..n_resp)
                .map(|i| (i as f64) * nyq / (n_resp as f64))
                .collect();
            (base.clone(), rf, vec![0.0; n_resp])
        }
        "moving_average" => {
            let m = size.max(1);
            let b = moving_average_kernel(m)?;
            let a = [1.0];
            taps_b = b.len();
            let y = if zero_phase {
                filtfilt(&b, &a, &base)?
            } else {
                let pad = odd_symmetric_pad(&base, (m - 1) / 2);
                convolve(&pad, &b, Mode::Same)?[(m - 1) / 2..(m - 1) / 2 + base.len()].to_vec()
            };
            let (rf, h) = freqz(&b, &a, n_resp, fs_safe)?;
            let scale = if zero_phase { 40.0 } else { 20.0 };
            let rdb = h.into_iter().map(|c| scale * c.abs().max(1e-12).log10()).collect();
            (y, rf, rdb)
        }
        "gaussian" => {
            let sig = sigma.max(0.2);
            let b = gaussian_kernel(sig, None)?;
            let a = [1.0];
            taps_b = b.len();
            let y = linear_apply(&b, &a, &base, zero_phase)?;
            let (rf, h) = freqz(&b, &a, n_resp, fs_safe)?;
            let scale = if zero_phase { 40.0 } else { 20.0 };
            let rdb = h.into_iter().map(|c| scale * c.abs().max(1e-12).log10()).collect();
            (y, rf, rdb)
        }
        "savgol" => {
            let k = ensure_odd_ge3(size);
            let p = 2usize.min(k - 1);
            let b = savgol_coeffs(k, p, 0, dt)?;
            let a = [1.0];
            taps_b = b.len();
            let y = if zero_phase {
                filtfilt(&b, &a, &base)?
            } else {
                let m = (k - 1) / 2;
                let pad = odd_symmetric_pad(&base, m);
                convolve(&pad, &b, Mode::Valid)?
            };
            let (rf, h) = freqz(&b, &a, n_resp, fs_safe)?;
            let scale = if zero_phase { 40.0 } else { 20.0 };
            let rdb = h.into_iter().map(|c| scale * c.abs().max(1e-12).log10()).collect();
            (y, rf, rdb)
        }
        "fir_lowpass" => {
            let k = ensure_odd_ge3(size);
            let b = fir_design(k, &[fc], fs_safe, "lowpass", "hamming")?;
            let a = [1.0];
            taps_b = b.len();
            let y = linear_apply(&b, &a, &base, zero_phase)?;
            let (rf, h) = freqz(&b, &a, n_resp, fs_safe)?;
            let scale = if zero_phase { 40.0 } else { 20.0 };
            let rdb = h.into_iter().map(|c| scale * c.abs().max(1e-12).log10()).collect();
            (y, rf, rdb)
        }
        "fir_highpass" => {
            let k = ensure_odd_ge3(size);
            let b = fir_design(k, &[fc], fs_safe, "highpass", "hamming")?;
            let a = [1.0];
            taps_b = b.len();
            let y = linear_apply(&b, &a, &base, zero_phase)?;
            let (rf, h) = freqz(&b, &a, n_resp, fs_safe)?;
            let scale = if zero_phase { 40.0 } else { 20.0 };
            let rdb = h.into_iter().map(|c| scale * c.abs().max(1e-12).log10()).collect();
            (y, rf, rdb)
        }
        "fir_bandpass" => {
            let k = ensure_odd_ge3(size);
            let f1 = (0.75 * fc).max(0.005 * nyq);
            let f2 = (1.25 * fc).min(0.98 * nyq).max(f1 + 0.01 * nyq);
            let b = fir_design(k, &[f1, f2], fs_safe, "bandpass", "hamming")?;
            let a = [1.0];
            taps_b = b.len();
            let y = linear_apply(&b, &a, &base, zero_phase)?;
            let (rf, h) = freqz(&b, &a, n_resp, fs_safe)?;
            let scale = if zero_phase { 40.0 } else { 20.0 };
            let rdb = h.into_iter().map(|c| scale * c.abs().max(1e-12).log10()).collect();
            (y, rf, rdb)
        }
        "fir_bandstop" => {
            let k = ensure_odd_ge3(size);
            let f1 = (0.75 * fc).max(0.005 * nyq);
            let f2 = (1.25 * fc).min(0.98 * nyq).max(f1 + 0.01 * nyq);
            let b = fir_design(k, &[f1, f2], fs_safe, "bandstop", "hamming")?;
            let a = [1.0];
            taps_b = b.len();
            let y = linear_apply(&b, &a, &base, zero_phase)?;
            let (rf, h) = freqz(&b, &a, n_resp, fs_safe)?;
            let scale = if zero_phase { 40.0 } else { 20.0 };
            let rdb = h.into_iter().map(|c| scale * c.abs().max(1e-12).log10()).collect();
            (y, rf, rdb)
        }
        "butter_lowpass" => {
            let ord = order.clamp(1, 8);
            let (b, a) = butter(ord, fc, fs_safe, "lowpass")?;
            taps_b = b.len();
            taps_a = a.len();
            let y = linear_apply(&b, &a, &base, zero_phase)?;
            let (rf, h) = freqz(&b, &a, n_resp, fs_safe)?;
            let scale = if zero_phase { 40.0 } else { 20.0 };
            let rdb = h.into_iter().map(|c| scale * c.abs().max(1e-12).log10()).collect();
            (y, rf, rdb)
        }
        "butter_highpass" => {
            let ord = order.clamp(1, 8);
            let (b, a) = butter(ord, fc, fs_safe, "highpass")?;
            taps_b = b.len();
            taps_a = a.len();
            let y = linear_apply(&b, &a, &base, zero_phase)?;
            let (rf, h) = freqz(&b, &a, n_resp, fs_safe)?;
            let scale = if zero_phase { 40.0 } else { 20.0 };
            let rdb = h.into_iter().map(|c| scale * c.abs().max(1e-12).log10()).collect();
            (y, rf, rdb)
        }
        "median" => {
            let k = ensure_odd_ge3(size);
            taps_b = k;
            let y = median_filter(&base, k)?;
            let rf: Vec<f64> = (0..n_resp)
                .map(|i| (i as f64) * nyq / (n_resp as f64))
                .collect();
            (y, rf, vec![0.0; n_resp])
        }
        "hampel" => {
            let k = ensure_odd_ge3(size);
            let ns = sigma.max(0.5);
            taps_b = k;
            let y = hampel(&base, k, ns)?;
            let rf: Vec<f64> = (0..n_resp)
                .map(|i| (i as f64) * nyq / (n_resp as f64))
                .collect();
            (y, rf, vec![0.0; n_resp])
        }
        other => return Err(format!("Unsupported filter type: {other}")),
    };

    let (spec_f, spec_x) = magnitude_spectrum(&base, fs_safe, spec_win)?;
    let (_, spec_y) = magnitude_spectrum(&filt, fs_safe, spec_win)?;
    let features = response_features(&filt, dt);

    let mean_f = filt.iter().sum::<f64>() / (filt.len() as f64);
    let var_f = filt.iter().map(|&v| (v - mean_f).powi(2)).sum::<f64>() / (filt.len() as f64);
    let mse = base
        .iter()
        .zip(&filt)
        .map(|(&r, &f)| (r - f).powi(2))
        .sum::<f64>()
        / (filt.len() as f64);
    let snr_db = if mse > 1e-24 && var_f > 0.0 {
        10.0 * (var_f / mse).log10()
    } else if mse <= 1e-24 {
        f64::INFINITY
    } else {
        0.0
    };

    let compute_ms = t0.elapsed().as_secs_f64() * 1000.0;
    Ok(PipelineResult {
        time,
        base,
        filt,
        spec_f,
        spec_x,
        spec_y,
        resp_f,
        resp_db,
        features,
        snr_db,
        taps_b,
        taps_a,
        compute_ms,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_pipeline_all_filters() {
        let x: Vec<f64> = (0..180)
            .map(|i| 100.0 + 15.0 * (i as f64 / 20.0).sin() + if i == 90 { 40.0 } else { 0.0 })
            .collect();
        for filt in [
            "none",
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
        ] {
            for zp in [false, true] {
                let res = run_pipeline(&x, 1.0, "difference", 10, filt, 21, 0.15, 4, 3.0, zp, "hann")
                    .unwrap();
                assert_eq!(res.filt.len(), x.len());
                assert!(res.filt.iter().all(|v| v.is_finite()));
            }
        }
    }
}
