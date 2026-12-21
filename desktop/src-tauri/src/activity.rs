//! Only scoped local activity is available to the webview.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use tauri::State;

#[derive(Deserialize, Serialize)]
struct Entry {
    time: String,
    action: String,
    status: String,
    detail: String,
    outcome: Option<String>,
    removal: Option<String>,
    selected_bytes: Option<u64>,
    measured_change_bytes: Option<i64>,
    recovery: Option<bool>,
}

#[derive(Deserialize, Serialize)]
struct Summary {
    records: usize,
    complete: usize,
    failed: usize,
    partial: usize,
    unknown: usize,
    selected_bytes: Option<u64>,
    selected_bytes_records: usize,
    measured_change_bytes: Option<i64>,
    measured_change_bytes_records: usize,
}

#[derive(Deserialize, Serialize)]
pub struct Activity {
    serial: String,
    date_from: Option<String>,
    date_to: Option<String>,
    summary: Summary,
    entries: Vec<Entry>,
}

#[tauri::command]
pub async fn phone_activity(
    engine: State<'_, Engine>,
    serial: String,
    date_from: Option<String>,
    date_to: Option<String>,
) -> Result<Activity, String> {
    let identity = format!("--serial={serial}");
    let mut args = vec![identity.as_str(), "journal"];
    if let Some(start) = date_from.as_deref() {
        args.extend(["--date-from", start]);
    }
    if let Some(end) = date_to.as_deref() {
        args.extend(["--date-to", end]);
    }
    let report: Activity =
        serde_json::from_value(engine.run(&args).await?).map_err(|_| "invalid_report")?;
    if report.serial != serial
        || report.date_from != date_from
        || report.date_to != date_to
        || report.entries.len() != report.summary.records
    {
        return Err("invalid_report".into());
    }
    Ok(report)
}
