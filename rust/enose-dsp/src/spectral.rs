use std::f64::consts::PI;

use crate::complex::Complex;

#[inline]
fn is_power_of_two(n: usize) -> bool {
    n > 0 && (n & (n - 1)) == 0
}

pub fn next_power_of_two(n: usize) -> usize {
    if n <= 1 {
        1
    } else {
        n.next_power_of_two()
    }
}

pub fn dft(x: &[Complex]) -> Vec<Complex> {
    let n = x.len();
    if n == 0 {
        return Vec::new();
    }
    let mut out = vec![Complex::ZERO; n];
    let n_f = n as f64;
    for (k, out_k) in out.iter_mut().enumerate() {
        let mut acc = Complex::ZERO;
        for (idx, &xn) in x.iter().enumerate() {
            let kn = (k * idx) % n;
            let angle = -2.0 * PI * (kn as f64) / n_f;
            acc = acc + xn * Complex::cis(angle);
        }
        *out_k = acc;
    }
    out
}

pub fn fft(x: &[Complex], nfft: Option<usize>) -> Result<Vec<Complex>, String> {
    let n = match nfft {
        Some(v) => {
            if v == 0 {
                return Err("nfft must be > 0".into());
            }
            v
        }
        None => next_power_of_two(x.len()),
    };

    let mut a = vec![Complex::ZERO; n];
    let copy_len = x.len().min(n);
    a[..copy_len].copy_from_slice(&x[..copy_len]);

    if n == 1 {
        return Ok(a);
    }
    if !is_power_of_two(n) {
        return Ok(dft(&a));
    }

    let bits = n.trailing_zeros();
    for i in 0..n {
        let j = i.reverse_bits() >> (usize::BITS - bits);
        if j > i {
            a.swap(i, j);
        }
    }

    let mut size = 2;
    while size <= n {
        let half = size / 2;
        let w_step = Complex::cis(-2.0 * PI / (size as f64));
        for start in (0..n).step_by(size) {
            let mut w = Complex::ONE;
            for k in 0..half {
                if k % 16 == 0 && k > 0 {
                    w = Complex::cis(-2.0 * PI * (k as f64) / (size as f64));
                }
                let top = a[start + k];
                let bot = a[start + k + half] * w;
                a[start + k] = top + bot;
                a[start + k + half] = top - bot;
                w = w * w_step;
            }
        }
        size *= 2;
    }
    Ok(a)
}

pub fn ifft(x: &[Complex]) -> Result<Vec<Complex>, String> {
    let n = x.len();
    if n == 0 {
        return Ok(Vec::new());
    }
    let conj_in: Vec<Complex> = x.iter().map(|c| c.conj()).collect();
    let res = fft(&conj_in, Some(n))?;
    let inv_n = 1.0 / (n as f64);
    Ok(res.into_iter().map(|c| c.conj().scale(inv_n)).collect())
}

pub fn goertzel(x: &[f64], k: f64) -> Complex {
    let n = x.len();
    if n == 0 {
        return Complex::ZERO;
    }
    let w = 2.0 * PI * k / (n as f64);
    let coeff = 2.0 * w.cos();
    let mut s1 = 0.0;
    let mut s2 = 0.0;
    for &xi in x {
        let s0 = xi + coeff * s1 - s2;
        s2 = s1;
        s1 = s0;
    }
    let s_n = coeff * s1 - s2;
    let twiddle = Complex::cis(-w);
    Complex::from(s_n) - twiddle.scale(s1)
}

pub fn window(name: &str, n: usize) -> Result<Vec<f64>, String> {
    if n == 0 {
        return Err("N must be >= 1".into());
    }
    if n == 1 {
        return Ok(vec![1.0]);
    }
    let denom = (n - 1) as f64;
    match name.trim().to_ascii_lowercase().as_str() {
        "rect" | "rectangular" | "boxcar" => Ok(vec![1.0; n]),
        "hann" | "hanning" => Ok((0..n)
            .map(|i| 0.5 - 0.5 * (2.0 * PI * (i as f64) / denom).cos())
            .collect()),
        "hamming" => Ok((0..n)
            .map(|i| 0.54 - 0.46 * (2.0 * PI * (i as f64) / denom).cos())
            .collect()),
        "blackman" => Ok((0..n)
            .map(|i| {
                let phi = 2.0 * PI * (i as f64) / denom;
                0.42 - 0.5 * phi.cos() + 0.08 * (2.0 * phi).cos()
            })
            .collect()),
        other => Err(format!("Unsupported window name: {other}")),
    }
}

