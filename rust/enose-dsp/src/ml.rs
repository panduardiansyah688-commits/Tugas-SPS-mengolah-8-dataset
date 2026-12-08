use crate::linalg;

/// Fitted column-wise z-score parameters matching `sklearn.preprocessing.StandardScaler`.
pub struct ScalerParams {
    pub means: Vec<f64>,
    pub scales: Vec<f64>,
}

pub fn standardize_fit(x_flat: &[f64], n: usize, d: usize) -> Result<ScalerParams, String> {
    if n == 0 || d == 0 || x_flat.len() != n * d {
        return Err("Invalid matrix dimensions for standardize_fit".into());
    }
    let mut means = vec![0.0; d];
    for r in 0..n {
        let row = &x_flat[r * d..(r + 1) * d];
        for c in 0..d {
            means[c] += row[c];
        }
    }
    for m in &mut means {
        *m /= n as f64;
    }

    let mut scales = vec![0.0; d];
    for r in 0..n {
        let row = &x_flat[r * d..(r + 1) * d];
        for c in 0..d {
            let diff = row[c] - means[c];
            scales[c] += diff * diff;
        }
    }
    for s in &mut scales {
        let v = (*s / n as f64).sqrt();
        *s = if v <= 1e-15 { 1.0 } else { v };
    }
    Ok(ScalerParams { means, scales })
}

pub fn standardize_apply(x_flat: &[f64], n: usize, d: usize, params: &ScalerParams) -> Vec<f64> {
    let mut out = vec![0.0; n * d];
    for r in 0..n {
        for c in 0..d {
            out[r * d + c] = (x_flat[r * d + c] - params.means[c]) / params.scales[c];
        }
    }
    out
}

/// Jacobi eigendecomposition for an n x n symmetric matrix stored row-major.
/// Returns (descending eigenvalues, row-major eigenvectors where col k is eigenvector k).
fn jacobi_eigen_sym(mat: &mut [f64], n: usize, max_sweeps: usize) -> (Vec<f64>, Vec<f64>) {
    let mut vecs = vec![0.0; n * n];
    for i in 0..n {
        vecs[i * n + i] = 1.0;
    }
    if n <= 1 {
        return (if n == 1 { vec![mat[0]] } else { vec![] }, vecs);
    }

    for _ in 0..(max_sweeps * n * n) {
        let mut p = 0;
        let mut q = 1;
        let mut max_off = 0.0;
        for i in 0..n {
            for j in (i + 1)..n {
                let v = mat[i * n + j].abs();
                if v > max_off {
                    max_off = v;
                    p = i;
                    q = j;
                }
            }
        }
        if max_off < 1e-13 {
            break;
        }

        let app = mat[p * n + p];
        let aqq = mat[q * n + q];
        let apq = mat[p * n + q];
        let tau = (aqq - app) / (2.0 * apq);
        let t = if tau >= 0.0 {
            1.0 / (tau + (1.0 + tau * tau).sqrt())
        } else {
            -1.0 / (-tau + (1.0 + tau * tau).sqrt())
        };
        let c = 1.0 / (1.0 + t * t).sqrt();
        let s = t * c;

        mat[p * n + p] = app - t * apq;
        mat[q * n + q] = aqq + t * apq;
        mat[p * n + q] = 0.0;
        mat[q * n + p] = 0.0;

        for k in 0..n {
            if k != p && k != q {
                let akp = mat[k * n + p];
                let akq = mat[k * n + q];
                let new_p = c * akp - s * akq;
                let new_q = s * akp + c * akq;
                mat[k * n + p] = new_p;
                mat[p * n + k] = new_p;
                mat[k * n + q] = new_q;
                mat[q * n + k] = new_q;
            }
        }

        for k in 0..n {
            let vkp = vecs[k * n + p];
            let vkq = vecs[k * n + q];
            vecs[k * n + p] = c * vkp - s * vkq;
            vecs[k * n + q] = s * vkp + c * vkq;
        }
    }

    let mut idx_vals: Vec<(usize, f64)> = (0..n).map(|i| (i, mat[i * n + i])).collect();
    idx_vals.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap_or(std::cmp::Ordering::Equal));

    let evals = idx_vals.iter().map(|&(_, v)| v).collect();
    let mut sorted_vecs = vec![0.0; n * n];
    for (new_col, &(old_col, _)) in idx_vals.iter().enumerate() {
        for r in 0..n {
            sorted_vecs[r * n + new_col] = vecs[r * n + old_col];
        }
    }
    (evals, sorted_vecs)
}

