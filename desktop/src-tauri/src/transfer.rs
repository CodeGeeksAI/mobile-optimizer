//! Only named actions and reviewed references reach the transfer engine.
use crate::{destinations::Kind, engine::Engine, selection::Selection};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::process::Stdio;
use tauri::{ipc::Channel, State};
use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::Command;

#[derive(Deserialize, Serialize, PartialEq, Copy, Clone)]
#[serde(rename_all = "lowercase")]
pub enum Mode {
    Copy,
    Move,
}

impl Mode {
    pub(crate) fn arg(self) -> &'static str {
        match self {
            Self::Copy => "copy",
            Self::Move => "move",
        }
    }
}

#[derive(Deserialize, Serialize)]
pub struct Destination {
    serial: String,
    destination: Option<String>,
    free_bytes: Option<u64>,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum Outcome {
    Ready,
    Archived,
    Copied,
    Collision,
    Unverified,
    Unavailable,
    Missing,
    Changed,
    Full,
    Pending,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Removal {
    Removed,
    Refused,
    Retained,
    Missing,
    Uncertain,
}

#[derive(Deserialize, Serialize)]
struct Item {
    id: String,
    path: String,
    size: u64,
    modified: u64,
    target: String,
    outcome: Outcome,
    removal: Option<Removal>,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Status {
    Preview,
    #[serde(rename = "dry_run")]
    DryRun,
    Complete,
    Partial,
    Paused,
}

#[derive(Deserialize, Serialize)]
pub struct Transfer {
    serial: String,
    mode: Mode,
    plan: String,
    destination: String,
    alias: Option<String>,
    destination_kind: Option<Kind>,
    destination_name: Option<String>,
    archive_label: Option<String>,
    capacity_bytes: Option<u64>,
    status: Status,
    cause: Option<String>,
    count: usize,
    bytes: u64,
    copied_bytes: u64,
    free_bytes: Option<u64>,
    estimate: u64,
    phone_free_before: Option<u64>,
    phone_free_after: Option<u64>,
    measured_change_bytes: Option<i64>,
    items: Vec<Item>,
}

#[derive(Deserialize, Serialize)]
pub struct Progress {
    serial: String,
    plan: String,
    count: usize,
    done: usize,
    item: Item,
}

#[tauri::command]
pub async fn transfer_destination(
    engine: State<'_, Engine>,
    serial: String,
    remember: Option<String>,
    forget: bool,
) -> Result<Destination, String> {
    let identity = format!("--serial={serial}");
    let mut args = vec![identity.as_str(), "transfer", "destination"];
    let folder;
    if let Some(path) = remember {
        folder = format!("--remember={path}");
        args.extend([&folder as &str, "--confirm"]);
    } else if forget {
        args.extend(["--forget", "--confirm"]);
    }
    let data = engine.run(&args).await?;
    let result: Destination = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if result.serial != serial {
        return Err("invalid_report".into());
    }
    Ok(result)
}

fn decode(data: Value, serial: &str, mode: Mode) -> Result<Transfer, String> {
    let result: Transfer = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    let bytes = result
        .items
        .iter()
        .try_fold(0u64, |sum, i| sum.checked_add(i.size));
    if result.serial != serial
        || result.mode != mode
        || result.count == 0
        || result.count != result.items.len()
        || bytes != Some(result.bytes)
        || result.copied_bytes > result.bytes
        || result.plan.len() != 64
        || !result.plan.bytes().all(|c| c.is_ascii_hexdigit())
    {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[tauri::command]
pub async fn transfer_plan(
    engine: State<'_, Engine>,
    serial: String,
    mode: Mode,
    selection: Selection,
    destination: Option<String>,
    alias: Option<String>,
    kind: Option<Kind>,
    label: Option<String>,
) -> Result<Transfer, String> {
    let identity = format!("--serial={serial}");
    let mut args = vec![identity.as_str(), "transfer", "plan", "--mode", mode.arg()];
    let target = match (destination, &alias) {
        (Some(_), Some(_)) => return Err("invalid_request".into()),
        (_, Some(name)) => Some(format!("--alias={name}")),
        (Some(path), _) => Some(format!("--dest={path}")),
        _ => None,
    };
    if let Some(target) = &target {
        args.push(target);
    }
    if let Some(value) = kind {
        if alias.is_none() {
            return Err("invalid_request".into());
        }
        args.extend(["--kind", value.arg()]);
    }
    let label_arg = label.map(|value| format!("--label={value}"));
    if let Some(value) = &label_arg {
        args.push(value);
    }
    let input = serde_json::to_value(selection).map_err(|_| "invalid_request")?;
    let data = engine.run_input(&args, &input).await?;
    let result = decode(data, &serial, mode)?;
    if !matches!(result.status, Status::Preview)
        || result.alias != alias
        || result.destination_kind != kind
        || (kind.is_some() && result.destination_name.is_none())
        || (label_arg.is_some() && result.archive_label.is_none())
        || (alias.is_some() && (result.capacity_bytes.is_none() || result.free_bytes.is_none()))
    {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[derive(Deserialize, Serialize)]
struct Job {
    plan: String,
    mode: Mode,
    cause: Option<String>,
    done: usize,
    count: usize,
    bytes: u64,
    copied_bytes: u64,
    destination: String,
    available: bool,
}

#[derive(Deserialize, Serialize)]
pub struct Pending {
    serial: String,
    jobs: Vec<Job>,
}

#[tauri::command]
pub async fn transfer_pending(
    engine: State<'_, Engine>,
    serial: String,
) -> Result<Pending, String> {
    let data = engine
        .run(&[&format!("--serial={serial}"), "transfer", "pending"])
        .await?;
    let result: Pending = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if result.serial != serial
        || result
            .jobs
            .iter()
            .any(|job| job.done > job.count || job.copied_bytes > job.bytes)
    {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[tauri::command]
pub async fn transfer_stop(
    engine: State<'_, Engine>,
    serial: String,
    plan: String,
    mode: Mode,
) -> Result<(), String> {
    let data = engine
        .run(&[
            &format!("--serial={serial}"),
            "transfer",
            "stop",
            "--mode",
            mode.arg(),
            &format!("--plan={plan}"),
            "--confirm",
        ])
        .await?;
    if data["serial"] != serial || data["plan"] != plan || data["requested"] != true {
        return Err("invalid_report".into());
    }
    Ok(())
}

#[tauri::command]
pub async fn review_resume(
    engine: State<'_, Engine>,
    serial: String,
    plan: String,
    mode: Mode,
) -> Result<Transfer, String> {
    let data = engine
        .run(&[
            format!("--serial={serial}").as_str(),
            "transfer",
            "resume",
            "--mode",
            mode.arg(),
            &format!("--plan={plan}"),
        ])
        .await?;
    let result = decode(data, &serial, mode)?;
    if result.plan != plan || !matches!(result.status, Status::DryRun) {
        return Err("invalid_report".into());
    }
    Ok(result)
}

async fn apply(
    mut cmd: Command,
    serial: String,
    mode: Mode,
    plan: String,
    resume: bool,
    mut notify: impl FnMut(Progress),
) -> Result<Transfer, String> {
    let mut child = cmd
        .args([
            format!("--serial={serial}").as_str(),
            "transfer",
            if resume { "resume" } else { "run" },
            "--mode",
            mode.arg(),
            &format!("--plan={plan}"),
            "--confirm",
        ])
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|_| "engine_unavailable")?;
    let stderr = child.stderr.take().ok_or("engine_failed")?;
    let output = tauri::async_runtime::spawn(child.wait_with_output());
    let mut lines = BufReader::new(stderr).lines();
    while let Some(line) = lines.next_line().await.map_err(|_| "engine_failed")? {
        // Never forward diagnostics or raw Android messages to the webview.
        if let Ok(progress) = serde_json::from_str::<Progress>(&line) {
            if progress.serial == serial && progress.plan == plan && progress.done <= progress.count
            {
                notify(progress);
            }
        }
    }
    let output = output
        .await
        .map_err(|_| "engine_failed")?
        .map_err(|_| "engine_failed")?;
    if !output.status.success() {
        return Err("engine_failed".into());
    }
    let mut report: Value = serde_json::from_slice(&output.stdout).map_err(|_| "invalid_report")?;
    let result = decode(report["data"].take(), &serial, mode)?;
    if result.plan != plan || matches!(result.status, Status::Preview | Status::DryRun) {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[tauri::command]
pub async fn transfer_run(
    engine: State<'_, Engine>,
    serial: String,
    mode: Mode,
    plan: String,
    resume: bool,
    confirm: bool,
    events: Channel<Progress>,
) -> Result<Transfer, String> {
    if !confirm {
        return Err("confirmation_required".into());
    }
    apply(engine.command(), serial, mode, plan, resume, |event| {
        let _ = events.send(event);
    })
    .await
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;
    use std::{env, fs, path::Path};
    use tokio::io::AsyncWriteExt;

    async fn input(command: &mut Command, request: Value) -> Value {
        let mut child = command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        child
            .stdin
            .take()
            .unwrap()
            .write_all(request.to_string().as_bytes())
            .await
            .unwrap();
        let output = child.wait_with_output().await.unwrap();
        assert!(output.status.success());
        let mut report: Value = serde_json::from_slice(&output.stdout).unwrap();
        report["data"].take()
    }

    #[test]
    fn exact_transfer_through_bridge_with_progress() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let fixture = root.join("tests/fixtures/bridge");
        let path = env::var_os("PATH").unwrap();
        let paths =
            env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
        let home = env::temp_dir().join(format!("test-transfer-{}", std::process::id()));
        fs::create_dir(&home).unwrap();
        let archive = home.join("archive");
        fs::create_dir(&archive).unwrap();
        let serial = "FAKE123";
        let command = || {
            let mut cmd = Engine::new(root.clone()).command();
            cmd.env("PATH", &paths)
                .env("MOBILE_OPTIMIZER_HOME", &home)
                .env("FAKE_ADB_STATE", "device")
                .env("FAKE_SCAN", "combined");
            cmd
        };
        tauri::async_runtime::block_on(async {
            let scan = command()
                .args(["--serial=FAKE123", "files", "scan"])
                .output()
                .await
                .unwrap();
            assert!(
                scan.status.success(),
                "Fixture scan failed ({}): {}",
                scan.status,
                String::from_utf8_lossy(&scan.stderr)
            );
            let files: Value = serde_json::from_slice(&scan.stdout).unwrap();
            let library = &files["data"]["files"];
            let draft = input(
                command().args(["assistant", "propose"]),
                json!({"question":"spostami tutte le foto sulla nas"}),
            )
            .await;
            assert!(draft.get("shared").is_none());
            let proposal = &draft["proposal"];
            assert_eq!(proposal["operation"], "move");
            assert!(proposal.get("confirm").is_none());
            let alias = proposal["destination_alias"].as_str().unwrap();
            assert_eq!(proposal["destination_kind"], "network");
            let criteria: crate::file_filters::Criteria =
                serde_json::from_value(proposal["criteria"].clone()).unwrap();
            let matches = input(
                command().args(["files", "filter"]),
                json!({"serial": serial, "files": library, "criteria": criteria}),
            )
            .await;
            assert_eq!(matches["uncertain"], json!([]));
            let matching = matches["matching"].as_array().unwrap();
            let photos: Vec<_> = library
                .as_array()
                .unwrap()
                .iter()
                .filter(|file| matching.contains(&file["id"]))
                .collect();
            assert_eq!(photos.len(), 2);
            let selected = input(
                command().args(["files", "select"]),
                json!({"serial": serial, "action":"select-matching", "files": photos,
                    "scan_status": files["data"]["status"]}),
            )
            .await;
            let selection: Selection = serde_json::from_value(selected).unwrap();
            let aliases = command()
                .args([
                    "--serial=FAKE123",
                    "transfer",
                    "aliases",
                    "--register=Workshop",
                    "--kind=network",
                    "--confirm",
                    "--dest",
                ])
                .arg(&archive)
                .output()
                .await
                .unwrap();
            let mut registry: Value = serde_json::from_slice(&aliases.stdout).unwrap();
            let _: crate::destinations::Registry =
                serde_json::from_value(registry["data"].take()).unwrap();
            for mode in [Mode::Copy, Mode::Move] {
                let mut preview_command = command();
                preview_command.args([
                    "--serial=FAKE123",
                    "transfer",
                    "plan",
                    "--mode",
                    mode.arg(),
                ]);
                if mode == Mode::Copy {
                    preview_command.arg("--dest").arg(&archive);
                } else {
                    preview_command.arg(format!("--alias={alias}"));
                    preview_command.arg("--kind=network");
                }
                let report = input(&mut preview_command, json!(selection)).await;
                let preview = decode(report, serial, mode).unwrap();
                assert!(matches!(preview.status, Status::Preview));
                if mode == Mode::Move {
                    assert_eq!(preview.alias.as_deref(), Some("nas"));
                    assert_eq!(preview.destination_name.as_deref(), Some("Workshop"));
                    assert!(matches!(preview.destination_kind, Some(Kind::Network)));
                    assert!(preview.capacity_bytes.unwrap() >= preview.free_bytes.unwrap());
                }
                assert_eq!(preview.estimate, if mode == Mode::Copy { 0 } else { 12 });
                if mode == Mode::Copy {
                    assert_eq!(fs::read_dir(&archive).unwrap().count(), 0);
                    let mut unplugged = command();
                    unplugged.env("FAKE_TRANSFER_INTERRUPT", "yes");
                    let paused = apply(
                        unplugged,
                        serial.into(),
                        mode,
                        preview.plan.clone(),
                        false,
                        |_| {},
                    )
                    .await
                    .unwrap();
                    assert!(matches!(paused.status, Status::Paused));
                    let output = command()
                        .args(["--serial=FAKE123", "transfer", "pending"])
                        .output()
                        .await
                        .unwrap();
                    let mut report: Value = serde_json::from_slice(&output.stdout).unwrap();
                    let pending: Pending = serde_json::from_value(report["data"].take()).unwrap();
                    assert_eq!(pending.jobs[0].plan, preview.plan);
                    assert!(pending.jobs[0].available);
                    assert_eq!(pending.jobs[0].copied_bytes, 0);
                }
                let mut progress = Vec::new();
                let result = apply(
                    command(),
                    serial.into(),
                    mode,
                    preview.plan,
                    mode == Mode::Copy,
                    |event| progress.push(event),
                )
                .await
                .unwrap();
                assert_eq!(progress.len(), 2);
                if mode == Mode::Copy {
                    assert!(matches!(progress[0].item.outcome, Outcome::Copied));
                    assert_eq!(result.copied_bytes, 12);
                } else {
                    assert_eq!(result.copied_bytes, 0);
                    for item in &result.items {
                        assert!(matches!(item.outcome, Outcome::Archived));
                        assert!(matches!(item.removal, Some(Removal::Removed)));
                    }
                    assert_eq!(result.measured_change_bytes, Some(0));
                }
                assert!(matches!(result.status, Status::Complete));
                assert_eq!(
                    fs::read(archive.join("2023/01/IMG_20230101.jpg")).unwrap(),
                    b"picture"
                );
                assert_eq!(
                    fs::read(archive.join("2024/01/IMG_20240104.jpg")).unwrap(),
                    b"newer"
                );
            }
        });
        fs::remove_dir_all(&home).unwrap();
    }
}