pub fn magnitude_spectrum(x: &[f64], fs: f64, win: &str) -> Result<(Vec<f64>, Vec<f64>), String> {
    let n = x.len();
    if n == 0 {
        return Ok((Vec::new(), Vec::new()));
    }
    let w = window(win, n)?;
    let w_sum: f64 = w.iter().sum();
    let w_norm = if w_sum > 0.0 { w_sum } else { 1.0 };
    let mean = x.iter().sum::<f64>() / (n as f64);
    let xw: Vec<Complex> = x
        .iter()
        .zip(&w)
        .map(|(&xi, &wi)| Complex::from((xi - mean) * wi))
        .collect();
    let spec = fft(&xw, Some(n))?;
    let half = n / 2 + 1;
    let freqs: Vec<f64> = (0..half).map(|k| (k as f64) * fs / (n as f64)).collect();
    let mut mag_db = Vec::with_capacity(half);
    for (k, c) in spec.iter().take(half).enumerate() {
        let mut mag = c.abs() / w_norm;
        let end = if n % 2 == 0 { half - 1 } else { half };
        if k >= 1 && k < end && half > 2 {
            mag *= 2.0;
        }
        mag_db.push(20.0 * mag.max(1e-12).log10());
    }
    Ok((freqs, mag_db))
}

pub fn periodogram(x: &[f64], fs: f64, win: &str) -> Result<(Vec<f64>, Vec<f64>), String> {
    let n = x.len();
    if n == 0 {
        return Ok((Vec::new(), Vec::new()));
    }
    let w = window(win, n)?;
    let w_sq: f64 = w.iter().map(|wi| wi * wi).sum();
    let denom = fs * w_sq;
    let mean = x.iter().sum::<f64>() / (n as f64);
    let xw: Vec<Complex> = x
        .iter()
        .zip(&w)
        .map(|(&xi, &wi)| Complex::from((xi - mean) * wi))
        .collect();
    let spec = fft(&xw, Some(n))?;
    let half = n / 2 + 1;
    let freqs: Vec<f64> = (0..half).map(|k| (k as f64) * fs / (n as f64)).collect();
    let mut psd = Vec::with_capacity(half);
    let end = if n % 2 == 0 { half - 1 } else { half };
    for (k, c) in spec.iter().take(half).enumerate() {
        let mut p = c.norm_sq() / denom;
        if k >= 1 && k < end {
            p *= 2.0;
        }
        psd.push(p);
    }
    Ok((freqs, psd))
}

pub fn welch(
    x: &[f64],
    fs: f64,
    nperseg: usize,
    noverlap: Option<usize>,
    win: &str,
) -> Result<(Vec<f64>, Vec<f64>), String> {
    let seg_len = nperseg.min(x.len());
    if seg_len == 0 {
        return Err("Signal too short for Welch PSD".into());
    }
    let ov = noverlap.unwrap_or(seg_len / 2);
    if ov >= seg_len {
        return Err("noverlap must be < nperseg".into());
    }
    let step = seg_len - ov;
    let w = window(win, seg_len)?;
    let w_sq: f64 = w.iter().map(|wi| wi * wi).sum();
    let denom = fs * w_sq;
    let half = seg_len / 2 + 1;
    let freqs: Vec<f64> = (0..half)
        .map(|k| (k as f64) * fs / (seg_len as f64))
        .collect();
    let mut acc = vec![0.0; half];
    let mut count = 0usize;
    let end = if seg_len % 2 == 0 { half - 1 } else { half };

    let mut start = 0;
    while start + seg_len <= x.len() {
        let seg = &x[start..start + seg_len];
        let mean = seg.iter().sum::<f64>() / (seg_len as f64);
        let seg_w: Vec<Complex> = seg
            .iter()
            .zip(&w)
            .map(|(&xi, &wi)| Complex::from((xi - mean) * wi))
            .collect();
        let spec = fft(&seg_w, Some(seg_len))?;
        for (k, c) in spec.iter().take(half).enumerate() {
            let mut p = c.norm_sq() / denom;
            if k >= 1 && k < end {
                p *= 2.0;
            }
            acc[k] += p;
        }
        count += 1;
        start += step;
    }

    if count > 0 {
        let inv = 1.0 / (count as f64);
        for v in &mut acc {
            *v *= inv;
        }
    }
    Ok((freqs, acc))
}

