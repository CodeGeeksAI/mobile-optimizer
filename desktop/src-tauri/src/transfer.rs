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

#[derive(Deserialize, Serialize, PartialEq, Copy, Clone)]
#[serde(rename_all = "kebab-case")]
pub enum Layout {
    YearMonth,
    Original,
    Flat,
}

impl Layout {
    pub(crate) fn arg(self) -> &'static str {
        match self {
            Self::YearMonth => "year-month",
            Self::Original => "original",
            Self::Flat => "flat",
        }
    }
}

#[derive(Deserialize, Serialize)]
pub struct FolderLayout {
    serial: String,
    destination: String,
    binding: String,
    layout: Layout,
    inherited: bool,
    dry_run: bool,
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
    duplicate_search: bool,
    layout: Option<Layout>,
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

#[derive(Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "lowercase")]
enum Phase {
    Destination,
    Source,
    Search,
    Copy,
    Verify,
    Remove,
}

#[derive(Deserialize, Serialize)]
#[serde(untagged)]
enum Update {
    Phase { phase: Phase },
    File { item: Item },
}

#[derive(Deserialize, Serialize)]
pub struct Progress {
    serial: String,
    plan: Option<String>,
    count: usize,
    done: usize,
    #[serde(flatten)]
    update: Update,
}

// One process and one channel per invocation, including a fresh channel for
// each attempt on the same plan. Never forward diagnostics to the webview.
pub(crate) async fn stream(
    mut cmd: Command,
    args: &[&str],
    input: Option<&Value>,
    serial: &str,
    plan: Option<&str>,
    mut notify: impl FnMut(Progress),
) -> Result<Value, String> {
    cmd.args(args).arg("--phases").stderr(Stdio::piped());
    let mut child = if let Some(input) = input {
        Engine::spawn_with_input(cmd, &[], input).await?
    } else {
        cmd.stdout(Stdio::piped())
            .spawn()
            .map_err(|_| "engine_unavailable")?
    };
    let stderr = child.stderr.take().ok_or("engine_failed")?;
    let output = tauri::async_runtime::spawn(child.wait_with_output());
    let mut lines = BufReader::new(stderr).lines();
    while let Some(line) = lines.next_line().await.map_err(|_| "engine_failed")? {
        if let Ok(progress) = serde_json::from_str::<Progress>(&line) {
            if progress.serial == serial
                && progress.plan.as_deref() == plan
                && progress.count > 0
                && progress.done <= progress.count
                && (plan.is_some()
                    || matches!(progress.update, Update::Phase { .. })
                        && (progress.done == 0 || args.get(1) == Some(&"delete")))
            {
                notify(progress);
            }
        }
    }
    let output = output
        .await
        .map_err(|_| "engine_failed")?
        .map_err(|_| "engine_failed")?;
    crate::engine::decode(args, output)
}

fn search_args(enabled: Option<bool>) -> Vec<&'static str> {
    let mut args = vec!["transfer", "duplicate-search"];
    if let Some(value) = enabled {
        args.extend(["--set", if value { "on" } else { "off" }, "--confirm"]);
    }
    args
}

