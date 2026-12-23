//! On-demand readings for the active workspace. Process names stay in this view.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use tauri::State;

#[derive(Debug, Deserialize, Serialize)]
struct MemoryProcess {
    name: String,
    pss_bytes: u64,
}

#[derive(Debug, Deserialize, Serialize)]
struct CpuProcess {
    name: String,
    core_percent: f64,
    resident_bytes: u64,
}

#[derive(Debug, Deserialize, Serialize)]
pub(crate) struct Animations {
    window_animation_scale: Option<String>,
    transition_animation_scale: Option<String>,
    animator_duration_scale: Option<String>,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct PerformanceReport {
    serial: String,
    measured_at: String,
    top: u16,
    available_ram_bytes: Option<u64>,
    total_ram_bytes: Option<u64>,
    swap_free_bytes: Option<u64>,
    swap_total_bytes: Option<u64>,
    free_bytes: Option<u64>,
    total_bytes: Option<u64>,
    cpu_percent: Option<f64>,
    cores: Option<u16>,
    sample_seconds: u16,
    load: Option<[f64; 3]>,
    temperature_c: Option<f64>,
    hot: bool,
    low_storage: bool,
    animations: Animations,
    by_memory: Option<Vec<MemoryProcess>>,
    by_cpu: Option<Vec<CpuProcess>>,
}

pub(crate) fn decode(
    data: serde_json::Value,
    serial: &str,
    top: u16,
) -> Result<PerformanceReport, String> {
    let report: PerformanceReport = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if report.serial != serial || report.top != top || report.sample_seconds != 2 {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[tauri::command]
pub async fn performance_report(
    engine: State<'_, Engine>,
    serial: String,
    top: u16,
) -> Result<PerformanceReport, String> {
    if !(1..=100).contains(&top) {
        return Err("invalid_request".into());
    }
    let argument = format!("--serial={serial}");
    let count = format!("--top={top}");
    let data = engine
        .run(&[&argument, "performance", "report", &count])
        .await?;
    decode(data, &serial, top)
}
