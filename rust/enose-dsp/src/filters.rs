use std::f64::consts::PI;

use crate::complex::{poly_from_roots, Complex};
use crate::conv::odd_symmetric_pad;
use crate::linalg;
use crate::spectral::window;

#[inline]
fn sinc_norm(u: f64) -> f64 {
    if u.abs() < 1e-12 {
        1.0
    } else {
        let pu = PI * u;
        pu.sin() / pu
    }
}

fn ideal_lp_kernel(numtaps: usize, cutoff: f64, fs: f64) -> Vec<f64> {
    let m = (numtaps - 1) as f64;
    let fc_norm = 2.0 * cutoff / fs;
    (0..numtaps)
        .map(|n| fc_norm * sinc_norm(fc_norm * ((n as f64) - 0.5 * m)))
        .collect()
}

pub fn fir_design(
    numtaps: usize,
    cutoff: &[f64],
    fs: f64,
    kind: &str,
    win: &str,
) -> Result<Vec<f64>, String> {
    if numtaps == 0 {
        return Err("numtaps must be >= 1".into());
    }
    let kind_l = kind.trim().to_ascii_lowercase();
    if (kind_l == "highpass" || kind_l == "bandstop") && numtaps % 2 == 0 {
        return Err(format!("numtaps must be odd for {kind_l} FIR filter"));
    }

    let w = window(win, numtaps)?;
    let mid = (numtaps - 1) / 2;

    match kind_l.as_str() {
        "lowpass" => {
            if cutoff.len() != 1 {
                return Err("lowpass requires 1 cutoff frequency".into());
            }
            let fc = cutoff[0];
            if !(0.0 < fc && fc < fs * 0.5) {
                return Err("cutoff must be in (0, fs/2)".into());
            }
            let mut h: Vec<f64> = ideal_lp_kernel(numtaps, fc, fs)
                .into_iter()
                .zip(w)
                .map(|(hd, wi)| hd * wi)
                .collect();
            let sum: f64 = h.iter().sum();
            for v in &mut h {
                *v /= sum;
            }
            Ok(h)
        }
        "highpass" => {
            if cutoff.len() != 1 {
                return Err("highpass requires 1 cutoff frequency".into());
            }
            let fc = cutoff[0];
            if !(0.0 < fc && fc < fs * 0.5) {
                return Err("cutoff must be in (0, fs/2)".into());
            }
            let mut h: Vec<f64> = ideal_lp_kernel(numtaps, fc, fs)
                .into_iter()
                .zip(w)
                .map(|(hd, wi)| -hd * wi)
                .collect();
            h[mid] += 1.0;
            let gain_nyq: f64 = h
                .iter()
                .enumerate()
                .map(|(n, &v)| if n % 2 == 0 { v } else { -v })
                .sum();
            for v in &mut h {
                *v /= gain_nyq;
            }
            Ok(h)
        }
        "bandpass" => {
            if cutoff.len() != 2 {
                return Err("bandpass requires 2 cutoff frequencies".into());
            }
            let (f1, f2) = (cutoff[0], cutoff[1]);
            if !(0.0 < f1 && f1 < f2 && f2 < fs * 0.5) {
                return Err("cutoff must satisfy 0 < f1 < f2 < fs/2".into());
            }
            let lp1 = ideal_lp_kernel(numtaps, f1, fs);
            let lp2 = ideal_lp_kernel(numtaps, f2, fs);
            let mut h: Vec<f64> = (0..numtaps)
                .map(|n| (lp2[n] - lp1[n]) * w[n])
                .collect();
            let omega_c = 2.0 * PI * 0.5 * (f1 + f2) / fs;
            let mut acc = Complex::ZERO;
            for (n, &hn) in h.iter().enumerate() {
                acc = acc + Complex::cis(-omega_c * (n as f64)).scale(hn);
            }
            let gain = acc.abs();
            for v in &mut h {
                *v /= gain;
            }
            Ok(h)
        }
        "bandstop" => {
            if cutoff.len() != 2 {
                return Err("bandstop requires 2 cutoff frequencies".into());
            }
            let (f1, f2) = (cutoff[0], cutoff[1]);
            if !(0.0 < f1 && f1 < f2 && f2 < fs * 0.5) {
                return Err("cutoff must satisfy 0 < f1 < f2 < fs/2".into());
            }
            let lp1 = ideal_lp_kernel(numtaps, f1, fs);
            let lp2 = ideal_lp_kernel(numtaps, f2, fs);
            let mut h: Vec<f64> = (0..numtaps)
                .map(|n| -(lp2[n] - lp1[n]) * w[n])
                .collect();
            h[mid] += 1.0;
            let sum: f64 = h.iter().sum();
            for v in &mut h {
                *v /= sum;
            }
            Ok(h)
        }
        other => Err(format!("Unsupported FIR filter kind: {other}")),
    }
}

