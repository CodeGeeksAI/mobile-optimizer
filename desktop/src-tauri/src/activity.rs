//! Only scoped local activity is available to the webview.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tauri::State;

#[derive(Deserialize, Serialize, PartialEq, Eq, PartialOrd, Ord)]
#[serde(rename_all = "lowercase")]
enum Phase {
    Destination,
    Source,
    Search,
    Copy,
    Sync,
    Verify,
    Publish,
    Remove,
}

#[derive(Deserialize, Serialize)]
struct Timings {
    preview_us: BTreeMap<Phase, u64>,
    execution_us: BTreeMap<Phase, u64>,
}

#[derive(Deserialize, Serialize)]
struct AppRestore {
    record: String,
    package: String,
}

#[derive(Deserialize, Serialize)]
struct Entry {
    animation_restore: Option<String>,
    current: Option<crate::performance::Animations>,
    observed: Option<crate::performance::Animations>,
    app_restore: Option<AppRestore>,
    time: String,
    action: String,
    status: String,
    detail: String,
    outcome: Option<String>,
    removal: Option<String>,
    selected_bytes: Option<u64>,
    measured_change_bytes: Option<i64>,
    recovery: Option<bool>,
    timings: Option<Timings>,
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

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn activity_accepts_only_known_transfer_intervals() {
        let mut data = json!({
            "preview_us": {"search": 100},
            "execution_us": {"copy": 3456, "sync": 8, "publish": 64},
        });
        let measured: Timings = serde_json::from_value(data.clone()).unwrap();
        assert_eq!(serde_json::to_value(measured).unwrap(), data);
        data["execution_us"]["unexpected"] = json!(42);
        assert!(serde_json::from_value::<Timings>(data).is_err());
    }
}
