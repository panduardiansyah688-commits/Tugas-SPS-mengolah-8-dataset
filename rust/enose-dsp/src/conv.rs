use crate::linalg;

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub enum Mode {
    Full,
    Same,
    Valid,
}

impl Mode {
    pub fn parse(s: &str) -> Result<Self, String> {
        match s.trim().to_ascii_lowercase().as_str() {
            "full" => Ok(Self::Full),
            "same" => Ok(Self::Same),
            "valid" => Ok(Self::Valid),
            other => Err(format!("Unsupported convolution mode: {other}")),
        }
    }
}

pub fn convolve(x: &[f64], h: &[f64], mode: Mode) -> Result<Vec<f64>, String> {
    let (n, m) = (x.len(), h.len());
    if n == 0 || m == 0 {
        return Ok(Vec::new());
    }
    let mut y = vec![0.0; n + m - 1];
    for (k, &hk) in h.iter().enumerate() {
        for (i, &xi) in x.iter().enumerate() {
            y[k + i] += hk * xi;
        }
    }
    match mode {
        Mode::Full => Ok(y),
        Mode::Same => {
            let s = (m - 1) / 2;
            Ok(y[s..s + n].to_vec())
        }
        Mode::Valid => {
            if n < m {
                return Err("For 'valid' mode, len(x) must be >= len(h)".into());
            }
            Ok(y[m - 1..n].to_vec())
        }
    }
}

pub fn moving_average_kernel(m: usize) -> Result<Vec<f64>, String> {
    if m == 0 {
        return Err("M must be >= 1".into());
    }
    Ok(vec![1.0 / (m as f64); m])
}

pub fn gaussian_kernel(sigma: f64, radius: Option<usize>) -> Result<Vec<f64>, String> {
    if sigma <= 0.0 {
        return Err("sigma must be > 0".into());
    }
    let r = match radius {
        Some(v) => {
            if v == 0 {
                return Err("radius must be >= 1".into());
            }
            v
        }
        None => (3.0 * sigma).ceil().max(1.0) as usize,
    };
    let len = 2 * r + 1;
    let mut h = Vec::with_capacity(len);
    let mut sum = 0.0;
    for idx in 0..len {
        let k = (idx as isize - r as isize) as f64;
        let val = (-0.5 * (k / sigma).powi(2)).exp();
        h.push(val);
        sum += val;
    }
    for v in &mut h {
        *v /= sum;
    }
    Ok(h)
}

pub fn odd_symmetric_pad(x: &[f64], padlen: usize) -> Vec<f64> {
    if padlen == 0 {
        return x.to_vec();
    }
    let n = x.len();
    if n == 0 {
        return vec![0.0; 2 * padlen];
    }
    if n == 1 {
        return vec![x[0]; 1 + 2 * padlen];
    }
    let mut out = Vec::with_capacity(n + 2 * padlen);
    for k in (1..=padlen).rev() {
        let idx = k.min(n - 1);
        out.push(2.0 * x[0] - x[idx]);
    }
    out.extend_from_slice(x);
    for k in 1..=padlen {
        let idx = n - 1 - k.min(n - 1);
        out.push(2.0 * x[n - 1] - x[idx]);
    }
    out
}

pub fn savgol_coeffs(
    window_length: usize,
    polyorder: usize,
    deriv: usize,
    delta: f64,
) -> Result<Vec<f64>, String> {
    if window_length == 0 || window_length % 2 == 0 {
        return Err("window_length must be a positive odd integer".into());
    }
    if polyorder >= window_length {
        return Err("polyorder must satisfy 0 <= polyorder < window_length".into());
    }
    if delta <= 0.0 {
        return Err("delta must be > 0".into());
    }
    if deriv > polyorder {
        return Ok(vec![0.0; window_length]);
    }

    let m = (window_length - 1) / 2;
    let p_cols = polyorder + 1;
    let mut a_mat = vec![vec![0.0; p_cols]; window_length];
    for (row_idx, row) in a_mat.iter_mut().enumerate() {
        let k = (row_idx as isize - m as isize) as f64;
        let mut pow = 1.0;
        for col in row.iter_mut() {
            *col = pow;
            pow *= k;
        }
    }

    let mut ata = vec![vec![0.0; p_cols]; p_cols];
    for r in 0..p_cols {
        for c in 0..p_cols {
            let mut s = 0.0;
            for row in &a_mat {
                s += row[r] * row[c];
            }
            ata[r][c] = s;
        }
    }

    let mut e_d = vec![0.0; p_cols];
    e_d[deriv] = 1.0;
    let alpha = linalg::solve(&ata, &e_d)?;

    let mut fact = 1.0;
    for i in 2..=deriv {
        fact *= i as f64;
    }
    let scale = fact / delta.powi(deriv as i32);

    let mut h_dot = vec![0.0; window_length];
    for (i, row) in a_mat.iter().enumerate() {
        let mut s = 0.0;
        for j in 0..p_cols {
            s += row[j] * alpha[j];
        }
        h_dot[i] = s * scale;
    }
    h_dot.reverse();
    Ok(h_dot)
}