pub fn butter(order: usize, cutoff: f64, fs: f64, kind: &str) -> Result<(Vec<f64>, Vec<f64>), String> {
    if order == 0 {
        return Err("order must be >= 1".into());
    }
    if !(0.0 < cutoff && cutoff < fs * 0.5) {
        return Err("cutoff must satisfy 0 < cutoff < fs/2".into());
    }
    let kind_l = kind.trim().to_ascii_lowercase();
    if kind_l != "lowpass" && kind_l != "highpass" {
        return Err(format!("Unsupported Butterworth kind: {kind}"));
    }

    let fs2 = 2.0 * fs;
    let omega_c = 2.0 * PI * cutoff / fs;
    let wc = fs2 * (0.5 * omega_c).tan();

    let proto: Vec<Complex> = (1..=order)
        .map(|k| Complex::cis(PI * ((2 * k + order - 1) as f64) / ((2 * order) as f64)))
        .collect();

    let (p_s, z_d): (Vec<Complex>, Vec<Complex>) = if kind_l == "lowpass" {
        (
            proto.iter().map(|q| q.scale(wc)).collect(),
            vec![Complex::from(-1.0); order],
        )
    } else {
        (
            proto.iter().map(|&q| Complex::from(wc) / q).collect(),
            vec![Complex::from(1.0); order],
        )
    };

    let p_d: Vec<Complex> = p_s
        .iter()
        .map(|&pp| (Complex::from(fs2) + pp) / (Complex::from(fs2) - pp))
        .collect();

    let mut b: Vec<f64> = poly_from_roots(&z_d).into_iter().map(|c| c.re).collect();
    let a: Vec<f64> = poly_from_roots(&p_d).into_iter().map(|c| c.re).collect();

    let gain = if kind_l == "lowpass" {
        a.iter().sum::<f64>() / b.iter().sum::<f64>()
    } else {
        let num: f64 = a
            .iter()
            .enumerate()
            .map(|(k, &v)| if k % 2 == 0 { v } else { -v })
            .sum();
        let den: f64 = b
            .iter()
            .enumerate()
            .map(|(k, &v)| if k % 2 == 0 { v } else { -v })
            .sum();
        num / den
    };
    for v in &mut b {
        *v *= gain;
    }
    Ok((b, a))
}

fn normalize_ba(b: &[f64], a: &[f64]) -> Result<(Vec<f64>, Vec<f64>), String> {
    if a.is_empty() || a[0] == 0.0 {
        return Err("a[0] must be non-zero".into());
    }
    let n = b.len().max(a.len());
    let a0 = a[0];
    let mut bn = vec![0.0; n];
    let mut an = vec![0.0; n];
    for (i, &v) in b.iter().enumerate() {
        bn[i] = v / a0;
    }
    for (i, &v) in a.iter().enumerate() {
        an[i] = v / a0;
    }
    Ok((bn, an))
}

pub fn lfilter_zi(b: &[f64], a: &[f64]) -> Result<Vec<f64>, String> {
    let (bn, an) = normalize_ba(b, a)?;
    let n = bn.len();
    if n <= 1 {
        return Ok(Vec::new());
    }
    let m = n - 1;
    let mut mat = vec![vec![0.0; m]; m];
    for i in 0..m {
        mat[i][i] = 1.0;
        mat[i][0] += an[i + 1];
        if i + 1 < m {
            mat[i][i + 1] -= 1.0;
        }
    }
    let rhs: Vec<f64> = (0..m).map(|i| bn[i + 1] - an[i + 1] * bn[0]).collect();
    linalg::solve(&mat, &rhs)
}

pub fn lfilter_state(
    b: &[f64],
    a: &[f64],
    x: &[f64],
    zi: Option<&[f64]>,
) -> Result<(Vec<f64>, Vec<f64>), String> {
    let (bn, an) = normalize_ba(b, a)?;
    let n = bn.len();
    let mut y = Vec::with_capacity(x.len());
    if n == 1 {
        for &xi in x {
            y.push(bn[0] * xi);
        }
        return Ok((y, Vec::new()));
    }
    let mut z = match zi {
        Some(init) => {
            if init.len() != n - 1 {
                return Err(format!("zi length must be {}, got {}", n - 1, init.len()));
            }
            init.to_vec()
        }
        None => vec![0.0; n - 1],
    };

    for &xi in x {
        let yi = bn[0] * xi + z[0];
        for k in 1..(n - 1) {
            z[k - 1] = bn[k] * xi + z[k] - an[k] * yi;
        }
        z[n - 2] = bn[n - 1] * xi - an[n - 1] * yi;
        y.push(yi);
    }
    Ok((y, z))
}

pub fn lfilter(b: &[f64], a: &[f64], x: &[f64]) -> Result<Vec<f64>, String> {
    let (y, _) = lfilter_state(b, a, x, None)?;
    Ok(y)
}

