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
                    assert_eq!(result["phone"]["manufacturer"], "Example");
                    assert_eq!(result["phone"]["api_level"], "35");
                    assert_eq!(result["phone"]["security_patch"], "2026-01-01");
                    assert_eq!(result["phone"]["adb_version"], "1.0.41");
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

            let mut apps = engine.command();
            apps.env("PATH", &paths)
                .env("MOBILE_OPTIMIZER_HOME", &home)
                .env("FAKE_ADB_STATE", "pair")
                .env("FAKE_SCAN", "apps");
            let report = execute(
                apps,
                &["--serial=FAKE456", "apps", "list", "--unused-days", "0"],
            )
            .await
            .unwrap();
            assert!(crate::apps::decode(report.clone(), "FAKE123").is_err());
            let inventory = crate::apps::decode(report.clone(), "FAKE456").unwrap();
            assert_eq!(serde_json::to_value(inventory).unwrap(), report);
            let rows = report["apps"].as_array().unwrap();
            assert_eq!(rows.len(), 7);
            let find = |package: &str| rows.iter().find(|row| row["package"] == package).unwrap();
            assert_eq!(find("com.example.chat")["idle_days"], 60);
            assert_eq!(
                find("com.example.chat")["name"],
                find("com.example.news")["name"]
            );
            assert!(find("com.example.news")["idle_days"].is_null());
            assert!(find("com.example.old")["name"].is_null());
            assert_eq!(find("com.android.systemui")["status"], "protected");

            let app_command = || {
                let mut cmd = engine.command();
                cmd.env("PATH", &paths)
                    .env("MOBILE_OPTIMIZER_HOME", &home)
                    .env("FAKE_ADB_STATE", "pair")
                    .env("FAKE_SCAN", "apps");
                cmd
            };
            use crate::apps::{decode_change, Action};
            let package = "com.example.chat";
            for (action, step, outcome) in [
                (Action::ClearData, "clear-data", "cleared"),
                (Action::Uninstall, "uninstall", "removed"),
            ] {
                let mut args = vec!["--serial=FAKE456", "apps", step, package];
                let preview = execute(app_command(), &args).await.unwrap();
                let decode = |value, serial, package, review| {
                    decode_change(action, value, serial, package, review)
                };
                assert!(decode(preview.clone(), "FAKE123", package, None).is_err());
                assert!(decode(preview.clone(), "FAKE456", "com.example.news", None).is_err());
                let typed = decode(preview.clone(), "FAKE456", package, None).unwrap();
                if action == Action::ClearData {
                    let data = serde_json::to_value(typed).unwrap();
                    assert_eq!(data["data_bytes"], 17715200);
                    assert_eq!(data["cache_bytes"], 45056);
                    assert!(
                        decode_change(Action::Uninstall, data, "FAKE456", package, None).is_err()
                    );
                }
                let token = preview["review"].as_str().unwrap();
                args.extend(["--review", token, "--confirm"]);
                let result = execute(app_command(), &args).await.unwrap();
                assert_eq!(result["outcome"], outcome);
                decode(result, "FAKE456", package, Some(token)).unwrap();
                assert!(execute(app_command(), &args).await.is_err());
            }

            let factory = || {
                let mut cmd = app_command();
                cmd.env("FAKE_SCAN", "factory-app");
                cmd
            };
            let mut remove = vec![
                "--serial=FAKE456",
                "apps",
                "uninstall",
                "com.samsung.android.app.tips",
            ];
            let preview = execute(factory(), &remove).await.unwrap();
            remove.extend(["--review", preview["review"].as_str().unwrap(), "--confirm"]);
            execute(factory(), &remove).await.unwrap();
            let history = execute(factory(), &["--serial=FAKE456", "journal"])
                .await
                .unwrap();
            let record = history["entries"][0]["app_restore"]["record"]
                .as_str()
                .unwrap();
            let mut restore = vec!["--serial=FAKE456", "apps", "restore-access", record];
            let preview = execute(factory(), &restore).await.unwrap();
            crate::apps::decode_restore(preview.clone(), "FAKE456", record, None).unwrap();
            let token = preview["review"].as_str().unwrap();
            restore.extend(["--review", token, "--confirm"]);
            let result = execute(factory(), &restore).await.unwrap();
            assert_eq!(result["outcome"], "restored");
            crate::apps::decode_restore(result, "FAKE456", record, Some(token)).unwrap();
            assert!(execute(factory(), &restore).await.is_err());

            let mut performance = engine.command();
            performance
                .env("PATH", &paths)
                .env("MOBILE_OPTIMIZER_HOME", &home)
                .env("FAKE_ADB_STATE", "pair");
            let report = execute(
                performance,
                &["--serial=FAKE456", "performance", "report", "--top=2"],
            )
            .await
            .unwrap();
            assert!(crate::performance::decode(report.clone(), "FAKE123", 2).is_err());
            assert!(crate::performance::decode(report.clone(), "FAKE456", 3).is_err());
            let typed = crate::performance::decode(report, "FAKE456", 2).unwrap();
            let data = serde_json::to_value(typed).unwrap();
            assert_eq!(data["cpu_percent"], 10.0);
            assert_eq!(data["by_cpu"][0]["core_percent"], 73.9);
            assert_eq!(data["by_memory"].as_array().unwrap().len(), 2);
            assert!(data["temperature_c"].is_null());
            assert_eq!(data["available_ram_bytes"], 2048 * 1024);

            let cleanup = || {
                let mut cmd = engine.command();
                cmd.env("PATH", &paths)
                    .env("MOBILE_OPTIMIZER_HOME", &home)
                    .env("FAKE_ADB_STATE", "pair");
                cmd
            };
            let mut trim = vec!["--serial=FAKE456", "performance", "apply", "trim-caches"];
            let preview = execute(cleanup(), &trim).await.unwrap();
            let token = preview["review"].as_str().unwrap();
            let action = crate::optimization::Action::TrimCaches;
            crate::optimization::decode(preview.clone(), "FAKE456", action, None).unwrap();
            trim.extend(["--review", token, "--confirm"]);
            let result = execute(cleanup(), &trim).await.unwrap();
            assert_eq!(result["status"], "complete");
            assert_eq!(result["measured_change_bytes"], 0);
            crate::optimization::decode(result, "FAKE456", action, Some(token)).unwrap();
            assert!(execute(cleanup(), &trim).await.is_err());

            for (name, action) in [
                (
                    "kill-background",
                    crate::optimization::Action::KillBackground,
                ),
                ("compile", crate::optimization::Action::Compile),
            ] {
                let mut args = vec!["--serial=FAKE456", "performance", "apply", name];
                let preview = execute(cleanup(), &args).await.unwrap();
                let token = preview["review"].as_str().unwrap();
                crate::optimization::decode(preview.clone(), "FAKE456", action, None).unwrap();
                args.extend(["--review", token, "--confirm"]);
                let result = execute(cleanup(), &args).await.unwrap();
                assert_eq!(result["status"], "complete");
                assert_eq!(result["before"]["available_ram_bytes"], 2048 * 1024);
                assert_eq!(result["after"]["cpu_percent"], 10.0);
                assert!(result["after"]["temperature_c"].is_null());
                crate::optimization::decode(result, "FAKE456", action, Some(token)).unwrap();
            }

            let animations = || {
                let mut cmd = cleanup();
                cmd.env("FAKE_SCAN", "animations");
                cmd
            };
            let mut option = "--scale=0".to_string();
            for action in [
                crate::optimization::Action::Animations,
                crate::optimization::Action::RestoreAnimations,
            ] {
                let name = action.argument();
                let mut args = vec!["--serial=FAKE456", "performance", "apply", name, &option];
                let preview = execute(animations(), &args).await.unwrap();
                let token = preview["review"].as_str().unwrap();
                crate::optimization::decode(preview.clone(), "FAKE456", action, None).unwrap();
                args.extend(["--review", token, "--confirm"]);
                let result = execute(animations(), &args).await.unwrap();
                assert_eq!(result["status"], "complete");
                assert_eq!(result["after"]["animations"], preview["target"]);
                crate::optimization::decode(result, "FAKE456", action, Some(token)).unwrap();
                let journal = execute(animations(), &["--serial=FAKE456", "journal"])
                    .await
                    .unwrap();
                let entry = &journal["entries"][0];
                assert_eq!(entry["action"], name);
                if action == crate::optimization::Action::Animations {
                    option = format!("--record={}", entry["animation_restore"].as_str().unwrap());
                } else {
                    assert_eq!(entry["observed"]["transition_animation_scale"], "null");
                    assert_eq!(entry["recovery"], false);
                }
            }

            let mut offline = cleanup();
            offline.env("FAKE_ADB_STATE", "absent");
            let history = execute(offline, &["--serial=FAKE456", "diagnostics", "--days=7"])
                .await
                .unwrap();
            let typed: crate::diagnostics::History = serde_json::from_value(history).unwrap();
            let data = serde_json::to_value(typed).unwrap();
            assert_eq!(data["retention_days"], 90);
            let samples = data["samples"].as_array().unwrap();
            assert!(samples.iter().all(|row| row.get("by_cpu").is_none()));
            assert!(samples.iter().any(|row| {
                row["source"] == "compile"
                    && row["phase"] == "after"
                    && row["comparable_cpu"] == true
            }));

            let plan = execute(cleanup(), &["--serial=FAKE123", "cleanup", "plan"])
                .await
                .unwrap();
            assert!(crate::cleanup::decode(plan.clone(), "FAKE456").is_err());
            let decoded = crate::cleanup::decode(plan.clone(), "FAKE123").unwrap();
            assert_eq!(serde_json::to_value(decoded).unwrap(), plan);
            let id = format!("--plan-id={}", plan["plan_id"].as_str().unwrap());
            let show = [
                "cleanup",
                "show",
                &id,
                "--group=empty-folders",
                "--limit=50",
            ];
            let data = execute(cleanup(), &[&["--serial=FAKE123"][..], &show].concat())
                .await
                .unwrap();
            assert!(crate::cleanup::details(data.clone(), "FAKE123", "app-caches", 50).is_err());
            let typed = crate::cleanup::details(data, "FAKE123", "empty-folders", 50).unwrap();
            let folders = serde_json::to_value(typed).unwrap();
            assert_eq!(folders["items"][0]["path"], "/sdcard/Empty");
            assert_eq!(folders["group"]["bytes"], 0);
            assert!(
                execute(cleanup(), &[&["--serial=FAKE456"][..], &show].concat())
                    .await
                    .is_err()
            );

            let plan_id = plan["plan_id"].as_str().unwrap();
            let review = [
                "--serial=FAKE123",
                "cleanup",
                "technical",
                &id,
                "--group=empty-folders",
            ];
            let data = execute(cleanup(), &review).await.unwrap();
            let preview =
                crate::cleanup::technical(data, "FAKE123", plan_id, "empty-folders", None).unwrap();
            let token = format!("--review={}", preview.review);
            let apply = [&review[..], &[&token, "--confirm"]].concat();
            let data = execute(cleanup(), &apply).await.unwrap();
            assert_eq!(data["removed"], 1);
            crate::cleanup::technical(
                data,
                "FAKE123",
                plan_id,
                "empty-folders",
                Some(&preview.review),
            )
            .unwrap();
            assert!(execute(cleanup(), &apply).await.is_err());

            let mut health = engine.command();
            health
                .env("PATH", &paths)
                .env("MOBILE_OPTIMIZER_HOME", &home)
                .env("FAKE_ADB_STATE", "pair");
            let summary = execute(health, &["--serial=FAKE456", "health", "--summary"])
                .await
                .unwrap();
            assert!(crate::health::decode(summary.clone(), "FAKE123").is_err());
            let typed = crate::health::decode(summary, "FAKE456").unwrap();
            let data = serde_json::to_value(typed).unwrap();
            assert_eq!(data["charge_percent"]["value"], 56);
            assert_eq!(data["temperature_c"]["status"], "unavailable");
            assert_eq!(data["available_ram_bytes"]["value"], 2048 * 1024);
            assert_eq!(data["patch_age_days"]["value"], 31);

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
                let decode =
                    |serial, root, top| crate::storage::decode(data.clone(), serial, root, top);
                assert!(decode("FAKE456", "/sdcard/", 20).is_err());
                assert!(decode("FAKE123", "/sdcard/DCIM/", 20).is_err());
                assert!(decode("FAKE123", "/sdcard/", 2).is_err());
                let typed = decode("FAKE123", "/sdcard/", 20).unwrap();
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

            let mut cmd = engine.command();
            cmd.env("PATH", &paths).env("FAKE_ADB_STATE", "device");
            let data = execute(
                cmd,
                &[
                    "--serial=FAKE123",
                    "storage",
                    "--root=/sdcard/DCIM",
                    "--top=0",
                ],
            )
            .await
            .unwrap();
            let typed = crate::storage::decode(data.clone(), "FAKE123", "/sdcard/DCIM", 0).unwrap();
            assert_eq!(serde_json::to_value(typed).unwrap(), data);
            assert_eq!(data["files"]["count"], 1);
            assert_eq!(data["files"]["status"], "complete");
            assert_eq!(data["files"]["largest"], serde_json::json!([]));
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
