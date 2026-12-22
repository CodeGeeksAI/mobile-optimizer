//! Dated aggregates for one offline profile. No device commands or inventories.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use tauri::State;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Sample {
    measured_at: String,
    source: String,
    phase: String,
    status: Option<String>,
    pair: Option<u64>,
    free_bytes: Option<u64>,
    available_ram_bytes: Option<u64>,
    temperature_c: Option<f64>,
    cpu_percent: Option<f64>,
    cores: Option<u16>,
    sample_seconds: Option<u16>,
    comparable_cpu: Option<bool>,
}

#[derive(Deserialize, Serialize)]
pub struct History {
    date_from: String,
    date_to: String,
    retention_days: u16,
    samples: Vec<Sample>,
}

fn period(
    days: Option<u16>,
    start: Option<&str>,
    end: Option<&str>,
) -> Result<Vec<String>, String> {
    match (days, start, end) {
        (Some(n @ (7 | 30 | 90)), None, None) => Ok(vec![format!("--days={n}")]),
        (None, Some(a), Some(b)) if a <= b => Ok(vec![format!("--from={a}"), format!("--to={b}")]),
        _ => Err("invalid_request".into()),
    }
}

#[tauri::command]
pub async fn diagnostic_history(
    engine: State<'_, Engine>,
    serial: String,
    days: Option<u16>,
    date_from: Option<String>,
    date_to: Option<String>,
) -> Result<History, String> {
    let range = period(days, date_from.as_deref(), date_to.as_deref())?;
    let identity = format!("--serial={serial}");
    let mut args = vec![identity.as_str(), "diagnostics"];
    args.extend(range.iter().map(String::as_str));
    let report: History =
        serde_json::from_value(engine.run(&args).await?).map_err(|_| "invalid_report")?;
    if date_from.is_some_and(|date| date != report.date_from)
        || date_to.is_some_and(|date| date != report.date_to)
    {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[tauri::command]
pub async fn set_diagnostic_retention(
    engine: State<'_, Engine>,
    serial: String,
    days: u16,
) -> Result<(), String> {
    if !(1..=3650).contains(&days) {
        return Err("invalid_request".into());
    }
    let report = engine
        .run(&[
            &format!("--serial={serial}"),
            "diagnostics",
            &format!("--retention={days}"),
            "--confirm",
        ])
        .await?;
    if report["retention_days"] != days {
        return Err("invalid_report".into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn diagnostic_history_ranges_cannot_add_flags_or_inventories() {
        assert_eq!(period(Some(7), None, None).unwrap(), ["--days=7"]);
        assert!(period(Some(9), None, None).is_err());
        assert!(period(None, Some("2026-03-01"), Some("2026-02-01")).is_err());
        assert_eq!(
            period(None, Some("--confirm"), Some("2026-03-01")).unwrap()[0],
            "--from=--confirm"
        );
        let mut sample = json!({"source":"performance", "phase":"reading", "measured_at":"2026-03-01T10:00:00Z", "free_bytes":0});
        assert!(serde_json::from_value::<Sample>(sample.clone()).is_ok());
        sample["by_cpu"] = json!([]);
        assert!(serde_json::from_value::<Sample>(sample).is_err());
    }
}
