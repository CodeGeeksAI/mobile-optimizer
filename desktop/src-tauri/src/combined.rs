//! Read-only grouping and revalidation. Approval uses each existing plan command.
use crate::{
    engine::Engine,
    selection::{FileIdentity, Selection},
    transfer::Mode,
};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::HashMap;
use tauri::State;

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Choice {
    Transfer,
    Trash,
    Skip,
}

#[derive(Deserialize, Serialize)]
pub struct Combined {
    serial: String,
    mode: Mode,
    conflicts: Vec<FileIdentity>,
    unresolved: usize,
    count: usize,
    bytes: u64,
    estimate: u64,
    transfer_count: usize,
    trash_count: usize,
    transfer: Option<Selection>,
    trash: Option<Selection>,
}

async fn resolve(
    engine: &Engine,
    serial: &str,
    mode: Mode,
    selection: Selection,
    choices: HashMap<String, Choice>,
) -> Result<Combined, String> {
    let args = [
        &format!("--serial={serial}"),
        "files",
        "combine",
        "--mode",
        mode.arg(),
        "--delete-category",
        "screenshot",
    ];
    let input = json!({"selection": selection, "choices": choices});
    let data = engine.run_input(&args, &input).await?;
    let result: Combined = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    let resolved = result.unresolved == 0;
    if result.serial != serial
        || result.mode != mode
        || result.estimate > result.bytes
        || result.unresolved > result.conflicts.len()
        || result.transfer_count.checked_add(result.trash_count)
            != result.count.checked_sub(result.unresolved)
        || result.transfer.is_some() != resolved
        || result.trash.is_some() != resolved
    {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[tauri::command]
pub async fn combine_files(
    engine: State<'_, Engine>,
    serial: String,
    mode: Mode,
    selection: Selection,
    choices: HashMap<String, Choice>,
) -> Result<Combined, String> {
    resolve(&engine, &serial, mode, selection, choices).await
}

#[derive(Deserialize, PartialEq, Copy, Clone)]
#[serde(rename_all = "lowercase")]
pub enum Step {
    Copy,
    Move,
    Trash,
}

#[derive(Deserialize)]
struct Check {
    serial: String,
    mode: Step,
    plan: String,
    status: String,
    count: usize,
    items: Vec<CheckedFile>,
    free_bytes: u64,
    bytes: u64,
}

#[derive(Deserialize)]
struct CheckedFile {
    outcome: String,
}

fn unchanged(data: Value, serial: &str, mode: Step, plan: &str) -> Result<bool, String> {
    let result: Check = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if result.serial != serial
        || result.mode != mode
        || result.plan != plan
        || result.status != "dry_run"
        || result.count == 0
        || result.items.len() != result.count
    {
        return Err("invalid_report".into());
    }
    Ok(result.items.iter().all(|i| i.outcome == "ready")
        && (mode != Step::Trash || result.free_bytes >= result.bytes))
}

#[tauri::command]
pub async fn recheck_step(
    engine: State<'_, Engine>,
    serial: String,
    mode: Step,
    plan: String,
) -> Result<bool, String> {
    let identity = format!("--serial={serial}");
    let reference = format!("--plan={plan}");
    let args: &[&str] = match mode {
        Step::Copy => &[&identity, "transfer", "run", "--mode", "copy", &reference],
        Step::Move => &[&identity, "transfer", "run", "--mode", "move", &reference],
        Step::Trash => &[&identity, "delete", "run", &reference],
    };
    unchanged(engine.run(args).await?, &serial, mode, &plan)
}

#[test]
fn separate_selections_and_refuse_changed_evidence() {
    use std::{env, path::Path};
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
    let fixture = root.join("tests/fixtures/bridge");
    let path = env::var_os("PATH").unwrap();
    let path = env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
    let engine = Engine::new(root);
    let serial = "FAKE123";
    tauri::async_runtime::block_on(async {
        let output = engine
            .command()
            .args([
                "--serial=FAKE123",
                "files",
                "scan",
                "--category",
                "image",
                "--date-from",
                "2023-01-01",
                "--date-to",
                "2023-12-31",
            ])
            .env("PATH", path)
            .env("FAKE_ADB_STATE", "device")
            .env("FAKE_SCAN", "combined")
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
        let data = engine.run_input(
            &["files", "select"],
            &json!({"action":"select-matching","serial":serial,"files":scan["data"]["files"],"scan_status":"complete"}),
        ).await.unwrap();
        let selected = || serde_json::from_value(data.clone()).unwrap();
        let first = resolve(&engine, serial, Mode::Move, selected(), HashMap::new())
            .await
            .unwrap();
        assert_eq!((first.count, first.unresolved, first.estimate), (3, 2, 18));
        assert!(first.transfer.is_none() && first.trash.is_none());
        let choices = HashMap::from([
            (first.conflicts[0].id.clone(), Choice::Trash),
            (first.conflicts[1].id.clone(), Choice::Skip),
        ]);
        let next = resolve(&engine, serial, Mode::Move, selected(), choices)
            .await
            .unwrap();
        assert_eq!(
            (next.transfer_count, next.trash_count, next.unresolved),
            (1, 1, 0)
        );
        assert!(next.transfer.is_some() && next.trash.is_some());
        let mut check = json!({"serial": serial, "mode":"trash","status":"dry_run","plan":"ref",
            "bytes":5,"free_bytes":7,"count":1,"items":[{"outcome":"changed"}]});
        assert!(!unchanged(check.clone(), serial, Step::Trash, "ref").unwrap());
        check["items"][0]["outcome"] = json!("ready");
        assert!(unchanged(check.clone(), serial, Step::Trash, "ref").unwrap());
        assert!(unchanged(check, serial, Step::Move, "ref").is_err());
    });
}
