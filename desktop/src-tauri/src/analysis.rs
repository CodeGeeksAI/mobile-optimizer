//! Preserve the individual report contracts on the cancellable analysis stream.
use crate::{apps, browser::Scans, cleanup, engine::Engine, health, performance, storage};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::io::{BufRead, BufReader};
use std::process::{Child, Command, Stdio};
use tauri::{ipc::Channel, State};

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum Kind {
    Heat,
    LowSpace,
    LowMemory,
    Cache,
    IdleApps,
    EmptyFolders,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Priority {
    Attention,
    Recommended,
    Review,
    Optional,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Check {
    Health,
    Storage,
    Cleanup,
    Apps,
    Performance,
}

#[derive(Deserialize, Serialize)]
pub struct Finding {
    kind: Kind,
    priority: Priority,
    check: Check,
    value: serde_json::Number,
}

#[derive(Serialize)]
#[serde(tag = "event", content = "data", rename_all = "lowercase")]
pub enum Event {
    Health(Option<health::HealthSummary>),
    Storage(Option<storage::StorageReport>),
    Cleanup(Option<cleanup::CleanupPlan>),
    Apps(Option<apps::AppInventory>),
    Performance(Option<performance::PerformanceReport>),
    Final {
        serial: String,
        space: Option<String>,
        findings: Vec<Finding>,
    },
    Failure,
}

fn launch(mut cmd: Command, serial: &str) -> Result<Child, String> {
    cmd.args([
        &format!("--serial={serial}"),
        "analyze",
        "--stream",
        "--cancel-on-eof",
    ])
    .stdin(Stdio::piped())
    .stdout(Stdio::piped())
    .stderr(Stdio::null())
    .spawn()
    .map_err(|_| "engine_unavailable".into())
}

fn read(child: &mut Child, serial: &str, mut send: impl FnMut(Event) -> bool) -> Option<Event> {
    let mut lines = BufReader::new(child.stdout.take()?).lines();
    let mut next = |check: &str| {
        let mut row: Value = serde_json::from_str(&lines.next()?.ok()?).ok()?;
        (row["event"] == check).then(|| row["data"].take())
    };
    for check in ["health", "storage", "cleanup", "apps", "performance"] {
        let data = next(check)?;
        let data = (!data.is_null()).then_some(data);
        let event = match check {
            "health" => Event::Health(data.map(|d| health::decode(d, serial)).transpose().ok()?),
            "storage" => Event::Storage(
                data.map(|d| storage::decode(d, serial, "/sdcard/", 20))
                    .transpose()
                    .ok()?,
            ),
            "cleanup" => Event::Cleanup(data.map(|d| cleanup::decode(d, serial)).transpose().ok()?),
            "apps" => Event::Apps(data.map(|d| apps::decode(d, serial)).transpose().ok()?),
            _ => Event::Performance(
                data.map(|d| performance::decode(d, serial, 5))
                    .transpose()
                    .ok()?,
            ),
        };
        if !send(event) {
            return None;
        }
    }
    let mut data = next("final")?;
    if data["serial"] != serial || lines.next().is_some() || !child.wait().ok()?.success() {
        return None;
    }
    let space = data["space"].as_str().map(String::from);
    if space
        .as_ref()
        .is_some_and(|id| id.len() != 64 || !id.bytes().all(|b| b.is_ascii_hexdigit()))
    {
        return None;
    }
    Some(Event::Final {
        serial: serial.into(),
        space,
        findings: serde_json::from_value(data["findings"].take()).ok()?,
    })
}

#[tauri::command]
pub async fn analyze_phone(
    engine: State<'_, Engine>,
    scans: State<'_, Scans>,
    serial: String,
    events: Channel<Event>,
) -> Result<u32, String> {
    let mut child = launch(engine.command().into_std(), &serial)?;
    let scans = scans.inner().clone();
    let id = scans.register(child.stdin.take().unwrap());
    tauri::async_runtime::spawn_blocking(move || {
        let result = read(&mut child, &serial, |event| events.send(event).is_ok());
        scans.finish(id);
        let _ = child.wait();
        let _ = events.send(result.unwrap_or(Event::Failure));
    });
    Ok(id)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{env, path::Path};

    #[test]
    fn phone_analysis_through_engine() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let fixture = root.join("tests/fixtures/bridge");
        let home = env::temp_dir().join(format!("optimizer-analysis-{}", std::process::id()));
        std::fs::create_dir(&home).unwrap();
        let engine = Engine::new(root);
        let path = env::var_os("PATH").unwrap();
        let paths =
            env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
        let command = || {
            let mut cmd = engine.command().into_std();
            cmd.env("PATH", &paths)
                .env("MOBILE_OPTIMIZER_HOME", &home)
                .env("FAKE_ADB_STATE", "device")
                .env("FAKE_SCAN", "apps");
            cmd
        };
        let mut child = launch(command(), "FAKE123").unwrap();
        let mut events = Vec::new();
        let result = read(&mut child, "FAKE123", |event| {
            events.push(serde_json::to_value(event).unwrap());
            true
        });
        assert!(matches!(result, Some(Event::Final { space: Some(_), .. })));
        let result = serde_json::to_value(result).unwrap();
        assert_eq!(
            result["data"]["findings"][0],
            serde_json::json!({
                "kind": "cache", "priority": "recommended",
                "check": "cleanup", "value": 1033076224
            })
        );
        assert_eq!(events[1]["data"]["root"], "/sdcard/");
        assert_eq!(events[3]["data"]["apps"].as_array().unwrap().len(), 7);

        let mut child = launch(command(), "FAKE123").unwrap();
        let scans = Scans::default();
        let id = scans.register(child.stdin.take().unwrap());
        let interrupted = read(&mut child, "FAKE123", |event| {
            assert!(matches!(event, Event::Health(_)));
            scans.finish(id);
            true
        });
        assert!(interrupted.is_none());
        assert!(!child.wait().unwrap().success());
        std::fs::remove_dir_all(&home).unwrap();
    }
}
