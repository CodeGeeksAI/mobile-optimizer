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

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::{env, path::Path};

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