pub fn savgol_filter(
    x: &[f64],
    window_length: usize,
    polyorder: usize,
    deriv: usize,
    delta: f64,
) -> Result<Vec<f64>, String> {
    let h = savgol_coeffs(window_length, polyorder, deriv, delta)?;
    let m = (window_length - 1) / 2;
    let padded = odd_symmetric_pad(x, m);
    convolve(&padded, &h, Mode::Valid)
}

pub fn xcorr(x: &[f64], y: &[f64]) -> (Vec<i64>, Vec<f64>) {
    if x.is_empty() || y.is_empty() {
        return (Vec::new(), Vec::new());
    }
    let y_rev: Vec<f64> = y.iter().copied().rev().collect();
    let raw = convolve(x, &y_rev, Mode::Full).unwrap_or_default();
    let nx: f64 = x.iter().map(|v| v * v).sum::<f64>().sqrt();
    let ny: f64 = y.iter().map(|v| v * v).sum::<f64>().sqrt();
    let denom = nx * ny;
    let r = if denom > 0.0 {
        raw.into_iter().map(|v| v / denom).collect()
    } else {
        vec![0.0; raw.len()]
    };
    let start_lag = -(y.len() as i64 - 1);
    let end_lag = x.len() as i64 - 1;
    let lags: Vec<i64> = (start_lag..=end_lag).collect();
    (lags, r)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_convolve_modes_and_kernels() {
        let x = [1.0, 2.0, 3.0, 4.0];
        let h = [0.5, 0.5];
        assert_eq!(convolve(&x, &h, Mode::Full).unwrap(), vec![0.5, 1.5, 2.5, 3.5, 2.0]);
        assert_eq!(convolve(&x, &h, Mode::Same).unwrap(), vec![0.5, 1.5, 2.5, 3.5]);
        assert_eq!(convolve(&x, &h, Mode::Valid).unwrap(), vec![1.5, 2.5, 3.5]);

        let ma = moving_average_kernel(5).unwrap();
        assert!((ma.iter().sum::<f64>() - 1.0).abs() < 1e-12);
        let gk = gaussian_kernel(2.0, None).unwrap();
        assert!((gk.iter().sum::<f64>() - 1.0).abs() < 1e-12);
    }

    #[test]
    fn test_savgol_and_xcorr() {
        let c0 = savgol_coeffs(7, 2, 0, 1.0).unwrap();
        assert!((c0.iter().sum::<f64>() - 1.0).abs() < 1e-10);
        let c1 = savgol_coeffs(7, 2, 1, 1.0).unwrap();
        assert!(c1.iter().sum::<f64>().abs() < 1e-10);

        let ramp: Vec<f64> = (0..25).map(|i| 2.5 * i as f64 + 1.0).collect();
        let deriv = savgol_filter(&ramp, 7, 2, 1, 1.0).unwrap();
        for &d in &deriv[4..21] {
            assert!((d - 2.5).abs() < 1e-6);
        }

        let sig = [0.0, 0.0, 1.0, 3.0, 1.0, 0.0];
        let tpl = [1.0, 3.0, 1.0];
        let (lags, corr) = xcorr(&sig, &tpl);
        let best_idx = corr
            .iter()
            .enumerate()
            .max_by(|a, b| a.1.partial_cmp(b.1).unwrap())
            .unwrap()
            .0;
        assert_eq!(lags[best_idx], 2);
        assert!((corr[best_idx] - 1.0).abs() < 1e-12);
    }
}