fn canonicalize_col_sign(v: &mut [f64]) {
    let mut best_idx = 0;
    let mut best_abs = -1.0;
    for (i, &val) in v.iter().enumerate() {
        let a = val.abs();
        if a > best_abs {
            best_abs = a;
            best_idx = i;
        }
    }
    if best_abs > 0.0 && v[best_idx] < 0.0 {
        for val in v.iter_mut() {
            *val = -*val;
        }
    }
}

/// 2D Principal Component Analysis on standardized features (matches `StandardScaler -> PCA(2)`).
/// Returns flattened (n x 2) row-major projection matrix.
pub fn pca_2d(x_flat: &[f64], n: usize, d: usize) -> Result<Vec<f64>, String> {
    if n < 2 || d == 0 || x_flat.len() != n * d {
        return Err("pca_2d requires at least 2 samples and valid dimensions".into());
    }
    let scaler = standardize_fit(x_flat, n, d)?;
    let xs = standardize_apply(x_flat, n, d, &scaler);

    let k_out = d.min(2);
    let mut comps = vec![vec![0.0; d]; 2];

    if d <= n {
        let mut cov = vec![0.0; d * d];
        for r in 0..n {
            let row = &xs[r * d..(r + 1) * d];
            for i in 0..d {
                for j in i..d {
                    cov[i * d + j] += row[i] * row[j];
                }
            }
        }
        for i in 0..d {
            for j in i..d {
                let v = cov[i * d + j] / (n as f64 - 1.0);
                cov[i * d + j] = v;
                cov[j * d + i] = v;
            }
        }
        let (_, evecs) = jacobi_eigen_sym(&mut cov, d, 12);
        for c in 0..k_out {
            for r in 0..d {
                comps[c][r] = evecs[r * d + c];
            }
            canonicalize_col_sign(&mut comps[c]);
        }
    } else {
        // Dual Gram matrix G = Xs * Xs^T for high-dimensional matrices (d > n)
        let mut gram = vec![0.0; n * n];
        for i in 0..n {
            let ri = &xs[i * d..(i + 1) * d];
            for j in i..n {
                let rj = &xs[j * d..(j + 1) * d];
                let dot: f64 = ri.iter().zip(rj).map(|(a, b)| a * b).sum();
                let v = dot / (n as f64 - 1.0);
                gram[i * n + j] = v;
                gram[j * n + i] = v;
            }
        }
        let (_, uvecs) = jacobi_eigen_sym(&mut gram, n, 12);
        for c in 0..k_out {
            let mut v = vec![0.0; d];
            for r in 0..n {
                let u_rc = uvecs[r * n + c];
                let row = &xs[r * d..(r + 1) * d];
                for f in 0..d {
                    v[f] += u_rc * row[f];
                }
            }
            let norm = v.iter().map(|x| x * x).sum::<f64>().sqrt();
            if norm > 1e-15 {
                for val in &mut v {
                    *val /= norm;
                }
            }
            canonicalize_col_sign(&mut v);
            comps[c] = v;
        }
    }

    let mut proj = vec![0.0; n * 2];
    for r in 0..n {
        let row = &xs[r * d..(r + 1) * d];
        proj[r * 2] = row.iter().zip(&comps[0]).map(|(a, b)| a * b).sum();
        proj[r * 2 + 1] = row.iter().zip(&comps[1]).map(|(a, b)| a * b).sum();
    }
    Ok(proj)
}

/// Standardized k-NN classifier (`StandardScaler -> KNeighborsClassifier(k)`).
pub fn knn_predict(
    train_x: &[f64],
    train_y: &[i64],
    test_x: &[f64],
    n_train: usize,
    n_test: usize,
    d: usize,
    k: usize,
) -> Result<Vec<i64>, String> {
    if train_y.len() != n_train || test_x.len() != n_test * d || k == 0 {
        return Err("Invalid inputs for knn_predict".into());
    }
    let scaler = standardize_fit(train_x, n_train, d)?;
    let xtr = standardize_apply(train_x, n_train, d, &scaler);
    let xte = standardize_apply(test_x, n_test, d, &scaler);

    let k_eff = k.min(n_train);
    let mut preds = Vec::with_capacity(n_test);
    let mut dists: Vec<(f64, i64)> = Vec::with_capacity(n_train);

    for te in 0..n_test {
        let rte = &xte[te * d..(te + 1) * d];
        dists.clear();
        for tr in 0..n_train {
            let rtr = &xtr[tr * d..(tr + 1) * d];
            let d2: f64 = rte
                .iter()
                .zip(rtr)
                .map(|(a, b)| {
                    let df = a - b;
                    df * df
                })
                .sum();
            dists.push((d2, train_y[tr]));
        }
        if k_eff < dists.len() {
            dists.select_nth_unstable_by(k_eff - 1, |a, b| {
                a.0.partial_cmp(&b.0)
                    .unwrap_or(std::cmp::Ordering::Equal)
                    .then_with(|| a.1.cmp(&b.1))
            });
        }

        let mut counts: std::collections::BTreeMap<i64, usize> = std::collections::BTreeMap::new();
        for &(_, lbl) in dists.iter().take(k_eff) {
            *counts.entry(lbl).or_insert(0) += 1;
        }
        let best_lbl = counts
            .into_iter()
            .max_by(|a, b| a.1.cmp(&b.1).then_with(|| b.0.cmp(&a.0)))
            .map(|(lbl, _)| lbl)
            .unwrap_or(0);
        preds.push(best_lbl);
    }
    Ok(preds)
}