#[tauri::command]
pub async fn transfer_duplicate_search(
    engine: State<'_, Engine>,
    enabled: Option<bool>,
) -> Result<bool, String> {
    let data = engine.run(&search_args(enabled)).await?;
    let result = data["duplicate_search"].as_bool().ok_or("invalid_report")?;
    if data["dry_run"] != false || enabled.is_some_and(|value| value != result) {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[tauri::command]
pub async fn transfer_default_layout(
    engine: State<'_, Engine>,
    layout: Option<Layout>,
) -> Result<Layout, String> {
    let mut args = vec!["transfer", "default-layout"];
    if let Some(value) = layout {
        args.extend(["--set", value.arg(), "--confirm"]);
    }
    let data = engine.run(&args).await?;
    let result: Layout =
        serde_json::from_value(data["layout"].clone()).map_err(|_| "invalid_report")?;
    if data["dry_run"] != false || layout.is_some_and(|value| value != result) {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[tauri::command]
pub async fn transfer_layout(
    engine: State<'_, Engine>,
    serial: String,
    destination: String,
    binding: Option<String>,
    layout: Option<Layout>,
) -> Result<FolderLayout, String> {
    let identity = format!("--serial={serial}");
    let target = format!("--dest={destination}");
    let mut args = vec![identity.as_str(), "transfer", "layout", &target];
    let expected;
    if let Some(value) = layout {
        expected = format!("--binding={}", binding.as_deref().ok_or("invalid_request")?);
        args.extend(["--set", value.arg(), &expected, "--confirm"]);
    }
    let data = engine.run(&args).await?;
    let result: FolderLayout = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if result.serial != serial
        || result.dry_run
        || result.binding.len() != 64
        || binding.is_some_and(|id| id != result.binding)
        || layout.is_some_and(|value| value != result.layout)
    {
        return Err("invalid_report".into());
    }
    Ok(result)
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

pub(crate) fn decode(data: Value, serial: &str, mode: Mode) -> Result<Transfer, String> {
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
    layout: Option<Layout>,
    events: Channel<Progress>,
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
    if let Some(value) = layout {
        args.extend(["--layout", value.arg()]);
    }
    let label_arg = label.map(|value| format!("--label={value}"));
    if let Some(value) = &label_arg {
        args.push(value);
    }
    let input = serde_json::to_value(selection).map_err(|_| "invalid_request")?;
    let data = stream(
        engine.command(),
        &args,
        Some(&input),
        &serial,
        None,
        |event| {
            let _ = events.send(event);
        },
    )
    .await?;
    let result = decode(data, &serial, mode)?;
    if !matches!(result.status, Status::Preview)
        || result.alias != alias
        || layout.is_some_and(|value| Some(value) != result.layout)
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
    events: Channel<Progress>,
) -> Result<Transfer, String> {
    let data = stream(
        engine.command(),
        &[
            &format!("--serial={serial}"),
            "transfer",
            "resume",
            "--mode",
            mode.arg(),
            &format!("--plan={plan}"),
        ],
        None,
        &serial,
        Some(&plan),
        |event| {
            let _ = events.send(event);
        },
    )
    .await?;
    let result = decode(data, &serial, mode)?;
    if result.plan != plan || !matches!(result.status, Status::DryRun) {
        return Err("invalid_report".into());
    }
    Ok(result)
}

async fn apply(
    cmd: Command,
    serial: String,
    mode: Mode,
    plan: String,
    resume: bool,
    notify: impl FnMut(Progress),
) -> Result<Transfer, String> {
    let data = stream(
        cmd,
        &[
            &format!("--serial={serial}"),
            "transfer",
            if resume { "resume" } else { "run" },
            "--mode",
            mode.arg(),
            &format!("--plan={plan}"),
            "--confirm",
        ],
        None,
        &serial,
        Some(&plan),
        notify,
    )
    .await?;
    let result = decode(data, &serial, mode)?;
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
            for (change, expected) in [(None, false), (Some(true), true), (None, true)] {
                let args = search_args(change);
                let output = command().args(&args).output().await.unwrap();
                let data = crate::engine::decode(&args, output).unwrap();
                assert_eq!(data["duplicate_search"], expected);
                assert_eq!(data["dry_run"], false);
            }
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
            let saved = command()
                .args([
                    "--serial=FAKE123",
                    "transfer",
                    "layout",
                    "--set",
                    Layout::Original.arg(),
                    "--confirm",
                    "--dest",
                ])
                .arg(&archive)
                .output()
                .await
                .unwrap();
            let data = crate::engine::decode(&["transfer", "layout"], saved).unwrap();
            let preference: FolderLayout = serde_json::from_value(data).unwrap();
            assert!(preference.layout == Layout::Original && !preference.dry_run);
            assert!(serde_json::from_str::<Layout>(r#""../escape""#).is_err());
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
                    preview_command.args(["--layout", Layout::YearMonth.arg()]);
                } else {
                    preview_command.arg(format!("--alias={alias}"));
                    preview_command.arg("--kind=network");
                }
                let mut preview_events = Vec::new();
                let report = stream(
                    preview_command,
                    &[],
                    Some(&json!(selection)),
                    serial,
                    None,
                    |e| preview_events.push(e),
                )
                .await
                .unwrap();
                assert!(matches!(
                    preview_events[0].update,
                    Update::Phase {
                        phase: Phase::Destination
                    }
                ));
                assert!(preview_events
                    .iter()
                    .all(|e| e.done == 0 && matches!(e.update, Update::Phase { .. })));
                let preview = decode(report, serial, mode).unwrap();
                assert!(preview.duplicate_search);
                assert!(matches!(preview.status, Status::Preview));
                if mode == Mode::Move {
                    assert!(preview.layout == Some(Layout::Original));
                    assert!(preview
                        .items
                        .iter()
                        .all(|i| i.path.strip_prefix("/sdcard/") == Some(i.target.as_str())));
                    assert_eq!(preview.alias.as_deref(), Some("nas"));
                    assert_eq!(preview.destination_name.as_deref(), Some("Workshop"));
                    assert!(matches!(preview.destination_kind, Some(Kind::Network)));
                    assert!(preview.capacity_bytes.unwrap() >= preview.free_bytes.unwrap());
                }
                assert_eq!(preview.estimate, if mode == Mode::Copy { 0 } else { 12 });
                if mode == Mode::Copy {
                    assert!(preview.layout == Some(Layout::YearMonth));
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
                assert_eq!(progress[0].done, 0);
                let saw = |expected| {
                    progress
                        .iter()
                        .any(|e| matches!(&e.update, Update::Phase { phase } if *phase == expected))
                };
                assert!(saw(Phase::Search) && saw(Phase::Verify));
                assert_eq!(saw(Phase::Copy), mode == Mode::Copy);
                assert_eq!(saw(Phase::Remove), mode == Mode::Move);
                let finished: Vec<_> = progress
                    .iter()
                    .filter_map(|e| match &e.update {
                        Update::File { item } => Some((e.done, item)),
                        _ => None,
                    })
                    .collect();
                assert_eq!(finished.len(), 2);
                assert_eq!((finished[0].0, finished[1].0), (1, 2));
                if mode == Mode::Copy {
                    assert!(matches!(finished[0].1.outcome, Outcome::Copied));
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
