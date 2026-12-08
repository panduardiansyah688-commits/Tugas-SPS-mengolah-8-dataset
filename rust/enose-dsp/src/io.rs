use std::collections::HashMap;
use std::fs::File;
use std::io::{BufRead, BufReader};

#[derive(Clone, Debug)]
pub struct UnifiedRecording {
    pub dataset: String,
    pub name: String,
    pub label: String,
    pub fs: f64,
    pub channels: Vec<String>,
    pub time: Vec<f64>,
    pub columns: Vec<Vec<f64>>,
}

pub fn load_unified_csv(path: &str) -> Result<UnifiedRecording, String> {
    let file = File::open(path).map_err(|e| format!("Failed to open {path}: {e}"))?;
    let reader = BufReader::new(file);
    let mut lines = reader.lines();

    let mut meta: HashMap<String, String> = HashMap::new();
    let mut header_line = String::new();

    if let Some(first_res) = lines.next() {
        let first = first_res.map_err(|e| format!("Read error: {e}"))?;
        let trimmed = first.trim();
        if let Some(body) = trimmed.strip_prefix('#') {
            for part in body.split(';') {
                if let Some((k, v)) = part.split_once('=') {
                    meta.insert(k.trim().to_string(), v.trim().to_string());
                }
            }
            if let Some(second_res) = lines.next() {
                header_line = second_res.map_err(|e| format!("Read error: {e}"))?;
            }
        } else {
            header_line = trimmed.to_string();
        }
    }

    if header_line.is_empty() {
        return Err("Missing CSV header".into());
    }
    let headers: Vec<String> = header_line
        .split(',')
        .map(|s| s.trim().to_string())
        .collect();
    if headers.len() < 2 {
        return Err("CSV must have time_s plus at least one sensor channel".into());
    }
    let channels = headers[1..].to_vec();
    let n_ch = channels.len();
    let mut time = Vec::new();
    let mut columns = vec![Vec::new(); n_ch];

    for line_res in lines {
        let line = line_res.map_err(|e| format!("Read error: {e}"))?;
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }
        let parts: Vec<&str> = trimmed.split(',').collect();
        if parts.len() < n_ch + 1 {
            continue;
        }
        let t_val: f64 = parts[0]
            .trim()
            .parse()
            .map_err(|e| format!("Invalid time value: {e}"))?;
        time.push(t_val);
        for c in 0..n_ch {
            let v: f64 = parts[c + 1]
                .trim()
                .parse()
                .map_err(|e| format!("Invalid sensor value: {e}"))?;
            columns[c].push(v);
        }
    }

    let fs = if let Some(fs_str) = meta.get("fs") {
        fs_str.parse::<f64>().unwrap_or(1.0)
    } else if time.len() > 1 {
        let dt = time[1] - time[0];
        if dt > 0.0 { 1.0 / dt } else { 1.0 }
    } else {
        1.0
    };

    Ok(UnifiedRecording {
        dataset: meta.get("dataset").cloned().unwrap_or_else(|| "unknown".into()),
        name: meta.get("name").cloned().unwrap_or_else(|| "recording".into()),
        label: meta.get("label").cloned().unwrap_or_else(|| "unknown".into()),
        fs,
        channels,
        time,
        columns,
    })
}
