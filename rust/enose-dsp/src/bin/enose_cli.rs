use std::env;
use std::process;

use enose_dsp::io::load_unified_csv;
use enose_dsp::pipeline::run_pipeline;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 3 {
        eprintln!(
            "Usage: enose-cli <csv_path> <channel_idx> [filter=butter_lowpass] [size=21] [cutoff_frac=0.2] [order=4]"
        );
        process::exit(1);
    }

    let path = &args[1];
    let ch: usize = args[2].parse().unwrap_or(0);
    let filt = args.get(3).map(String::as_str).unwrap_or("butter_lowpass");
    let size: usize = args.get(4).and_then(|s| s.parse().ok()).unwrap_or(21);
    let cutoff: f64 = args.get(5).and_then(|s| s.parse().ok()).unwrap_or(0.2);
    let order: usize = args.get(6).and_then(|s| s.parse().ok()).unwrap_or(4);

    let rec = match load_unified_csv(path) {
        Ok(r) => r,
        Err(e) => {
            eprintln!("Error loading CSV: {e}");
            process::exit(1);
        }
    };

    if ch >= rec.columns.len() {
        eprintln!(
            "Channel index {ch} out of range (available: 0..{})",
            rec.columns.len().saturating_sub(1)
        );
        process::exit(1);
    }

    let res = match run_pipeline(
        &rec.columns[ch],
        rec.fs,
        "none",
        10,
        filt,
        size,
        cutoff,
        order,
        3.0,
        true,
        "hann",
    ) {
        Ok(r) => r,
        Err(e) => {
            eprintln!("Pipeline error: {e}");
            process::exit(1);
        }
    };

    println!(
        "dataset={} name={} label={} channel={} fs={} Hz N={}",
        rec.dataset,
        rec.name,
        rec.label,
        rec.channels[ch],
        rec.fs,
        rec.time.len()
    );
    println!(
        "filter={} size={} cutoff={}xNyq order={} taps={}/{} time={:.3} ms",
        filt, size, cutoff, order, res.taps_b, res.taps_a, res.compute_ms
    );
    println!("peak={:.6}", res.features.peak);
    println!("t_peak={:.6}", res.features.t_peak);
    println!("steady_state={:.6}", res.features.steady_state);
    println!("area={:.6}", res.features.area);
    println!("max_slope={:.6}", res.features.max_slope);
    println!("min_slope={:.6}", res.features.min_slope);
    println!("rise_time_10_90={:.6}", res.features.rise_time_10_90);
    println!("energy={:.6}", res.features.energy);
    println!(
        "spectral_centroid_bin={:.6}",
        res.features.spectral_centroid_bin
    );
    println!("snr_db={:.6}", res.snr_db);
}
