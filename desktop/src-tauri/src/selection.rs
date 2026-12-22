//! A local edit of the exact scan evidence to pass to operation previews.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeMap;
use tauri::State;

#[derive(Deserialize, Serialize)]
pub(crate) struct FileIdentity {
    pub(crate) id: String,
    path: String,
    pub(crate) size: u64,
    modified: u64,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum ScanStatus {
    Scanning,
    Complete,
    Partial,
    Cancelled,
    Failed,
}

#[derive(Deserialize, Serialize)]
struct Scope {
    count: usize,
    status: ScanStatus,
}

#[derive(Deserialize, Serialize)]
struct Snapshot {
    files: Vec<FileIdentity>,
    #[serde(default)]
    manual: Vec<String>,
    #[serde(default)]
    set_aside: Vec<String>,
    #[serde(default)]
    captured_ms: BTreeMap<String, u64>,
    excluded: Vec<String>,
    scope: Option<Scope>,
}

#[derive(Deserialize, Serialize)]
pub struct Selection {
    serial: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    sequence: Option<String>,
    #[serde(flatten)]
    snapshot: Snapshot,
    #[serde(default)]
    needs_review: Vec<String>,
    previous: Option<Snapshot>,
    count: usize,
    bytes: u64,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
enum Action {
    Mark,
    Unmark,
    SelectMatching,
    AddMatching,
    Narrow,
    ForRemoval,
    Clear,
    Undo,
}

#[derive(Deserialize, Serialize)]
pub struct Edit {
    serial: String,
    action: Action,
    #[serde(skip_serializing_if = "Option::is_none")]
    files: Option<Vec<crate::file_filters::Candidate>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    scan_status: Option<ScanStatus>,
    id: Option<String>,
    selection: Option<Selection>,
}

fn decode(data: Value, serial: &str) -> Result<Selection, String> {
    let result: Selection = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    let bytes = result
        .snapshot
        .files
        .iter()
        .try_fold(0u64, |total, file| total.checked_add(file.size));
    if result.serial != serial
        || result.snapshot.files.len() != result.count
        || bytes != Some(result.bytes)
    {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[tauri::command]
pub async fn edit_selection(engine: State<'_, Engine>, edit: Edit) -> Result<Selection, String> {
    let input = serde_json::to_value(&edit).map_err(|_| "invalid_request")?;
    let data = engine
        .run_input(
            &[&format!("--serial={}", edit.serial), "files", "select"],
            &input,
        )
        .await?;
    decode(data, &edit.serial)
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Media {
    All,
    Image,
    Video,
}

#[derive(Deserialize, Serialize)]
pub struct ArchiveRequest {
    serial: String,
    status: ScanStatus,
    files: Vec<crate::file_filters::Candidate>,
    roots: Vec<String>,
    kind: Media,
    before_year: Option<u16>,
    min_size_mb: u64,
}

#[derive(Deserialize, Serialize)]
struct Year {
    year: String,
    count: usize,
    bytes: u64,
}

#[derive(Serialize)]
pub struct Archive {
    selection: Selection,
    years: Vec<Year>,
}

async fn summarize(engine: &Engine, request: ArchiveRequest) -> Result<Archive, String> {
    let input = serde_json::to_value(&request).map_err(|_| "invalid_request")?;
    let mut data = engine
        .run_input(
            &[&format!("--serial={}", request.serial), "files", "archive"],
            &input,
        )
        .await?;
    let selection = decode(data["selection"].take(), &request.serial)?;
    let years: Vec<Year> =
        serde_json::from_value(data["years"].take()).map_err(|_| "invalid_report")?;
    let totals = years
        .iter()
        .try_fold((0usize, 0u64), |(count, bytes), row| {
            Some((count.checked_add(row.count)?, bytes.checked_add(row.bytes)?))
        });
    if totals != Some((selection.count, selection.bytes)) {
        return Err("invalid_report".into());
    }
    Ok(Archive { selection, years })
}

#[tauri::command]
pub async fn archive_by_year(
    engine: State<'_, Engine>,
    request: ArchiveRequest,
) -> Result<Archive, String> {
    summarize(&engine, request).await
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::{env, path::Path};

    #[test]
    fn archive_by_year_binds_the_phone_and_exact_files() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let engine = Engine::new(root);
        let mut request: ArchiveRequest = serde_json::from_value(json!({
            "serial": "FAKE123", "status": "partial", "kind": "all",
            "before_year": 2024, "min_size_mb": 0,
            "roots": ["/sdcard/DCIM", "/sdcard/DCIM/Camera"],
            "files": [
                {"id": "0cf3b60220c938ab74f91a9b3602f6aac25d898c1e1c8f6972bc925ff756c6dd",
                "path": "/sdcard/DCIM/Camera/IMG_20200630.jpg", "size": 6, "modified": 1700000000},
                {"id": "e0955e5d77b1e18005dcdc94e1ff14d7cc3e65fff6268268e18cb5272c2cc777",
                "path": "/sdcard/DCIM/a.mp4", "size": 8, "modified": 1700000000},
                {"id": "2dbfbc502ac91c16d173683985e26d16ec98ff096c63a07a726dd6a1fc4f2574",
                "path": "/sdcard/DCIM/20240101.mp4", "size": 10, "modified": 1700000000}
            ]
        }))
        .unwrap();
        tauri::async_runtime::block_on(async {
            let input = serde_json::to_value(&request).unwrap();
            let result = summarize(&engine, serde_json::from_value(input).unwrap())
                .await
                .unwrap();
            assert_eq!(result.selection.count, 2);
            assert_eq!(result.selection.bytes, 14);
            assert_eq!(result.years[0].year, "2020");
            assert_eq!(result.years[1].year, "2023");
            request.serial = "FAKE456".into();
            assert!(summarize(&engine, request).await.is_err());
        });
    }

    #[test]
    fn edit_a_real_scan_snapshot_through_the_engine() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let fixture = root.join("tests/fixtures/bridge");
        let path = env::var_os("PATH").unwrap();
        let path =
            env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
        let engine = Engine::new(root);
        tauri::async_runtime::block_on(async {
            let output = engine
                .command()
                .args(["--serial=FAKE123", "files", "scan"])
                .env("PATH", path)
                .env("FAKE_ADB_STATE", "device")
                .env("FAKE_SCAN", "large")
                .output()
                .await
                .unwrap();
            assert!(
                output.status.success(),
                "Fixture scan failed ({}): {}",
                output.status,
                String::from_utf8_lossy(&output.stderr)
            );
            let scan: Value = serde_json::from_slice(&output.stdout).unwrap();
            let files = &scan["data"]["files"].as_array().unwrap()[..2];
            let input = json!({"serial": "FAKE123", "action": "select-matching", "scan_status": "scanning", "files": files});
            let edit: Edit = serde_json::from_value(input).unwrap();
            let args = ["--serial=FAKE123", "files", "select"];
            let data = engine
                .run_input(&args, &serde_json::to_value(edit).unwrap())
                .await
                .unwrap();
            assert!(decode(data.clone(), "FAKE456").is_err());
            let selected = decode(data, "FAKE123").unwrap();
            assert_eq!((selected.count, selected.bytes), (2, 20));
            assert_eq!(
                selected.snapshot.files[0].id,
                files[0]["id"].as_str().unwrap()
            );
            let remove = json!({"serial": "FAKE123", "action": "unmark", "id": files[0]["id"], "selection": selected});
            let data = engine.run_input(&args, &remove).await.unwrap();
            let selected = decode(data, "FAKE123").unwrap();
            assert_eq!((selected.count, selected.bytes), (1, 10));
            assert_eq!(
                selected.snapshot.excluded,
                [files[0]["id"].as_str().unwrap()]
            );
            let mark = json!({"serial": "FAKE123", "action": "mark",
                "files": [files[1]], "id": files[1]["id"], "selection": selected});
            let data = engine.run_input(&args, &mark).await.unwrap();
            let marked = decode(data, "FAKE123").unwrap();
            let edit: Edit = serde_json::from_value(json!({"serial": "FAKE123",
                "action": "for-removal", "selection": marked}))
            .unwrap();
            let data = engine
                .run_input(&args, &serde_json::to_value(edit).unwrap())
                .await
                .unwrap();
            let reviewed = decode(data, "FAKE123").unwrap();
            assert_eq!(reviewed.snapshot.manual, [files[1]["id"].as_str().unwrap()]);
            assert_eq!(
                reviewed.snapshot.excluded,
                [files[0]["id"].as_str().unwrap()]
            );
            assert!(reviewed.needs_review.is_empty());
            assert_eq!((reviewed.count, reviewed.bytes), (1, 10));
        });
    }
}
