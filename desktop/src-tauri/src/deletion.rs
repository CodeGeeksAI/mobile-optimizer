//! Selected deletion is separate from the grouped cleanup workflow.
use crate::transfer::{stream, Progress};
use crate::{engine::Engine, selection::Selection};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use tauri::{ipc::Channel, State};

#[derive(Deserialize, Serialize, PartialEq, Copy, Clone)]
#[serde(rename_all = "lowercase")]
pub enum Mode {
    Trash,
    Permanent,
}

#[derive(Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "lowercase")]
enum Status {
    Preview,
    Complete,
    Partial,
}

#[derive(Deserialize, Serialize)]
struct Item {
    id: String,
    path: String,
    size: u64,
    modified: u64,
    outcome: String,
    removal: Option<String>,
    record: Option<String>,
}

#[derive(Deserialize, Serialize)]
pub struct Deletion {
    serial: String,
    mode: Mode,
    plan: String,
    after_transfer: Option<String>,
    status: Status,
    destination: Option<String>,
    free_bytes: Option<u64>,
    phone_free_before: Option<u64>,
    phone_free_after: Option<u64>,
    measured_change_bytes: Option<i64>,
    retention_days: Option<String>,
    count: usize,
    bytes: u64,
    removed: usize,
    outstanding: usize,
    items: Vec<Item>,
}

