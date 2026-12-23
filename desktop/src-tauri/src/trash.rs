//! Only restore needs the phone. Its destination always comes from the engine.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use tauri::State;

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Availability {
    Available,
    Unavailable,
    Missing,
    Corrupt,
    Expired,
    Emptied,
}

#[derive(Deserialize, Serialize)]
struct Item {
    id: String,
    path: String,
    size: u64,
    status: Availability,
    stored_at: u64,
    expires_at: Option<u64>,
    eligible: bool,
}

#[derive(Deserialize, Serialize)]
struct Volume {
    id: String,
    path: String,
    available: bool,
    free_bytes: Option<u64>,
    used_bytes: Option<u64>,
    recoverable: Option<usize>,
    days: String,
    items: Vec<Item>,
}

#[derive(Deserialize, Serialize)]
pub struct Inventory {
    serial: String,
    volumes: Vec<Volume>,
}

#[derive(Deserialize, Serialize, PartialEq, Copy, Clone)]
#[serde(rename_all = "lowercase")]
pub enum Action {
    Retention,
    Expire,
    Empty,
}

#[derive(Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "lowercase")]
enum Status {
    Preview,
    Complete,
    Partial,
}

#[derive(Deserialize, Serialize)]
struct Affected {
    id: String,
    path: String,
    size: u64,
    outcome: Option<String>,
}

#[derive(Deserialize, Serialize)]
pub struct Change {
    serial: String,
    volume: String,
    action: Action,
    days: String,
    previous: String,
    status: Status,
    review: String,
    count: usize,
    bytes: u64,
    items: Vec<Affected>,
}

pub(crate) fn inventory(data: Value, serial: &str) -> Result<Inventory, String> {
    let list: Inventory = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if list.serial != serial
        || list
            .volumes
            .iter()
            .any(|v| v.available != v.free_bytes.is_some())
    {
        return Err("invalid_report".into());
    }
    Ok(list)
}

#[tauri::command]
pub async fn list_trash(engine: State<'_, Engine>, serial: String) -> Result<Inventory, String> {
    inventory(
        engine
            .run(&[&format!("--serial={serial}"), "trash", "list"])
            .await?,
        &serial,
    )
}

#[derive(Deserialize)]
pub struct Request {
    volume: String,
    action: Action,
    days: Option<String>,
    review: Option<String>,
    confirm: bool,
}

impl Request {
    pub(crate) fn decode(&self, data: Value, serial: &str) -> Result<Change, String> {
        let report: Change = serde_json::from_value(data).map_err(|_| "invalid_report")?;
        if report.serial != serial
            || report.volume != self.volume
            || report.action != self.action
            || self.days.as_ref().is_some_and(|days| *days != report.days)
            || report.count != report.items.len()
            || report
                .items
                .iter()
                .try_fold(0u64, |sum, i| sum.checked_add(i.size))
                != Some(report.bytes)
            || self.confirm == (report.status == Status::Preview)
            || self.review.as_ref().is_some_and(|id| *id != report.review)
        {
            return Err("invalid_report".into());
        }
        Ok(report)
    }
}

#[tauri::command]
pub async fn change_trash(
    engine: State<'_, Engine>,
    serial: String,
    request: Request,
) -> Result<Change, String> {
    if request.confirm != request.review.is_some()
        || (request.action == Action::Retention) != request.days.is_some()
    {
        return Err("invalid_request".into());
    }
    let identity = format!("--serial={serial}");
    let action = match request.action {
        Action::Retention => "retention",
        Action::Expire => "expire",
        Action::Empty => "empty",
    };
    let volume = format!("--volume={}", request.volume);
    let mut args = vec![identity.as_str(), "trash", action, &volume];
    let days;
    let review;
    if let Some(value) = &request.days {
        days = format!("--days={value}");
        args.push(&days);
    }
    if let Some(id) = &request.review {
        review = format!("--review={id}");
        args.extend([review.as_str(), "--confirm"]);
    }
    request.decode(engine.run(&args).await?, &serial)
}

#[derive(Deserialize, Serialize, PartialEq)]
#[serde(rename_all = "lowercase")]
enum RecoveryStatus {
    Preview,
    Blocked,
    Failed,
    Complete,
}

#[derive(Deserialize, Serialize)]
pub struct Recovery {
    serial: String,
    record: String,
    path: String,
    destination: String,
    size: u64,
    status: RecoveryStatus,
    outcome: String,
    review: Option<String>,
}

#[derive(Clone, Copy, PartialEq)]
pub(crate) enum Target {
    Computer,
    Phone,
}

pub(crate) fn recovery(
    data: Value,
    serial: &str,
    record: &str,
    review: Option<&str>,
    target: Target,
) -> Result<Recovery, String> {
    if (target == Target::Phone) != (data["action"] == "restore") {
        return Err("invalid_report".into());
    }
    let report: Recovery = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    let valid = match report.status {
        RecoveryStatus::Preview => {
            review.is_none() && report.outcome == "ready" && report.review.is_some()
        }
        RecoveryStatus::Blocked => review.is_none() && report.review.is_none(),
        RecoveryStatus::Complete | RecoveryStatus::Failed => {
            review.is_some() && review == report.review.as_deref()
        }
    };
    let success = match target {
        Target::Computer => "recovered",
        Target::Phone if report.path == report.destination => "restored",
        Target::Phone => return Err("invalid_report".into()),
    };
    if report.serial != serial
        || report.record != record
        || !valid
        || (report.status == RecoveryStatus::Complete) != (report.outcome == success)
        || (report.status == RecoveryStatus::Preview) != (report.outcome == "ready")
    {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[tauri::command]
pub async fn recover_trash(
    engine: State<'_, Engine>,
    serial: String,
    record: String,
    folder: String,
    review: Option<String>,
    confirm: bool,
) -> Result<Recovery, String> {
    if confirm != review.is_some() {
        return Err("invalid_request".into());
    }
    let identity = format!("--serial={serial}");
    let item = format!("--record={record}");
    let destination = format!("--dest={folder}");
    let mut args = vec![identity.as_str(), "trash", "recover", &item, &destination];
    let approved;
    if let Some(id) = &review {
        approved = format!("--review={id}");
        args.extend([approved.as_str(), "--confirm"]);
    }
    recovery(
        engine.run(&args).await?,
        &serial,
        &record,
        review.as_deref(),
        Target::Computer,
    )
}

#[tauri::command]
pub async fn restore_trash(
    engine: State<'_, Engine>,
    serial: String,
    record: String,
    review: Option<String>,
    confirm: bool,
) -> Result<Recovery, String> {
    if confirm != review.is_some() {
        return Err("invalid_request".into());
    }
    let identity = format!("--serial={serial}");
    let item = format!("--record={record}");
    let mut args = vec![identity.as_str(), "trash", "restore", &item];
    let approved;
    if let Some(id) = &review {
        approved = format!("--review={id}");
        args.extend([approved.as_str(), "--confirm"]);
    }
    recovery(
        engine.run(&args).await?,
        &serial,
        &record,
        review.as_deref(),
        Target::Phone,
    )
}
