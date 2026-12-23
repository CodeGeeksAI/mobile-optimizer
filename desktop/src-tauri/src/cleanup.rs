use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use tauri::State;

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Coverage {
    Complete,
    Partial,
    Unavailable,
    Estimated,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Handling {
    Regenerable,
    Review,
    Personal,
    Folders,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
enum Action {
    DeleteFiles,
    RemoveFolders,
    TrimCaches,
}

#[derive(Debug, Deserialize, Serialize)]
struct Group {
    id: String,
    title: String,
    note: String,
    action: Action,
    handling: Handling,
    contains_media: bool,
    coverage: Coverage,
    bytes: Option<u64>,
    count: Option<u64>,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct CleanupPlan {
    serial: String,
    plan_id: String,
    measured_at: String,
    coverage: Coverage,
    groups: Vec<Group>,
}

#[derive(Debug, Deserialize, Serialize)]
struct Item {
    #[serde(skip_serializing_if = "Option::is_none")]
    id: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    category: Option<String>,
    path: String,
    size: u64,
    modified: Option<u64>,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct CleanupDetails {
    serial: String,
    group: Group,
    items: Vec<Item>,
}

pub(crate) fn decode(data: serde_json::Value, serial: &str) -> Result<CleanupPlan, String> {
    let report: CleanupPlan = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if report.serial != serial || report.plan_id.is_empty() {
        return Err("invalid_report".into());
    }
    Ok(report)
}

pub(crate) fn details(
    data: serde_json::Value,
    serial: &str,
    group: &str,
    limit: u32,
) -> Result<CleanupDetails, String> {
    let report: CleanupDetails = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if report.serial != serial || report.group.id != group || report.items.len() > limit as usize {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[tauri::command]
pub async fn cleanup_plan(
    engine: State<'_, Engine>,
    serial: String,
) -> Result<CleanupPlan, String> {
    let data = engine
        .run(&[&format!("--serial={serial}"), "cleanup", "plan"])
        .await?;
    decode(data, &serial)
}

#[tauri::command]
pub async fn cleanup_group(
    engine: State<'_, Engine>,
    serial: String,
    plan_id: String,
    group: String,
    limit: u32,
) -> Result<CleanupDetails, String> {
    let data = engine
        .run(&[
            &format!("--serial={serial}"),
            "cleanup",
            "show",
            &format!("--plan-id={plan_id}"),
            &format!("--group={group}"),
            &format!("--limit={limit}"),
        ])
        .await?;
    details(data, &serial, &group, limit)
}

#[derive(Deserialize, Serialize)]
pub struct TechnicalCleanup {
    serial: String,
    plan_id: String,
    group: String,
    pub(crate) review: String,
    paths: Vec<String>,
    bytes: u64,
    count: usize,
    status: String,
    removed: Option<usize>,
    removed_bytes: Option<u64>,
    remaining: Option<usize>,
    uncertain: Option<usize>,
    phone_free_before: Option<u64>,
    phone_free_after: Option<u64>,
    measured_change_bytes: Option<i64>,
}

pub(crate) fn technical(
    data: serde_json::Value,
    serial: &str,
    plan_id: &str,
    group: &str,
    review: Option<&str>,
) -> Result<TechnicalCleanup, String> {
    let report: TechnicalCleanup = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    let total = report
        .removed
        .zip(report.remaining)
        .and_then(|(a, b)| a.checked_add(b))
        .zip(report.uncertain)
        .and_then(|(a, b)| a.checked_add(b));
    let valid = match review {
        Some(token) => {
            report.review == token
                && total == Some(report.count)
                && matches!(report.status.as_str(), "complete" | "partial" | "failed")
                && (report.status == "complete") == (report.removed == Some(report.count))
        }
        None => report.status == "preview" && total.is_none(),
    };
    if !valid
        || report.serial != serial
        || report.plan_id != plan_id
        || report.group != group
        || report.review.len() != 64
        || !report.review.bytes().all(|c| c.is_ascii_hexdigit())
        || report.count == 0
        || report.paths.len() != report.count
        || (group == "empty-folders" && report.bytes != 0)
    {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[tauri::command]
pub async fn review_technical_cleanup(
    engine: State<'_, Engine>,
    serial: String,
    plan_id: String,
    group: String,
) -> Result<TechnicalCleanup, String> {
    let data = engine
        .run(&[
            &format!("--serial={serial}"),
            "cleanup",
            "technical",
            &format!("--plan-id={plan_id}"),
            &format!("--group={group}"),
        ])
        .await?;
    technical(data, &serial, &plan_id, &group, None)
}

#[tauri::command]
pub async fn apply_technical_cleanup(
    engine: State<'_, Engine>,
    serial: String,
    plan_id: String,
    group: String,
    review: String,
) -> Result<TechnicalCleanup, String> {
    let data = engine
        .run(&[
            &format!("--serial={serial}"),
            "cleanup",
            "technical",
            &format!("--plan-id={plan_id}"),
            &format!("--group={group}"),
            &format!("--review={review}"),
            "--confirm",
        ])
        .await?;
    technical(data, &serial, &plan_id, &group, Some(&review))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn recoverable_cleanup_preserves_the_file_selection_identity() {
        let photo = json!({
            "id": "a".repeat(64), "path": "/sdcard/WhatsApp/Media/Images/Sent/only.jpg",
            "size": 80, "modified": 123, "category": "Images"
        });
        let data = json!({
            "serial": "FAKE123",
            "group": { "id": "whatsapp-sent", "title": "Sent", "note": "Check first.",
                "handling": "personal", "action": "delete-files", "contains_media": true,
                "coverage": "complete", "bytes": 80, "count": 1 },
            "items": [photo]
        });
        let report = details(data, "FAKE123", "whatsapp-sent", 1).unwrap();
        let item = serde_json::to_value(&report.items[0]).unwrap();
        assert_eq!(item, photo);
        let _: crate::file_filters::Candidate = serde_json::from_value(item).unwrap();
    }
}
