//! Only named native commands construct arguments. No process access from JS.
use serde_json::Value;
use std::path::PathBuf;
use std::process::{Output, Stdio};
use std::sync::Mutex;
use std::time::Duration;
use tokio::io::AsyncWriteExt;
use tokio::process::{Child, Command};

pub struct Engine {
    root: PathBuf,
    session: Mutex<Option<String>>,
}

const SESSION: &str = "MOBILE_OPTIMIZER_SESSION";

impl Engine {
    #[cfg(test)]
    pub fn new(root: PathBuf) -> Self {
        Self {
            root,
            session: Mutex::new(None),
        }
    }

    pub fn locked(root: PathBuf) -> Self {
        Self {
            root,
            session: Mutex::new(Some("locked".into())),
        }
    }

    pub(crate) fn command(&self) -> Command {
        let python = if cfg!(any(debug_assertions, test)) {
            PathBuf::from("python3")
        } else {
            self.root.join("runtime/bin/python3.13")
        };
        let mut command = Command::new(python);
        command
            .args(["-E", "-S", "-B"])
            .arg(self.root.join("scripts/mobile_optimizer.py"))
            .arg("--json");
        command.env_remove(SESSION);
        if let Some(id) = self.session.lock().unwrap().as_ref() {
            command.env(SESSION, id);
        }
        command.kill_on_drop(true);
        command
    }

    pub async fn change_session(&self, action: &str) -> Result<String, String> {
        self.transition(self.command(), action).await
    }

    async fn transition(&self, command: Command, action: &str) -> Result<String, String> {
        if !matches!(action, "startup" | "begin" | "end" | "personal") {
            return Err("invalid_request".into());
        }
        *self.session.lock().unwrap() = Some("locked".into());
        let data = execute(command, &["operator", action, "--confirm"]).await?;
        let mode = data["mode"].as_str().ok_or("invalid_report")?;
        let scope = match mode {
            "personal" if matches!(action, "startup" | "personal") => None,
            "idle" => Some("locked".into()),
            "customer" if action == "begin" => {
                let id = data["session"].as_str().ok_or("invalid_report")?;
                if id.len() != 32 || !id.bytes().all(|c| c.is_ascii_hexdigit()) {
                    return Err("invalid_report".into());
                }
                Some(id.into())
            }
            _ => return Err("invalid_report".into()),
        };
        *self.session.lock().unwrap() = scope;
        Ok(mode.into())
    }

    // Let the cleanup process outlive the window. A crash or failed cleanup
    // leaves a marker that blocks startup until cleanup succeeds.
    pub fn end_on_exit(&self) {
        if self
            .session
            .lock()
            .unwrap()
            .as_deref()
            .is_some_and(|id| id.len() == 32)
        {
            let _ = self
                .command()
                .into_std()
                .args(["operator", "end", "--confirm"])
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .spawn();
        }
    }

    pub async fn run(&self, args: &[&str]) -> Result<Value, String> {
        execute(self.command(), args).await
    }

    /// Structured data can contain private text and exceed the OS argument limit.
    /// Use a pipe and never include the payload or process output in errors.
    pub async fn run_input(&self, args: &[&str], input: &Value) -> Result<Value, String> {
        Self::run_with_input(self.command(), args, input).await
    }

    pub(crate) async fn run_with_input(
        mut command: Command,
        args: &[&str],
        input: &Value,
    ) -> Result<Value, String> {
        command.stderr(Stdio::null());
        let child = Self::spawn_with_input(command, args, input).await?;
        let result = child
            .wait_with_output()
            .await
            .map_err(|_| "engine_failed")?;
        decode(args, result)
    }

    pub(crate) async fn spawn_with_input(
        mut command: Command,
        args: &[&str],
        input: &Value,
    ) -> Result<Child, String> {
        let bytes = serde_json::to_vec(input).map_err(|_| "invalid_request")?;
        let mut child = command
            .args(args)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .map_err(|_| "engine_unavailable")?;
        let mut pipe = child.stdin.take().ok_or("engine_unavailable")?;
        pipe.write_all(&bytes).await.map_err(|_| "engine_failed")?;
        drop(pipe);
        Ok(child)
    }
}