/// Standardized multi-output Ridge regression (`StandardScaler -> Ridge(alpha)`).
/// Returns flattened (n_test x n_targets) row-major predictions.
#[allow(clippy::too_many_arguments)]
pub fn ridge_predict(
    train_x: &[f64],
    train_y: &[f64],
    test_x: &[f64],
    n_train: usize,
    n_test: usize,
    d: usize,
    n_targets: usize,
    alpha: f64,
) -> Result<Vec<f64>, String> {
    if n_train == 0 || d == 0 || n_targets == 0 || train_y.len() != n_train * n_targets || test_x.len() != n_test * d {
        return Err("Invalid inputs for ridge_predict".into());
    }
    let scaler = standardize_fit(train_x, n_train, d)?;
    let xtr = standardize_apply(train_x, n_train, d, &scaler);
    let xte = standardize_apply(test_x, n_test, d, &scaler);

    let mut y_means = vec![0.0; n_targets];
    for r in 0..n_train {
        for t in 0..n_targets {
            y_means[t] += train_y[r * n_targets + t];
        }
    }
    for m in &mut y_means {
        *m /= n_train as f64;
    }

    let mut weights = vec![vec![0.0; d]; n_targets];
    let reg = alpha.max(1e-12);

    if d <= n_train {
        let mut xtx = vec![vec![0.0; d]; d];
        for r in 0..n_train {
            let row = &xtr[r * d..(r + 1) * d];
            for i in 0..d {
                for j in i..d {
                    xtx[i][j] += row[i] * row[j];
                }
            }
        }
        for i in 0..d {
            xtx[i][i] += reg;
            for j in 0..i {
                xtx[i][j] = xtx[j][i];
            }
        }
        for t in 0..n_targets {
            let mut rhs = vec![0.0; d];
            for r in 0..n_train {
                let yc = train_y[r * n_targets + t] - y_means[t];
                let row = &xtr[r * d..(r + 1) * d];
                for c in 0..d {
                    rhs[c] += row[c] * yc;
                }
            }
            weights[t] = linalg::solve(&xtx, &rhs)?;
        }
    } else {
        // Dual form w = X^T (X X^T + alpha I)^{-1} y_c when d > n_train
        let mut xxt = vec![vec![0.0; n_train]; n_train];
        for i in 0..n_train {
            let ri = &xtr[i * d..(i + 1) * d];
            for j in i..n_train {
                let rj = &xtr[j * d..(j + 1) * d];
                let dot: f64 = ri.iter().zip(rj).map(|(a, b)| a * b).sum();
                xxt[i][j] = dot;
                xxt[j][i] = dot;
            }
            xxt[i][i] += reg;
        }
        for t in 0..n_targets {
            let yc: Vec<f64> = (0..n_train)
                .map(|r| train_y[r * n_targets + t] - y_means[t])
                .collect();
            let dual = linalg::solve(&xxt, &yc)?;
            let mut w = vec![0.0; d];
            for r in 0..n_train {
                let coef = dual[r];
                let row = &xtr[r * d..(r + 1) * d];
                for c in 0..d {
                    w[c] += coef * row[c];
                }
            }
            weights[t] = w;
        }
    }

    let mut preds = vec![0.0; n_test * n_targets];
    for te in 0..n_test {
        let row = &xte[te * d..(te + 1) * d];
        for t in 0..n_targets {
            let dot: f64 = row.iter().zip(&weights[t]).map(|(a, b)| a * b).sum();
            preds[te * n_targets + t] = dot + y_means[t];
        }
    }
    Ok(preds)
}

