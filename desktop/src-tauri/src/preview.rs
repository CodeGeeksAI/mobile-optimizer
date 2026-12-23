//! One cancellable local read for each preview channel.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::io::Write;
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use tauri::{ipc::Channel, State};

#[derive(Default)]
pub struct Previews(Arc<Mutex<HashMap<u32, ChildStdin>>>);

impl Previews {
    pub fn cancel_all(&self) {
        self.0.lock().unwrap().clear();
    }
}

#[derive(Serialize, Deserialize)]
pub struct Request {
    serial: String,
    file: crate::selection::FileIdentity,
    kind: Kind,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
enum Kind {
    Photo,
    Media,
    Pdf,
}

#[derive(Clone, Copy, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
enum Status {
    Ready,
    Unavailable,
    Unsupported,
    TooLarge,
    Changed,
    Cancelled,
}

#[derive(Serialize, Deserialize)]
pub struct ResultData {
    status: Status,
    serial: String,
    id: String,
    mime: Option<String>,
    content: Option<String>,
}

fn launch(mut cmd: Command, request: &Request) -> Result<(Child, ChildStdin), String> {
    let input = serde_json::to_string(request).map_err(|_| "invalid_request")?;
    if input.len() > 8192 {
        return Err("invalid_request".into());
    }
    let mut child = cmd
        .args([
            &format!("--serial={}", request.serial),
            "files",
            "preview",
            "--cancel-on-eof",
        ])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|_| "engine_unavailable")?;
    let mut input_pipe = child.stdin.take().ok_or("engine_unavailable")?;
    if writeln!(input_pipe, "{input}").is_err() {
        let _ = child.kill();
        let _ = child.wait();
        return Err("engine_failed".into());
    }
    Ok((child, input_pipe))
}

fn read(child: Child, request: &Request) -> Option<ResultData> {
    #[derive(Deserialize)]
    struct Report {
        data: ResultData,
    }
    let output = child.wait_with_output().ok()?;
    if !output.status.success() {
        return None;
    }
    let result = serde_json::from_slice::<Report>(&output.stdout).ok()?.data;
    if result.serial != request.serial || result.id != request.file.id {
        return None;
    }
    match (
        result.status,
        result.mime.as_deref(),
        result.content.as_ref(),
    ) {
        (Status::Ready, Some(mime), Some(data))
            if supports(&request.kind, mime)
                && data.len() as u64 == request.file.size.div_ceil(3) * 4 => {}
        (Status::Ready, _, _) => return None,
        (_, None, None) => {}
        _ => return None,
    }
    Some(result)
}

fn supports(kind: &Kind, mime: &str) -> bool {
    match kind {
        Kind::Photo => matches!(
            mime,
            "image/jpeg" | "image/png" | "image/gif" | "image/webp"
        ),
        Kind::Pdf => mime == "application/pdf",
        Kind::Media => matches!(
            mime,
            "audio/mp4"
                | "audio/wav"
                | "audio/mpeg"
                | "audio/ogg"
                | "audio/flac"
                | "video/mp4"
                | "video/quicktime"
                | "video/webm"
        ),
    }
}

#[tauri::command]
pub async fn start_preview(
    engine: State<'_, Engine>,
    previews: State<'_, Previews>,
    request: Request,
    events: Channel<Option<ResultData>>,
) -> Result<u32, String> {
    static NEXT: AtomicU32 = AtomicU32::new(1);
    let id = NEXT.fetch_add(1, Ordering::Relaxed);
    let (child, input_pipe) = launch(engine.command().into_std(), &request)?;
    let pipes = previews.0.clone();
    pipes.lock().unwrap().insert(id, input_pipe);
    tauri::async_runtime::spawn_blocking(move || {
        let result = read(child, &request);
        if pipes.lock().unwrap().remove(&id).is_some() {
            let _ = events.send(result);
        }
    });
    Ok(id)
}

#[tauri::command]
pub fn cancel_preview(previews: State<'_, Previews>, id: u32) {
    let _ = previews.0.lock().unwrap().remove(&id);
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json, Value};
    use std::{env, path::Path};

    #[test]
    fn reads_single_photo_through_engine() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let fixture = root.join("tests/fixtures/bridge");
        let path = env::var_os("PATH").unwrap();
        let path =
            env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
        let engine = Engine::new(root);
        let command = || {
            let mut command = engine.command().into_std();
            command
                .env("PATH", &path)
                .env("FAKE_ADB_STATE", "pair")
                .env("FAKE_SCAN", "preview");
            command
        };
        let mut results = Vec::new();
        for serial in ["FAKE123", "FAKE456"] {
            let data = command()
                .args([&format!("--serial={serial}"), "files", "scan"])
                .output()
                .unwrap();
            assert!(data.status.success());
            let report: Value = serde_json::from_slice(&data.stdout).unwrap();
            let request: Request = serde_json::from_value(json!({
                "serial": serial, "kind": "photo", "file": report["data"]["files"][0],
            }))
            .unwrap();
            let (child, input_pipe) = launch(command(), &request).unwrap();
            let result = read(child, &request).unwrap();
            assert!(matches!(result.status, Status::Ready));
            assert_eq!(result.mime.as_deref(), Some("image/png"));
            drop(input_pipe);
            results.push(result.content.unwrap());
        }
        assert_ne!(results[0], results[1]);
    }
}
