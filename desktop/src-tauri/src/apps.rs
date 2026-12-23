//! Local app inventory and individually reviewed changes. Names and usage stay in the local workspace.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use tauri::State;

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum Status {
    Installed,
    Tested,
    Untested,
    Protected,
    Unclassified,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum Protection {
    Essential,
    Family,
    Keyboard,
    Home,
}

#[derive(Debug, Deserialize, Serialize)]
struct AppEntry {
    package: String,
    name: Option<String>,
    preinstalled: bool,
    status: Status,
    protection: Option<Protection>,
    note: Option<String>,
    note_it: Option<String>,
    app_bytes: Option<u64>,
    data_bytes: Option<u64>,
    cache_bytes: Option<u64>,
    total_bytes: Option<u64>,
    last_used: Option<String>,
    idle_days: Option<u32>,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct AppInventory {
    serial: String,
    measured_at: String,
    apps: Vec<AppEntry>,
}

pub(crate) fn decode(data: serde_json::Value, serial: &str) -> Result<AppInventory, String> {
    let report: AppInventory = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if report.serial != serial {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[tauri::command]
pub async fn app_inventory(
    engine: State<'_, Engine>,
    serial: String,
) -> Result<AppInventory, String> {
    let argument = format!("--serial={serial}");
    let data = engine
        .run(&[&argument, "apps", "list", "--unused-days", "0"])
        .await?;
    decode(data, &serial)
}

#[derive(Debug, Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "snake_case")]
enum ChangeOutcome {
    Preview,
    Removed,
    Cleared,
    Refused,
    Uncertain,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum Action {
    Uninstall,
    ClearData,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct AppChange {
    action: Action,
    data_bytes: Option<u64>,
    cache_bytes: Option<u64>,
    serial: String,
    package: String,
    user: u32,
    name: Option<String>,
    version_code: String,
    preinstalled: bool,
    status: Status,
    review: String,
    outcome: ChangeOutcome,
    recovery: Option<bool>,
}

fn valid_review(token: &str) -> bool {
    token.len() == 64 && token.bytes().all(|b| b.is_ascii_hexdigit())
}

fn check_target(package: &str, review: Option<&str>) -> Result<(), String> {
    if !package.contains('.')
        || package.split('.').any(|part| {
            part.is_empty() || !part.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_')
        })
        || review.is_some_and(|token| !valid_review(token))
    {
        return Err("invalid_request".into());
    }
    Ok(())
}

pub(crate) fn decode_change(
    action: Action,
    value: serde_json::Value,
    serial: &str,
    package: &str,
    review: Option<&str>,
) -> Result<AppChange, String> {
    let result: AppChange = serde_json::from_value(value).map_err(|_| "invalid_report")?;
    if result.action != action
        || result.serial != serial
        || (action == Action::ClearData && result.outcome == ChangeOutcome::Removed)
        || (action == Action::Uninstall && result.outcome == ChangeOutcome::Cleared)
        || result.package != package
        || result.user != 0
        || !valid_review(&result.review)
        || review.is_some_and(|token| token != result.review)
        || (result.outcome == ChangeOutcome::Preview) != review.is_none()
        || matches!(result.status, Status::Protected)
    {
        return Err("invalid_report".into());
    }
    Ok(result)
}

async fn change(
    action: Action,
    engine: &Engine,
    serial: String,
    package: String,
    review: Option<&str>,
) -> Result<AppChange, String> {
    check_target(&package, review)?;
    let phone = format!("--serial={serial}");
    let step = match action {
        Action::Uninstall => "uninstall",
        Action::ClearData => "clear-data",
    };
    let mut args = vec![phone.as_str(), "apps", step, &package];
    if let Some(token) = review {
        args.extend(["--review", token, "--confirm"]);
    }
    decode_change(action, engine.run(&args).await?, &serial, &package, review)
}

#[tauri::command]
pub async fn review_app_removal(
    engine: State<'_, Engine>,
    serial: String,
    package: String,
) -> Result<AppChange, String> {
    change(Action::Uninstall, &engine, serial, package, None).await
}

#[tauri::command]
pub async fn confirm_app_removal(
    engine: State<'_, Engine>,
    serial: String,
    package: String,
    review: String,
) -> Result<AppChange, String> {
    change(Action::Uninstall, &engine, serial, package, Some(&review)).await
}

#[tauri::command]
pub async fn review_app_reset(
    engine: State<'_, Engine>,
    serial: String,
    package: String,
) -> Result<AppChange, String> {
    change(Action::ClearData, &engine, serial, package, None).await
}

#[tauri::command]
pub async fn confirm_app_reset(
    engine: State<'_, Engine>,
    serial: String,
    package: String,
    review: String,
) -> Result<AppChange, String> {
    change(Action::ClearData, &engine, serial, package, Some(&review)).await
}

#[derive(Debug, Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "snake_case")]
enum AccessOutcome {
    Preview,
    Available,
    Restored,
    Refused,
    Uncertain,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct AppRestore {
    serial: String,
    record: String,
    action: String,
    package: String,
    user: u32,
    preinstalled: bool,
    name: Option<String>,
    version_code: String,
    review: Option<String>,
    outcome: AccessOutcome,
}

pub(crate) fn decode_restore(
    value: serde_json::Value,
    serial: &str,
    record: &str,
    review: Option<&str>,
) -> Result<AppRestore, String> {
    let report: AppRestore = serde_json::from_value(value).map_err(|_| "invalid_report")?;
    let token = report.review.as_deref();
    if report.action != "restore-access"
        || report.serial != serial
        || report.record != record
        || report.user != 0
        || !report.preinstalled
        || check_target(&report.package, token).is_err()
        || match review {
            Some(id) => token != Some(id) || report.outcome == AccessOutcome::Preview,
            None => match report.outcome {
                AccessOutcome::Preview => token.is_none(),
                AccessOutcome::Available => token.is_some(),
                _ => true,
            },
        }
    {
        return Err("invalid_report".into());
    }
    Ok(report)
}

async fn restore(
    engine: &Engine,
    serial: String,
    record: String,
    review: Option<&str>,
) -> Result<AppRestore, String> {
    if !valid_review(&record) || review.is_some_and(|id| !valid_review(id)) {
        return Err("invalid_request".into());
    }
    let phone = format!("--serial={serial}");
    let mut args = vec![phone.as_str(), "apps", "restore-access", &record];
    if let Some(token) = review {
        args.extend(["--review", token, "--confirm"]);
    }
    decode_restore(engine.run(&args).await?, &serial, &record, review)
}

#[tauri::command]
pub async fn review_app_restore(
    engine: State<'_, Engine>,
    serial: String,
    record: String,
) -> Result<AppRestore, String> {
    restore(&engine, serial, record, None).await
}

#[tauri::command]
pub async fn confirm_app_restore(
    engine: State<'_, Engine>,
    serial: String,
    record: String,
    review: String,
) -> Result<AppRestore, String> {
    restore(&engine, serial, record, Some(&review)).await
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn app_restore_binds_scope_and_approval() {
        let record = "b".repeat(64);
        let token = "a".repeat(64);
        let mut data = serde_json::json!({
            "serial": "S", "package": "com.example.clock", "version_code": "4",
            "action": "restore-access", "record": record, "user": 0, "preinstalled": true,
            "review": token, "outcome": "preview"
        });
        assert!(decode_restore(data.clone(), "S", &record, None).is_ok());
        assert!(decode_restore(data.clone(), "Other", &record, None).is_err());
        assert!(decode_restore(data.clone(), "S", &token, None).is_err());
        assert!(decode_restore(data.clone(), "S", &record, Some(&token)).is_err());
        data["outcome"] = "restored".into();
        assert!(decode_restore(data.clone(), "S", &record, None).is_err());
        assert!(decode_restore(data.clone(), "S", &record, Some(&token)).is_ok());
        data["user"] = 10.into();
        assert!(decode_restore(data, "S", &record, Some(&token)).is_err());
        assert!(!valid_review("--confirm"));
    }

    #[test]
    fn removal_accepts_no_command_or_option() {
        for package in ["--confirm", "com.foo;ls", "com.foo --confirm", "x..y"] {
            assert!(check_target(package, None).is_err());
        }
        assert!(check_target("com.foo", Some("--confirm")).is_err());
        assert!(check_target("com.foo", Some(&"a".repeat(64))).is_ok());
    }
}