/// Standardized regularized Linear Discriminant Analysis (`StandardScaler -> LDA`).
pub fn lda_predict(
    train_x: &[f64],
    train_y: &[i64],
    test_x: &[f64],
    n_train: usize,
    n_test: usize,
    d: usize,
) -> Result<Vec<i64>, String> {
    if train_y.len() != n_train || test_x.len() != n_test * d || n_train == 0 || d == 0 {
        return Err("Invalid inputs for lda_predict".into());
    }
    let scaler = standardize_fit(train_x, n_train, d)?;
    let xtr = standardize_apply(train_x, n_train, d, &scaler);
    let xte = standardize_apply(test_x, n_test, d, &scaler);

    let mut classes: Vec<i64> = train_y.to_vec();
    classes.sort_unstable();
    classes.dedup();
    let k_cls = classes.len();
    if k_cls == 0 {
        return Err("No classes found".into());
    }
    if k_cls == 1 {
        return Ok(vec![classes[0]; n_test]);
    }

    let mut counts = vec![0usize; k_cls];
    let mut means = vec![vec![0.0; d]; k_cls];
    let class_idx = |lbl: i64| classes.binary_search(&lbl).unwrap();

    for r in 0..n_train {
        let ci = class_idx(train_y[r]);
        counts[ci] += 1;
        let row = &xtr[r * d..(r + 1) * d];
        for c in 0..d {
            means[ci][c] += row[c];
        }
    }
    for ci in 0..k_cls {
        for c in 0..d {
            means[ci][c] /= counts[ci] as f64;
        }
    }

    let dof = (n_train as isize - k_cls as isize).max(1) as f64;
    let mut cov = vec![vec![0.0; d]; d];
    for r in 0..n_train {
        let ci = class_idx(train_y[r]);
        let row = &xtr[r * d..(r + 1) * d];
        let mc = &means[ci];
        for i in 0..d {
            let di = row[i] - mc[i];
            for j in i..d {
                cov[i][j] += di * (row[j] - mc[j]);
            }
        }
    }
    for i in 0..d {
        for j in i..d {
            let v = cov[i][j] / dof;
            cov[i][j] = v;
            cov[j][i] = v;
        }
    }

    // Small diagonal stabilization handles collinear / d >= n cases cleanly
    let reg = if d >= n_train { 1e-2 } else { 1e-6 };
    for i in 0..d {
        cov[i][i] += reg;
    }

    let mut ws = Vec::with_capacity(k_cls);
    let mut bs = Vec::with_capacity(k_cls);
    let mut cov_solved = false;

    // Try direct solve; if singular due to exact zero-variance col, escalate shrinkage
    for attempt in 0..4 {
        let mut try_cov = cov.clone();
        if attempt > 0 {
            let bump = 10f64.powi(-(4 - attempt as i32));
            for i in 0..d {
                try_cov[i][i] += bump;
            }
        }
        let mut tmp_ws = Vec::with_capacity(k_cls);
        let mut ok = true;
        for ci in 0..k_cls {
            match linalg::solve(&try_cov, &means[ci]) {
                Ok(w) => tmp_ws.push(w),
                Err(_) => {
                    ok = false;
                    break;
                }
            }
        }
        if ok {
            for ci in 0..k_cls {
                let quad: f64 = means[ci].iter().zip(&tmp_ws[ci]).map(|(m, w)| m * w).sum();
                let prior = (counts[ci] as f64 / n_train as f64).ln();
                bs.push(-0.5 * quad + prior);
            }
            ws = tmp_ws;
            cov_solved = true;
            break;
        }
    }
    if !cov_solved {
        return Err("Failed to solve pooled covariance in lda_predict".into());
    }

    let mut preds = Vec::with_capacity(n_test);
    for te in 0..n_test {
        let row = &xte[te * d..(te + 1) * d];
        let mut best_c = 0;
        let mut best_score = f64::NEG_INFINITY;
        for ci in 0..k_cls {
            let lin: f64 = row.iter().zip(&ws[ci]).map(|(x, w)| x * w).sum();
            let score = lin + bs[ci];
            if score > best_score {
                best_score = score;
                best_c = ci;
            }
        }
        preds.push(classes[best_c]);
    }
    Ok(preds)
}