fn is_doctor(args: &[&str]) -> bool {
    matches!(args, ["doctor"])
        || matches!(args, [serial, "doctor"] if serial.starts_with("--serial="))
}

async fn execute(mut command: Command, args: &[&str]) -> Result<Value, String> {
    let output = command.args(args).output();
    let result = if is_doctor(args) {
        tokio::time::timeout(Duration::from_secs(15), output)
            .await
            .map_err(|_| "adb_error")?
    } else {
        output.await
    }
    .map_err(|_| "engine_unavailable")?;

    decode(args, result)
}

pub(crate) fn decode(args: &[&str], result: Output) -> Result<Value, String> {
    // Doctor and setup can return a structured recovery state with exit code 2.
    let recovery =
        result.status.code() == Some(2) && (is_doctor(args) || args.starts_with(&["setup", "adb"]));
    if !result.status.success() && !recovery {
        return Err("engine_failed".into());
    }
    let mut report: Value = serde_json::from_slice(&result.stdout).map_err(|_| "invalid_report")?;
    let data = report["data"].take();
    if !data.is_object() || (recovery && data["status"] == "ready") {
        return Err("invalid_report".into());
    }
    Ok(data)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{env, path::Path};

    #[test]
    fn only_a_connection_check_uses_the_doctor_timeout() {
        assert!(is_doctor(&["doctor"]));
        assert!(is_doctor(&["--serial=EXAMPLE", "doctor"]));
        assert!(!is_doctor(&["profiles", "--name", "doctor"]));
    }

    #[cfg(unix)]
    #[test]
    fn operator_restart_blocks_browsing_and_stale_children() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let home = env::temp_dir().join(format!("optimizer-operator-{}", std::process::id()));
        std::fs::create_dir(&home).unwrap();
        let engine = Engine::locked(root);
        let command = || {
            let mut command = engine.command();
            command.env("MOBILE_OPTIMIZER_HOME", &home);
            command
        };
        tauri::async_runtime::block_on(async {
            assert!(execute(command(), &["profiles"]).await.is_err());
            assert_eq!(
                engine.transition(command(), "startup").await.unwrap(),
                "personal"
            );
            assert_eq!(
                engine.transition(command(), "begin").await.unwrap(),
                "customer"
            );
            let stale = command();
            let history = ["--serial=FAKE123", "conversations", "list"];
            assert!(execute(command(), &history).await.is_ok());
            assert!(
                execute(command(), &["--serial=FAKE456", "conversations", "list"])
                    .await
                    .is_err()
            );
            assert_eq!(
                engine.transition(command(), "startup").await.unwrap(),
                "idle"
            );
            assert!(execute(command(), &history).await.is_err());
            assert_eq!(
                engine.transition(command(), "begin").await.unwrap(),
                "customer"
            );
            assert!(execute(stale, &history).await.is_err());
            assert!(execute(command(), &history).await.is_ok());
            assert_eq!(engine.transition(command(), "end").await.unwrap(), "idle");
        });
        std::fs::remove_dir_all(&home).unwrap();
    }

    #[test]
    fn actual_plugin_through_native_bridge() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let fixture = root.join("tests/fixtures/bridge");
        assert!(fixture.join("adb").is_file());
        let home = env::temp_dir().join(format!(
            "optimizer-test-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        std::fs::create_dir(&home).unwrap();
        let path = env::var_os("PATH").unwrap();
        let paths =
            env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
        let engine = Engine::new(root);
        tauri::async_runtime::block_on(async {
            for (state, status) in [
                ("absent", "no_device"),
                ("unauthorized", "unauthorized"),
                ("offline", "offline"),
                ("device", "ready"),
                ("absent", "no_device"),
            ] {
                let mut cmd = engine.command();
                cmd.env("PATH", &paths)
                    .env("MOBILE_OPTIMIZER_HOME", &home)
                    .env("FAKE_ADB_STATE", state);
                let result = execute(cmd, &["doctor"]).await.unwrap();
                assert_eq!(result["status"], status);
                if status == "ready" {
                    assert_eq!(result["phone"]["model"], "Test Phone");
                    assert_eq!(result["phone"]["battery"], 75);
                } else {
                    assert!(result.get("phone").is_none());
                }
            }
            let mut cmd = engine.command();
            cmd.env("PATH", &paths)
                .env("MOBILE_OPTIMIZER_HOME", &home)
                .env("FAKE_ADB_STATE", "pair");
            let second = execute(cmd, &["--serial", "FAKE456", "doctor"])
                .await
                .unwrap();
            assert_eq!(second["phone"]["serial"], "FAKE456");
            assert_eq!(second["profiles"].as_array().unwrap().len(), 2);

            let mut measure = engine.command();
            measure
                .env("PATH", &paths)
                .env("MOBILE_OPTIMIZER_HOME", &home)
                .env("FAKE_ADB_STATE", "pair");
            let measured = execute(measure, &["--serial=FAKE123", "storage", "--save"])
                .await
                .unwrap();
            for serial in ["FAKE123", "FAKE456"] {
                let mut saved = engine.command();
                saved
                    .env("PATH", &paths)
                    .env("MOBILE_OPTIMIZER_HOME", &home)
                    .env("FAKE_ADB_STATE", "absent");
                let argument = format!("--serial={serial}");
                let snapshot = execute(saved, &[&argument, "storage", "--saved"])
                    .await
                    .unwrap();
                assert_eq!(snapshot["serial"], serial);
                if serial == "FAKE123" {
                    assert_eq!(snapshot["report"], measured);
                } else {
                    assert!(snapshot["report"].is_null());
                }
            }
        });
        std::fs::remove_dir_all(&home).unwrap();
    }

    #[test]
    fn storage_report_from_disk_fixture() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let fixture = root.join("tests/fixtures/bridge");
        let path = env::var_os("PATH").unwrap();
        let paths =
            env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
        let engine = Engine::new(root);
        tauri::async_runtime::block_on(async {
            for scenario in ["normal", "empty", "missing", "partial", "failed"] {
                let mut cmd = engine.command();
                cmd.env("PATH", &paths)
                    .env("FAKE_ADB_STATE", "device")
                    .env("FAKE_STORAGE", scenario);
                let result = execute(cmd, &["--serial=FAKE123", "storage"]).await;
                if scenario == "failed" {
                    assert_eq!(result.unwrap_err(), "engine_failed");
                    continue;
                }
                let data = result.unwrap();
                assert!(crate::storage::decode(data.clone(), "FAKE456").is_err());
                let typed = crate::storage::decode(data.clone(), "FAKE123").unwrap();
                let result = serde_json::to_value(typed).unwrap();
                assert_eq!(result, data);
                assert_eq!(result["free_bytes"], 129391136u64 * 1024);
                assert!(result["measured_at"].as_str().unwrap().ends_with("+00:00"));
                if matches!(scenario, "normal" | "partial") {
                    assert_eq!(result["files"]["count"], 2);
                    assert_eq!(result["files"]["largest"][0]["bytes"], 2048);
                    assert_eq!(result["android_categories"]["rows"][0]["name"], "Videos");
                } else {
                    assert_eq!(result["files"]["count"], 0);
                }
                if scenario == "missing" {
                    assert_eq!(result["android_categories"]["status"], "unavailable");
                }
                if scenario == "partial" {
                    assert_eq!(result["files"]["status"], "partial");
                }
            }
        });
    }

    #[test]
    fn storage_suggestions_use_the_same_engine_as_file_browsing() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
        let fixture = root.join("tests/fixtures/bridge");
        let path = env::var_os("PATH").unwrap();
        let paths =
            env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
        let engine = Engine::new(root);
        tauri::async_runtime::block_on(async {
            let mut cmd = engine.command();
            cmd.env("PATH", &paths)
                .env("FAKE_ADB_STATE", "device")
                .env("FAKE_SCAN", "goals");
            let data = execute(cmd, &["--serial=FAKE123", "storage", "--suggestions"])
                .await
                .unwrap();
            assert_eq!(data["serial"], "FAKE123");
            assert_eq!(data["suggestions"][0]["kind"], "screenshots");
            assert_eq!(data["suggestions"][0]["criteria"]["category"], "screenshot");
            assert_eq!(data["suggestions"][0]["bytes"], 10);
        });
    }
}
