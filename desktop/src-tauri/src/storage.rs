use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use tauri::State;

#[derive(Debug, Deserialize, Serialize)]
pub struct StorageReport {
    serial: String,
    measured_at: String,
    root: String,
    top: Option<u64>,
    total_bytes: u64,
    used_bytes: u64,
    free_bytes: u64,
    android_categories: AndroidCategories,
    files: Files,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum CategoryStatus {
    Cached,
    Unavailable,
}

#[derive(Debug, Deserialize, Serialize)]
struct AndroidCategories {
    status: CategoryStatus,
    rows: Vec<AndroidCategory>,
}

#[derive(Debug, Deserialize, Serialize)]
struct AndroidCategory {
    name: String,
    bytes: u64,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum ScanStatus {
    Complete,
    Partial,
    Unavailable,
}

#[derive(Debug, Deserialize, Serialize)]
struct Files {
    status: ScanStatus,
    count: Option<u64>,
    bytes: Option<u64>,
    categories: Vec<FileCategory>,
    folders: Vec<Folder>,
    largest: Vec<LargeFile>,
}

#[derive(Debug, Deserialize, Serialize)]
struct FileCategory {
    name: String,
    count: u64,
    bytes: u64,
}

#[derive(Debug, Deserialize, Serialize)]
struct Folder {
    path: String,
    count: u64,
    bytes: u64,
}

#[derive(Debug, Deserialize, Serialize)]
struct LargeFile {
    path: String,
    category: String,
    modified: String,
    bytes: u64,
}

pub(crate) fn decode(
    data: serde_json::Value,
    serial: &str,
    root: &str,
    top: u64,
) -> Result<StorageReport, String> {
    let report: StorageReport = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if report.serial != serial
        || report.root != format!("{}/", root.trim_end_matches('/'))
        || report.top != Some(top)
    {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[tauri::command]
pub async fn storage_report(
    engine: State<'_, Engine>,
    serial: String,
    root: String,
    top: u64,
) -> Result<StorageReport, String> {
    let data = engine
        .run(&[
            &format!("--serial={serial}"),
            "storage",
            "--save",
            &format!("--root={root}"),
            &format!("--top={top}"),
        ])
        .await?;
    decode(data, &serial, &root, top)
}

#[derive(Deserialize)]
struct SavedReport {
    serial: String,
    report: Option<StorageReport>,
}

#[tauri::command]
pub async fn saved_storage_report(
    engine: State<'_, Engine>,
    serial: String,
) -> Result<Option<StorageReport>, String> {
    let argument = format!("--serial={serial}");
    let data = engine.run(&[&argument, "storage", "--saved"]).await?;
    let envelope: SavedReport = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if envelope.serial != serial
        || envelope
            .report
            .as_ref()
            .is_some_and(|report| report.serial != serial)
    {
        return Err("invalid_report".into());
    }
    Ok(envelope.report)
}

#[derive(Deserialize, Serialize)]
pub struct StorageSuggestions {
    serial: String,
    measured_at: String,
    status: ScanStatus,
    sources: Vec<String>,
    gaps: Vec<String>,
    suggestions: Vec<StorageSuggestion>,
}

#[derive(Deserialize, Serialize)]
struct StorageSuggestion {
    kind: String,
    count: u64,
    bytes: u64,
    criteria: serde_json::Value,
}

#[tauri::command]
pub async fn storage_suggestions(
    engine: State<'_, Engine>,
    serial: String,
) -> Result<StorageSuggestions, String> {
    let argument = format!("--serial={serial}");
    let data = engine.run(&[&argument, "storage", "--suggestions"]).await?;
    let report: StorageSuggestions = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if report.serial != serial {
        return Err("invalid_report".into());
    }
    Ok(report)
}