/// Mean sample-wise Silhouette score for binary cluster/batch labels (e.g. Dec2021 vs Apr2022).
pub fn binary_silhouette_mean(x_flat: &[f64], labels: &[i64], n: usize, d: usize) -> Result<f64, String> {
    if n < 2 || d == 0 || x_flat.len() != n * d || labels.len() != n {
        return Err("Invalid inputs for binary_silhouette_mean".into());
    }
    let mut uniq: Vec<i64> = labels.to_vec();
    uniq.sort_unstable();
    uniq.dedup();
    if uniq.len() < 2 {
        return Ok(0.0);
    }

    let mut sum_s = 0.0;
    for i in 0..n {
        let li = labels[i];
        let ri = &x_flat[i * d..(i + 1) * d];
        let mut same_sum = 0.0;
        let mut same_cnt = 0usize;
        let mut other_sums: std::collections::BTreeMap<i64, (f64, usize)> = std::collections::BTreeMap::new();

        for j in 0..n {
            if i == j {
                continue;
            }
            let rj = &x_flat[j * d..(j + 1) * d];
            let dist = ri
                .iter()
                .zip(rj)
                .map(|(a, b)| {
                    let df = a - b;
                    df * df
                })
                .sum::<f64>()
                .sqrt();
            if labels[j] == li {
                same_sum += dist;
                same_cnt += 1;
            } else {
                let entry = other_sums.entry(labels[j]).or_insert((0.0, 0));
                entry.0 += dist;
                entry.1 += 1;
            }
        }
        if same_cnt == 0 {
            continue;
        }
        let a_i = same_sum / same_cnt as f64;
        let b_i = other_sums
            .values()
            .filter(|&&(_, cnt)| cnt > 0)
            .map(|&(s, cnt)| s / cnt as f64)
            .fold(f64::INFINITY, f64::min);
        let denom = a_i.max(b_i);
        let s_i = if denom > 1e-15 { (b_i - a_i) / denom } else { 0.0 };
        sum_s += s_i;
    }
    Ok(sum_s / n as f64)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_standardize_and_pca_2d() {
        let x = vec![
            1.0, 2.0, 3.0,
            2.0, 4.0, 6.0,
            3.0, 6.0, 9.0,
            4.0, 8.0, 12.1,
        ];
        let proj = pca_2d(&x, 4, 3).unwrap();
        assert_eq!(proj.len(), 8);
        // PC1 variance must dominate PC2 on nearly collinear data
        let var1: f64 = (0..4).map(|i| proj[i * 2].powi(2)).sum();
        let var2: f64 = (0..4).map(|i| proj[i * 2 + 1].powi(2)).sum();
        assert!(var1 > var2 * 100.0);
    }

    #[test]
    fn test_pca_2d_dual_high_dim() {
        let x = vec![
            1.0, 0.0, 2.0, 3.0, 4.0, 5.0,
            2.0, 1.0, 4.0, 6.0, 8.0, 10.0,
            4.0, 2.0, 8.0, 12.0, 16.0, 20.0,
        ];
        let proj = pca_2d(&x, 3, 6).unwrap();
        assert_eq!(proj.len(), 6);
        assert!(proj.iter().all(|v| v.is_finite()));
    }

    #[test]
    fn test_knn_and_lda_linear_separable() {
        let train_x = vec![
            0.0, 0.0,
            0.2, 0.1,
            0.1, -0.1,
            5.0, 5.0,
            5.2, 4.9,
            4.8, 5.1,
        ];
        let train_y = vec![0, 0, 0, 1, 1, 1];
        let test_x = vec![0.05, 0.05, 5.05, 5.0];
        assert_eq!(knn_predict(&train_x, &train_y, &test_x, 6, 2, 2, 3).unwrap(), vec![0, 1]);
        assert_eq!(lda_predict(&train_x, &train_y, &test_x, 6, 2, 2).unwrap(), vec![0, 1]);
    }

    #[test]
    fn test_ridge_primal_and_dual() {
        // Exact linear target y = [2*x0 - x1 + 3, x0 + 4*x1 - 1]
        let train_x = vec![
            0.0, 0.0,
            1.0, 0.0,
            0.0, 1.0,
            1.0, 1.0,
            2.0, 1.0,
        ];
        let train_y = vec![
            3.0, -1.0,
            5.0, 0.0,
            2.0, 3.0,
            4.0, 4.0,
            6.0, 5.0,
        ];
        let test_x = vec![2.0, 0.0];
        let pred = ridge_predict(&train_x, &train_y, &test_x, 5, 1, 2, 2, 1e-6).unwrap();
        assert!((pred[0] - 7.0).abs() < 1e-3);
        assert!((pred[1] - 1.0).abs() < 1e-3);
    }

    #[test]
    fn test_binary_silhouette() {
        let x = vec![
            0.0, 0.0,
            0.1, 0.0,
            0.0, 0.1,
            10.0, 10.0,
            10.1, 10.0,
            10.0, 10.1,
        ];
        let sil = binary_silhouette_mean(&x, &[0, 0, 0, 1, 1, 1], 6, 2).unwrap();
        assert!(sil > 0.98);
    }
}