pub(crate) fn decode(
    data: Value,
    serial: &str,
    mode: Mode,
    plan: Option<&str>,
) -> Result<Deletion, String> {
    let result: Deletion = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    let bytes = result
        .items
        .iter()
        .try_fold(0u64, |sum, i| sum.checked_add(i.size));
    if result.serial != serial
        || result.mode != mode
        || (mode == Mode::Trash) != result.destination.is_some()
        || (mode == Mode::Permanent && result.items.iter().any(|i| i.record.is_some()))
        || result.plan.len() != 64
        || !result.plan.bytes().all(|c| c.is_ascii_hexdigit())
        || result.count == 0
        || result.items.len() != result.count
        || bytes != Some(result.bytes)
        || result.removed.checked_add(result.outstanding) != Some(result.count)
        || (result.status == Status::Preview) != plan.is_none()
        || plan.is_some_and(|id| id != result.plan)
    {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[tauri::command]
pub async fn delete_plan(
    engine: State<'_, Engine>,
    serial: String,
    mode: Mode,
    selection: Selection,
    destination: Option<String>,
    after_transfer: Option<String>,
    events: Channel<Progress>,
) -> Result<Deletion, String> {
    let identity = format!("--serial={serial}");
    let mut args = vec![identity.as_str(), "delete", "plan"];
    let folder;
    if mode == Mode::Permanent {
        if destination.is_some() {
            return Err("invalid_request".into());
        }
        args.push("--permanent");
    } else if let Some(path) = destination {
        folder = format!("--dest={path}");
        args.push(&folder);
    }
    let dependency;
    if let Some(reference) = &after_transfer {
        dependency = format!("--after-transfer={reference}");
        args.push(&dependency);
    }
    let input = serde_json::to_value(selection).map_err(|_| "invalid_request")?;
    let data = stream(
        engine.command(),
        &args,
        Some(&input),
        &serial,
        None,
        |progress| {
            let _ = events.send(progress);
        },
    )
    .await?;
    let result = decode(data, &serial, mode, None)?;
    if result.after_transfer != after_transfer {
        return Err("invalid_report".into());
    }
    Ok(result)
}

#[tauri::command]
pub async fn delete_run(
    engine: State<'_, Engine>,
    serial: String,
    mode: Mode,
    plan: String,
    allow_media: bool,
    confirm: bool,
    events: Channel<Progress>,
) -> Result<Deletion, String> {
    if !confirm || !allow_media {
        return Err("confirmation_required".into());
    }
    let identity = format!("--serial={serial}");
    let reference = format!("--plan={plan}");
    let mut args = vec![
        identity.as_str(),
        "delete",
        "run",
        &reference,
        "--allow-media",
        "--confirm",
    ];
    if mode == Mode::Permanent {
        args.push("--permanent");
    }
    let data = stream(
        engine.command(),
        &args,
        None,
        &serial,
        Some(&plan),
        |progress| {
            let _ = events.send(progress);
        },
    )
    .await?;
    decode(data, &serial, mode, Some(&plan))
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{env, fs, path::Path, process::Stdio};
    use tokio::io::AsyncWriteExt;

    #[test]
    fn exact_trash_through_bridge() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let fixture = root.join("tests/fixtures/bridge");
        let path = env::var_os("PATH").unwrap();
        let paths =
            env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
        let home = env::temp_dir().join(format!("test-deletion-{}", std::process::id()));
        fs::create_dir(&home).unwrap();
        let serial = "FAKE123";
        let command = || {
            let mut cmd = Engine::new(root.clone()).command();
            cmd.env("PATH", &paths)
                .env("MOBILE_OPTIMIZER_HOME", &home)
                .env("FAKE_ADB_STATE", "device")
                .env("FAKE_SCAN", "transfer");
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
            let selection = serde_json::json!({"serial": serial, "files": files["data"]["files"],
                "scope":null, "excluded":[], "manual":[files["data"]["files"][0]["id"]]});
            for mode in [Mode::Trash, Mode::Permanent] {
                let mut start = command();
                start.args(["--serial=FAKE123", "delete", "plan"]);
                if mode == Mode::Permanent {
                    start.arg("--permanent");
                }
                let mut child = start
                    .stdin(Stdio::piped())
                    .stdout(Stdio::piped())
                    .spawn()
                    .unwrap();
                child
                    .stdin
                    .take()
                    .unwrap()
                    .write_all(selection.to_string().as_bytes())
                    .await
                    .unwrap();
                let output = child.wait_with_output().await.unwrap();
                let mut report: Value = serde_json::from_slice(&output.stdout).unwrap();
                let preview = decode(report["data"].take(), serial, mode, None).unwrap();
                if let Some(destination) = &preview.destination {
                    assert!(!Path::new(destination).exists());
                }
                let mut run = command();
                run.args([
                    "--serial=FAKE123",
                    "delete",
                    "run",
                    "--plan",
                    &preview.plan,
                    "--allow-media",
                    "--confirm",
                ]);
                if mode == Mode::Permanent {
                    run.arg("--permanent");
                }
                let output = run.output().await.unwrap();
                let mut report: Value = serde_json::from_slice(&output.stdout).unwrap();
                let result =
                    decode(report["data"].take(), serial, mode, Some(&preview.plan)).unwrap();
                assert_eq!(result.removed, 1);
                if mode == Mode::Permanent {
                    assert!(result.items[0].record.is_none());
                    continue;
                }
                let record = result.items[0].record.as_deref().unwrap();
                assert_eq!(record.len(), 64);
                let output = command()
                    .env("FAKE_ADB_STATE", "absent")
                    .args(["--serial=FAKE123", "trash", "list"])
                    .output()
                    .await
                    .unwrap();
                let mut list: Value = serde_json::from_slice(&output.stdout).unwrap();
                assert_eq!(list["data"]["volumes"][0]["items"][0]["id"], record);
                let volume = list["data"]["volumes"][0]["id"]
                    .as_str()
                    .unwrap()
                    .to_string();
                crate::trash::inventory(list["data"].take(), serial).unwrap();
                let output = command()
                    .env("FAKE_ADB_STATE", "absent")
                    .args(["--serial=FAKE123", "trash", "empty", "--volume", &volume])
                    .output()
                    .await
                    .unwrap();
                let mut empty: Value = serde_json::from_slice(&output.stdout).unwrap();
                let change: crate::trash::Request = serde_json::from_value(
                    serde_json::json!({"volume": volume,"action":"empty","confirm":false}),
                )
                .unwrap();
                change.decode(empty["data"].take(), serial).unwrap();
                let mut approval = None::<String>;
                for confirm in [false, true] {
                    let mut recover = command();
                    recover
                        .env("FAKE_ADB_STATE", "absent")
                        .args([
                            "--serial=FAKE123",
                            "trash",
                            "recover",
                            "--record",
                            record,
                            "--dest",
                        ])
                        .arg(&home);
                    if let Some(token) = &approval {
                        recover.args(["--confirm", "--review", token]);
                    }
                    let output = recover.output().await.unwrap();
                    let mut data: Value = serde_json::from_slice(&output.stdout).unwrap();
                    crate::trash::recovery(
                        data["data"].clone(),
                        serial,
                        record,
                        approval.as_deref(),
                        crate::trash::Target::Computer,
                    )
                    .unwrap();
                    let path = Path::new(data["data"]["destination"].as_str().unwrap());
                    assert_eq!(path.exists(), confirm);
                    if confirm {
                        assert_eq!(fs::read(path).unwrap(), b"picture");
                    }
                    approval = Some(data["data"]["review"].take().as_str().unwrap().to_string());
                }
                let phone_copy = home.join("simulated-restore.jpg");
                let mut approval = None::<String>;
                for confirm in [false, true] {
                    let mut restore = command();
                    restore.env("FAKE_SCAN", "restore").args([
                        "--serial=FAKE123",
                        "trash",
                        "restore",
                        "--record",
                        record,
                    ]);
                    if let Some(token) = &approval {
                        restore.args(["--confirm", "--review", token]);
                    }
                    let output = restore.output().await.unwrap();
                    assert!(output.status.success());
                    let result: Value = serde_json::from_slice(&output.stdout).unwrap();
                    let data = &result["data"];
                    let decode_restore = |data| {
                        crate::trash::recovery(
                            data,
                            serial,
                            record,
                            approval.as_deref(),
                            crate::trash::Target::Phone,
                        )
                    };
                    decode_restore(data.clone()).unwrap();
                    let mut redirected = data.clone();
                    redirected["destination"] = "/sdcard/other".into();
                    assert!(decode_restore(redirected).is_err());
                    assert_eq!(phone_copy.exists(), confirm);
                    assert_eq!(data["outcome"], if confirm { "restored" } else { "ready" });
                    approval = Some(data["review"].as_str().unwrap().to_string());
                }
                assert_eq!(fs::read(phone_copy).unwrap(), b"picture");
                let batch = fs::read_dir(preview.destination.unwrap())
                    .unwrap()
                    .next()
                    .unwrap()
                    .unwrap()
                    .path();
                let copy = fs::read_dir(batch).unwrap().next().unwrap().unwrap().path();
                assert_eq!(fs::read(copy).unwrap(), b"picture");
            }
        });
        fs::remove_dir_all(&home).unwrap();
    }
}
