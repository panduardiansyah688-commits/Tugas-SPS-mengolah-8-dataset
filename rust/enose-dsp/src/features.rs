use crate::complex::Complex;
use crate::spectral::{fft, next_power_of_two};

#[derive(Clone, Debug)]
pub struct ResponseFeatures {
    pub peak: f64,
    pub t_peak: f64,
    pub steady_state: f64,
    pub area: f64,
    pub max_slope: f64,
    pub min_slope: f64,
    pub rise_time_10_90: f64,
    pub energy: f64,
    pub spectral_centroid_bin: f64,
}

pub fn baseline_correct(x: &[f64], n_base: usize, mode: &str) -> Result<Vec<f64>, String> {
    if x.is_empty() {
        return Ok(Vec::new());
    }
    let mode_l = mode.trim().to_ascii_lowercase();
    if mode_l == "none" {
        return Ok(x.to_vec());
    }
    let nb = n_base.max(1).min(x.len());
    let y0: f64 = x[..nb].iter().sum::<f64>() / (nb as f64);
    match mode_l.as_str() {
        "difference" => Ok(x.iter().map(|&v| v - y0).collect()),
        "relative" => {
            if y0.abs() > 1e-12 {
                Ok(x.iter().map(|&v| v / y0).collect())
            } else {
                Ok(x.iter().map(|&v| v - y0).collect())
            }
        }
        "fractional" => {
            if y0.abs() > 1e-12 {
                Ok(x.iter().map(|&v| (v - y0) / y0).collect())
            } else {
                Ok(x.iter().map(|&v| v - y0).collect())
            }
        }
        other => Err(format!("Unsupported baseline mode: {other}")),
    }
}

pub fn response_features(x: &[f64], dt: f64) -> ResponseFeatures {
    let n = x.len();
    if n == 0 {
        return ResponseFeatures {
            peak: 0.0,
            t_peak: 0.0,
            steady_state: 0.0,
            area: 0.0,
            max_slope: 0.0,
            min_slope: 0.0,
            rise_time_10_90: 0.0,
            energy: 0.0,
            spectral_centroid_bin: 0.0,
        };
    }

    let mut idx_peak = 0usize;
    let mut peak = x[0].abs();
    for (i, &xi) in x.iter().enumerate() {
        let a = xi.abs();
        if a > peak {
            peak = a;
            idx_peak = i;
        }
    }
    let t_peak = (idx_peak as f64) * dt;

    let tail_n = (n / 10).max(1);
    let steady_state = x[n - tail_n..].iter().sum::<f64>() / (tail_n as f64);

    let area = if n > 1 {
        x.windows(2)
            .map(|w| 0.5 * (w[0] + w[1]) * dt)
            .sum::<f64>()
    } else {
        x[0] * dt
    };

    let (max_slope, min_slope) = if n > 1 {
        let mut mx = f64::NEG_INFINITY;
        let mut mn = f64::INFINITY;
        for i in 0..n {
            let g = if i == 0 {
                (x[1] - x[0]) / dt
            } else if i == n - 1 {
                (x[n - 1] - x[n - 2]) / dt
            } else {
                (x[i + 1] - x[i - 1]) / (2.0 * dt)
            };
            if g > mx {
                mx = g;
            }
            if g < mn {
                mn = g;
            }
        }
        (mx, mn)
    } else {
        (0.0, 0.0)
    };

    let rise_time_10_90 = if idx_peak == 0 || peak == 0.0 {
        0.0
    } else {
        let y0 = x[0].abs();
        let span = peak - y0;
        if span <= 1e-12 {
            0.0
        } else {
            let lvl10 = y0 + 0.1 * span;
            let lvl90 = y0 + 0.9 * span;
            let idx10 = (0..=idx_peak)
                .find(|&i| x[i].abs() >= lvl10)
                .unwrap_or(0);
            let idx90 = (0..=idx_peak)
                .find(|&i| x[i].abs() >= lvl90)
                .unwrap_or(idx_peak);
            ((idx90.saturating_sub(idx10)) as f64) * dt
        }
    };

    let energy: f64 = x.iter().map(|&v| v * v).sum();

    let mean = x.iter().sum::<f64>() / (n as f64);
    let nfft = next_power_of_two(n);
    let x_ac: Vec<Complex> = x.iter().map(|&v| Complex::from(v - mean)).collect();
    let spec = fft(&x_ac, Some(nfft)).unwrap_or_default();
    let half = nfft / 2 + 1;
    let mut num = 0.0;
    let mut den = 0.0;
    for (k, c) in spec.iter().take(half).enumerate() {
        let mag = c.abs();
        num += (k as f64) * mag;
        den += mag;
    }
    let spectral_centroid_bin = if den > 1e-15 { num / den } else { 0.0 };

    ResponseFeatures {
        peak,
        t_peak,
        steady_state,
        area,
        max_slope,
        min_slope,
        rise_time_10_90,
        energy,
        spectral_centroid_bin,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_baseline_and_response_features() {
        let x = vec![10.0, 10.0, 10.0, 10.0, 20.0, 30.0, 30.0, 30.0];
        let diff = baseline_correct(&x, 4, "difference").unwrap();
        assert!(diff[0].abs() < 1e-12 && (diff[7] - 20.0).abs() < 1e-12);
        let rel = baseline_correct(&x, 4, "relative").unwrap();
        assert!((rel[7] - 3.0).abs() < 1e-12);
        let frac = baseline_correct(&x, 4, "fractional").unwrap();
        assert!((frac[7] - 2.0).abs() < 1e-12);

        let rf = response_features(&diff, 1.0);
        assert!((rf.peak - 20.0).abs() < 1e-12);
        assert!(rf.area > 0.0 && rf.energy > 0.0 && rf.max_slope > 0.0);
    }
}