pub fn filtfilt(b: &[f64], a: &[f64], x: &[f64]) -> Result<Vec<f64>, String> {
    if x.len() < 2 {
        return Ok(x.to_vec());
    }
    let ntaps = a.len().max(b.len());
    let mut padlen = 3 * ntaps;
    if x.len() <= padlen {
        padlen = x.len().saturating_sub(1);
    }
    let ext = odd_symmetric_pad(x, padlen);
    let zi = lfilter_zi(b, a)?;

    let zi_fwd: Vec<f64> = zi.iter().map(|&v| v * ext[0]).collect();
    let (y_fwd, _) = lfilter_state(b, a, &ext, Some(&zi_fwd))?;

    let y_rev: Vec<f64> = y_fwd.into_iter().rev().collect();
    let zi_bwd: Vec<f64> = zi.iter().map(|&v| v * y_rev[0]).collect();
    let (y_bwd, _) = lfilter_state(b, a, &y_rev, Some(&zi_bwd))?;

    let out: Vec<f64> = y_bwd.into_iter().rev().collect();
    Ok(out[padlen..padlen + x.len()].to_vec())
}

pub fn freqz(b: &[f64], a: &[f64], n: usize, fs: f64) -> Result<(Vec<f64>, Vec<Complex>), String> {
    if n == 0 || a.is_empty() {
        return Err("n must be > 0 and a must be non-empty".into());
    }
    let mut freqs = Vec::with_capacity(n);
    let mut h_resp = Vec::with_capacity(n);
    let step = (fs * 0.5) / (n as f64);
    for i in 0..n {
        let f = (i as f64) * step;
        freqs.push(f);
        let omega = 2.0 * PI * f / fs;
        let mut num = Complex::ZERO;
        for (k, &bk) in b.iter().enumerate() {
            num = num + Complex::cis(-omega * (k as f64)).scale(bk);
        }
        let mut den = Complex::ZERO;
        for (k, &ak) in a.iter().enumerate() {
            den = den + Complex::cis(-omega * (k as f64)).scale(ak);
        }
        h_resp.push(num / den);
    }
    Ok((freqs, h_resp))
}

#[inline]
fn median_sorted(buf: &mut [f64]) -> f64 {
    buf.sort_by(|a, b| a.total_cmp(b));
    let m = buf.len();
    if m % 2 == 1 {
        buf[m / 2]
    } else {
        0.5 * (buf[m / 2 - 1] + buf[m / 2])
    }
}

pub fn median_filter(x: &[f64], k: usize) -> Result<Vec<f64>, String> {
    if k == 0 || k % 2 == 0 {
        return Err("k must be a positive odd integer".into());
    }
    let n = x.len();
    if n == 0 || k == 1 {
        return Ok(x.to_vec());
    }
    let hw = (k / 2) as isize;
    let mut out = Vec::with_capacity(n);
    let mut buf = vec![0.0; k];
    for i in 0..n {
        for j in 0..k {
            let idx = (i as isize + j as isize - hw).clamp(0, n as isize - 1) as usize;
            buf[j] = x[idx];
        }
        out.push(median_sorted(&mut buf));
    }
    Ok(out)
}

pub fn hampel(x: &[f64], k: usize, nsigma: f64) -> Result<Vec<f64>, String> {
    if k == 0 || k % 2 == 0 {
        return Err("k must be a positive odd integer".into());
    }
    let n = x.len();
    if n == 0 || k == 1 {
        return Ok(x.to_vec());
    }
    let hw = (k / 2) as isize;
    let mut out = x.to_vec();
    let mut buf = vec![0.0; k];
    let mut dev = vec![0.0; k];
    let scale = nsigma * 1.4826;

    for i in 0..n {
        for j in 0..k {
            let idx = (i as isize + j as isize - hw).clamp(0, n as isize - 1) as usize;
            buf[j] = x[idx];
        }
        let med = median_sorted(&mut buf);
        for j in 0..k {
            dev[j] = (buf[j] - med).abs();
        }
        let mad = median_sorted(&mut dev);
        if (x[i] - med).abs() > scale * mad {
            out[i] = med;
        }
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_fir_and_butter_designs() {
        let lp = fir_design(31, &[0.15], 1.0, "lowpass", "hamming").unwrap();
        assert!((lp.iter().sum::<f64>() - 1.0).abs() < 1e-6);

        let bs = fir_design(41, &[0.12, 0.28], 1.0, "bandstop", "hamming").unwrap();
        assert!((bs.iter().sum::<f64>() - 1.0).abs() < 1e-6);

        let bp = fir_design(41, &[0.1, 0.3], 1.0, "bandpass", "hamming").unwrap();
        assert!(bp.iter().sum::<f64>().abs() < 1e-2);

        let (b, a) = butter(4, 0.1, 1.0, "lowpass").unwrap();
        let step = vec![1.0; 120];
        let y_l = lfilter(&b, &a, &step).unwrap();
        assert!((y_l[119] - 1.0).abs() < 1e-3);
        let y_z = filtfilt(&b, &a, &step).unwrap();
        assert!((y_z[60] - 1.0).abs() < 1e-4);
    }

    #[test]
    fn test_median_and_hampel_despike() {
        let mut x = vec![10.0; 31];
        x[15] = 500.0;
        let ym = median_filter(&x, 5).unwrap();
        assert!((ym[15] - 10.0).abs() < 1e-12);
        let yh = hampel(&x, 7, 3.0).unwrap();
        assert!((yh[15] - 10.0).abs() < 1e-12);
    }
}
