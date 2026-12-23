use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use tauri::State;

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum Status {
    Ok,
    Info,
    Warning,
    Unavailable,
}

#[derive(Debug, Deserialize, Serialize)]
struct Reading<T> {
    value: Option<T>,
    status: Status,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct HealthSummary {
    serial: String,
    measured_at: String,
    security_patch: Option<String>,
    charge_percent: Reading<u8>,
    battery_condition: Reading<u8>,
    temperature_c: Reading<f64>,
    free_bytes: Reading<u64>,
    available_ram_bytes: Reading<u64>,
    uptime_days: Reading<u64>,
    patch_age_days: Reading<u64>,
}

pub(crate) fn decode(data: serde_json::Value, serial: &str) -> Result<HealthSummary, String> {
    let report: HealthSummary = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if report.serial != serial {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[tauri::command]
pub async fn health_summary(
    engine: State<'_, Engine>,
    serial: String,
) -> Result<HealthSummary, String> {
    let argument = format!("--serial={serial}");
    let args = [&*argument, "health", "--summary"];
    let read = engine.run(&args);
    let data = tokio::time::timeout(std::time::Duration::from_secs(15), read)
        .await
        .map_err(|_| "adb_error")??;
    decode(data, &serial)
}
