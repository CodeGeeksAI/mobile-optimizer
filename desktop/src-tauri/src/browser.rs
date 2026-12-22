//! One channel and one cancellation pipe per read-only inventory.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};
use std::io::{BufRead, BufReader};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use tauri::{ipc::Channel, State};

#[derive(Default, Clone)]
pub struct Scans(Arc<Mutex<HashMap<u32, ChildStdin>>>);

impl Scans {
    pub fn register(&self, pipe: ChildStdin) -> u32 {
        static NEXT: AtomicU32 = AtomicU32::new(1);
        let id = NEXT.fetch_add(1, Ordering::Relaxed);
        self.0.lock().unwrap().insert(id, pipe);
        id
    }

    pub fn finish(&self, id: u32) {
        self.0.lock().unwrap().remove(&id);
    }

    pub fn cancel_all(&self) {
        self.0.lock().unwrap().clear();
    }
}

#[derive(Deserialize, Serialize)]
struct File {
    id: String,
    path: String,
    size: u64,
    modified: u64,
    captured: Option<String>,
    downloaded: Option<String>,
    captured_ms: Option<u64>,
    downloaded_ms: Option<u64>,
    category: String,
    origin: String,
    categories: Vec<String>,
    photo_evidence: Option<String>,
    uncertain: Vec<String>,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Status {
    Scanning,
    Complete,
    Partial,
    Failed,
    Cancelled,
}

#[derive(Deserialize, Serialize)]
pub struct Data {
    status: Status,
    serial: String,
    measured_at: Option<String>,
    #[serde(default)]
    files: Vec<File>,
    #[serde(default)]
    count: usize,
    #[serde(default)]
    bytes: u64,
    #[serde(default)]
    sources: Vec<String>,
    #[serde(default)]
    gaps: Vec<String>,
    #[serde(default)]
    gap_reasons: HashMap<String, String>,
    error: Option<String>,
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "event", content = "data", rename_all = "lowercase")]
pub enum Event {
    Batch(Data),
    Final(Data),
    Failure,
}

fn launch(mut cmd: Command, serial: &str) -> Result<Child, String> {
    cmd.args([
        &format!("--serial={serial}"),
        "files",
        "scan",
        "--stream",
        "--cancel-on-eof",
    ])
    .stdin(Stdio::piped())
    .stdout(Stdio::piped())
    .stderr(Stdio::null())
    .spawn()
    .map_err(|_| "engine_unavailable".into())
}

fn read_scan(child: &mut Child, serial: &str, send: impl Fn(Event) -> bool) -> Option<Event> {
    let mut ids = HashSet::new();
    let mut bytes = 0u64;
    let mut terminal = None;
    for line in BufReader::new(child.stdout.take()?).lines() {
        if terminal.is_some() {
            return None;
        }
        let event: Event = serde_json::from_str(&line.ok()?).ok()?;
        match event {
            Event::Batch(batch)
                if batch.serial == serial && matches!(batch.status, Status::Scanning) =>
            {
                for file in &batch.files {
                    if !ids.insert(file.id.clone()) {
                        return None;
                    }
                    bytes = bytes.checked_add(file.size)?;
                }
                if ids.len() != batch.count || bytes != batch.bytes || !send(Event::Batch(batch)) {
                    return None;
                }
            }
            Event::Final(data) if data.serial == serial && data.files.is_empty() => {
                terminal = Some(data);
            }
            _ => return None,
        }
    }
    let data = terminal?;
    let code = child.wait().ok()?.code()?;
    match (&data.status, code) {
        (Status::Complete | Status::Partial, 0)
            if data.count == ids.len()
                && data.bytes == bytes
                && data.gaps.is_empty() == matches!(data.status, Status::Complete) =>
        {
            Some(Event::Final(data))
        }
        (Status::Failed, 2) | (Status::Cancelled, 130) => Some(Event::Final(data)),
        _ => None,
    }
}

#[tauri::command]
pub async fn scan_files(
    engine: State<'_, Engine>,
    scans: State<'_, Scans>,
    serial: String,
    events: Channel<Event>,
) -> Result<u32, String> {
    let mut child = launch(engine.command().into_std(), &serial)?;
    let id = scans.register(child.stdin.take().unwrap());
    let pipes = scans.0.clone();
    tauri::async_runtime::spawn_blocking(move || {
        let result = read_scan(&mut child, &serial, |event| events.send(event).is_ok());
        pipes.lock().unwrap().remove(&id);
        let _ = child.wait();
        let _ = events.send(result.unwrap_or(Event::Failure));
    });
    Ok(id)
}

#[tauri::command]
pub fn cancel_scan(scans: State<'_, Scans>, id: u32) {
    // Drop only this scan's stdin, even if another scan has already started.
    scans.finish(id);
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{env, path::Path};

    #[test]
    fn large_collection_through_engine() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let fixture = root.join("tests/fixtures/bridge");
        let path = env::var_os("PATH").unwrap();
        let paths =
            env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
        let mut command = Engine::new(root).command().into_std();
        command
            .env("PATH", paths)
            .env("FAKE_ADB_STATE", "device")
            .env("FAKE_SCAN", "large");
        let mut child = launch(command, "FAKE123").unwrap();
        let result = read_scan(&mut child, "FAKE123", |event| {
            let Event::Batch(batch) = event else { panic!() };
            assert_eq!(
                batch.files[0].path,
                format!("/sdcard/DCIM/IMG_{}.jpg", batch.count - batch.files.len())
            );
            true
        });
        let Some(Event::Final(data)) = result else {
            panic!()
        };
        assert_eq!((data.count, data.bytes), (20000, 200000));
        assert!(data.measured_at.unwrap().ends_with("+00:00"));
        assert!(matches!(data.status, Status::Partial));
        assert_eq!(data.gaps, ["/sdcard/Restricted"]);
        assert_eq!(data.gap_reasons["/sdcard/Restricted"], "permission");
    }
}
