use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use tauri::State;

// Keep the fixed destination in sync with the plugin's preview.
const LICENSE_URL: &str = "https://developer.android.com/studio/terms";

#[derive(Deserialize, Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum AdbSetup {
    ConfirmationRequired {
        version: String,
        destination: String,
    },
    Available,
    Installed,
    Busy,
    DownloadFailed,
    InvalidArchive,
    LocalError,
    UnsupportedPlatform,
}

#[tauri::command]
pub async fn adb_setup(engine: State<'_, Engine>, confirm: bool) -> Result<AdbSetup, String> {
    let mut args = vec!["setup", "adb"];
    if confirm {
        args.push("--confirm");
    }
    let data = engine.run(&args).await?;
    serde_json::from_value(data).map_err(|_| "invalid_report".into())
}

#[tauri::command]
pub async fn open_adb_license() -> Result<(), String> {
    let opened = tokio::process::Command::new("/usr/bin/open")
        .arg(LICENSE_URL)
        .status()
        .await
        .map_err(|_| "open_failed")?;
    if opened.success() {
        Ok(())
    } else {
        Err("open_failed".into())
    }
}