pub fn stft(
    x: &[f64],
    fs: f64,
    win: &str,
    nperseg: usize,
    noverlap: Option<usize>,
) -> Result<(Vec<f64>, Vec<f64>, Vec<Vec<Complex>>), String> {
    if nperseg == 0 {
        return Err("nperseg must be >= 1".into());
    }
    let ov = noverlap.unwrap_or(nperseg / 2);
    if ov >= nperseg {
        return Err("noverlap must be < nperseg".into());
    }
    let hop = nperseg - ov;
    let w = window(win, nperseg)?;
    let half = nperseg / 2 + 1;
    let freqs: Vec<f64> = (0..half)
        .map(|k| (k as f64) * fs / (nperseg as f64))
        .collect();

    let mut times = Vec::new();
    let mut frames: Vec<Vec<Complex>> = Vec::new();
    let mut start = 0;
    while start + nperseg <= x.len() {
        times.push(((start as f64) + (nperseg as f64) * 0.5) / fs);
        let frame_w: Vec<Complex> = x[start..start + nperseg]
            .iter()
            .zip(&w)
            .map(|(&xi, &wi)| Complex::from(xi * wi))
            .collect();
        let mut spec = fft(&frame_w, Some(nperseg))?;
        spec.truncate(half);
        frames.push(spec);
        start += hop;
    }

    let mut s_mat = vec![vec![Complex::ZERO; frames.len()]; half];
    for (col, frame) in frames.iter().enumerate() {
        for (row, &val) in frame.iter().enumerate() {
            s_mat[row][col] = val;
        }
    }
    Ok((freqs, times, s_mat))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_dft_fft_ifft_and_goertzel() {
        let n = 32;
        let x: Vec<f64> = (0..n)
            .map(|i| (2.0 * std::f64::consts::PI * 5.0 * i as f64 / n as f64).cos())
            .collect();
        let xc: Vec<Complex> = x.iter().map(|&v| Complex::from(v)).collect();
        let xd = dft(&xc);
        let xf = fft(&xc, None).unwrap();
        for (a, b) in xd.iter().zip(&xf) {
            assert!((a.re - b.re).abs() < 1e-9 && (a.im - b.im).abs() < 1e-9);
        }
        let xr = ifft(&xf).unwrap();
        for (a, &b) in xr.iter().zip(&x) {
            assert!((a.re - b).abs() < 1e-9 && a.im.abs() < 1e-9);
        }
        let gz = goertzel(&x, 5.0);
        assert!((gz.re - xf[5].re).abs() < 1e-9 && (gz.im - xf[5].im).abs() < 1e-9);
    }

    #[test]
    fn test_windows_welch_and_stft() {
        for name in ["rect", "hann", "hamming", "blackman"] {
            let w = window(name, 16).unwrap();
            assert_eq!(w.len(), 16);
            assert!((w[0] - w[15]).abs() < 1e-12);
        }
        let sig: Vec<f64> = (0..256)
            .map(|i| (0.2 * i as f64).sin() + 0.5 * (0.7 * i as f64).cos())
            .collect();
        let (fw, pw) = welch(&sig, 10.0, 64, Some(32), "hann").unwrap();
        assert_eq!(fw.len(), 33);
        assert!(pw.iter().all(|&v| v >= 0.0 && v.is_finite()));
        let (sf, st, smat) = stft(&sig, 10.0, "hann", 64, Some(32)).unwrap();
        assert_eq!(smat.len(), sf.len());
        assert_eq!(smat[0].len(), st.len());
    }
}
