use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use serde_json::json;
use tauri::State;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Criteria {
    source: Option<String>,
    category: Option<String>,
    name: String,
    exact_name: bool,
    min_bytes: Option<u64>,
    max_bytes: Option<u64>,
    date_from: Option<String>,
    date_to: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    date_basis: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    exclude_month: Option<u8>,
    #[serde(skip_serializing_if = "Option::is_none")]
    exclude_year: Option<u16>,
    #[serde(skip_serializing_if = "Option::is_none")]
    largest: Option<u16>,
    #[serde(skip_serializing_if = "Option::is_none")]
    latest: Option<u16>,
}

#[derive(Serialize, Deserialize)]
pub struct Candidate {
    id: String,
    path: String,
    size: u64,
    modified: u64,
    captured: Option<String>,
    downloaded: Option<String>,
    captured_ms: Option<u64>,
    downloaded_ms: Option<u64>,
}

#[derive(Serialize, Deserialize)]
pub struct Matches {
    serial: String,
    matching: Vec<String>,
    uncertain: Vec<String>,
    dates: std::collections::HashMap<String, Evidence>,
}

#[derive(Serialize, Deserialize)]
struct Evidence {
    day: Option<String>,
    source: String,
}

#[tauri::command]
pub async fn filter_files(
    engine: State<'_, Engine>,
    serial: String,
    criteria: Criteria,
    files: Vec<Candidate>,
) -> Result<Matches, String> {
    let input = json!({"serial": serial, "criteria": criteria, "files": files});
    let data = engine
        .run_input(&[&format!("--serial={serial}"), "files", "filter"], &input)
        .await?;
    let result: Matches = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if result.serial != serial {
        return Err("invalid_report".into());
    }
    Ok(result)
}
