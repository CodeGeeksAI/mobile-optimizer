use crate::{apps, cleanup, deletion, engine::Engine, optimization, transfer};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use tauri::State;

#[derive(Copy, Clone, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "kebab-case")]
enum Action {
    Copy,
    Move,
    Trash,
    Uninstall,
    TrimCaches,
    ThumbnailCache,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Choice {
    id: String,
    action: Action,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Edit {
    plan_id: Option<String>,
    target_bytes: u64,
    exclude_photos: bool,
    excluded: Vec<String>,
    selected: Vec<Choice>,
    source: String,
    page: u32,
}

#[derive(Serialize, Deserialize)]
struct File {
    id: String,
    path: String,
    category: String,
    size: u64,
    modified: u64,
}

#[derive(Serialize, Deserialize)]
struct Item {
    id: String,
    kind: String,
    group: Option<String>,
    file: Option<File>,
    package: Option<String>,
    name: Option<String>,
    bytes: Option<u64>,
    estimated_bytes: Option<u64>,
    action: Option<Action>,
    actions: Vec<Action>,
    blocked: Option<bool>,
}

#[derive(Serialize, Deserialize)]
struct Coverage {
    files: String,
    cleanup: String,
    apps: String,
}

#[derive(Serialize, Deserialize)]
struct Outcome {
    id: String,
    action: Action,
    status: String,
    target: Option<String>,
    removal: Option<String>,
    remaining: Option<u64>,
    uncertain: Option<u64>,
}

#[derive(Serialize, Deserialize)]
pub struct SpacePlan {
    next_action: Option<Action>,
    outcomes: Vec<Outcome>,
    resuming: bool,
    transfer_blocked: bool,
    phone_free_before: Option<u64>,
    phone_free_after: Option<u64>,
    measured_change_bytes: Option<i64>,
    observed_gap_bytes: Option<u64>,
    serial: String,
    plan_id: String,
    measured_at: String,
    cleanup_id: Option<String>,
    target_bytes: u64,
    estimated_bytes: u64,
    shortfall_bytes: u64,
    exclude_photos: bool,
    excluded: Vec<String>,
    coverage: Coverage,
    selected: Vec<Item>,
    candidates: Vec<Item>,
    source: String,
    page: u32,
    pages: u32,
}

fn decode(data: Value, serial: &str, edit: &Edit) -> Result<SpacePlan, String> {
    let plan: SpacePlan = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if plan.serial != serial
        || plan.plan_id.len() != 64
        || edit.plan_id.as_ref().is_some_and(|id| id != &plan.plan_id)
        || plan.target_bytes != edit.target_bytes
        || plan.exclude_photos != edit.exclude_photos
        || plan.selected.iter().any(|row| {
            edit.excluded.contains(&row.id)
                || !edit.selected.iter().any(|choice| {
                    choice.id == row.id && row.action.as_ref() == Some(&choice.action)
                })
        })
        || plan
            .candidates
            .iter()
            .any(|row| row.actions.is_empty() || row.blocked.is_none() || row.action.is_some())
    {
        return Err("invalid_report".into());
    }
    Ok(plan)
}

// Starting an expensive read is explicit. Editing an existing measurement
// never falls back to another scan, even if its local reference expired.
#[tauri::command]
pub async fn space_plan(
    engine: State<'_, Engine>,
    serial: String,
    edit: Edit,
) -> Result<SpacePlan, String> {
    let step = if edit.plan_id.is_some() {
        "edit"
    } else {
        "scan"
    };
    let input = serde_json::to_value(&edit).map_err(|_| "invalid_request")?;
    let data = engine
        .run_input(&[&format!("--serial={serial}"), "space", step], &input)
        .await?;
    decode(data, &serial, &edit)
}

#[test]
fn space_plan_binds_phone_and_exclusions() {
    use serde_json::json;
    use std::{env, path::Path};
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
    let fixture = root.join("tests/fixtures/bridge");
    let path = env::var_os("PATH").unwrap();
    let path = env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
    let engine = Engine::new(root);
    let home = env::temp_dir().join(format!("mobile-space-{}", std::process::id()));
    let mut input = json!({"target_bytes":3000, "exclude_photos":true,
        "excluded":[], "selected":[], "source":"all", "page":0});
    tauri::async_runtime::block_on(async {
        let run = |step: &'static str, request: Value| {
            let mut command = engine.command();
            command
                .env("PATH", &path)
                .env("FAKE_ADB_STATE", "device")
                .env("MOBILE_OPTIMIZER_HOME", &home);
            async move {
                Engine::run_with_input(command, &["--serial=FAKE123", "space", step], &request)
                    .await
                    .unwrap()
            }
        };
        let report = run("scan", input.clone()).await;
        let edit = serde_json::from_value(input.clone()).unwrap();
        assert!(decode(report.clone(), "OTHER", &edit).is_err());
        let plan = decode(report, "FAKE123", &edit).unwrap();
        input["plan_id"] = json!(plan.plan_id);
        for item in plan.candidates.iter().filter(|item| item.file.is_some()) {
            input["selected"]
                .as_array_mut()
                .unwrap()
                .push(json!({"id":item.id, "action":"move"}));
        }
        let result = run("edit", input.clone()).await;
        let request = serde_json::from_value(input.clone()).unwrap();
        let updated = decode(result, "FAKE123", &request).unwrap();
        input["selected"] = json!([{"id":"trim-caches", "action":"trim-caches"}]);
        let preview_data = run("step", input.clone()).await;
        assert!(preview(preview_data.clone(), "FAKE123", &request).is_err());
        let request = serde_json::from_value(input).unwrap();
        let checked = preview(preview_data, "FAKE123", &request).unwrap();
        assert!(matches!(checked.detail, Detail::Cache(_)));
        assert_eq!(updated.selected.len(), 1);
        assert_eq!(updated.shortfall_bytes, 952);
    });
    std::fs::remove_dir_all(home).unwrap();
}

#[derive(Serialize)]
#[serde(untagged)]
pub enum Detail {
    Transfer(transfer::Transfer),
    Trash(deletion::Deletion),
    App(apps::AppChange),
    Cache(optimization::Optimization),
    Thumbnails(cleanup::TechnicalCleanup),
}

#[derive(Serialize, Deserialize)]
pub struct Step<T = Detail> {
    serial: String,
    plan_id: String,
    action: Action,
    review: String,
    ready: bool,
    requires_media: bool,
    detail: T,
}

fn preview(data: Value, serial: &str, edit: &Edit) -> Result<Step, String> {
    let step: Step<Value> = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    let selected = |id: &str| {
        !edit.excluded.iter().any(|key| key == id)
            && edit
                .selected
                .iter()
                .any(|item| item.action == step.action && item.id == id)
    };
    if step.serial != serial
        || edit.plan_id.as_ref() != Some(&step.plan_id)
        || step.review.len() != 64
        || !step.review.bytes().all(|c| c.is_ascii_hexdigit())
    {
        return Err("invalid_report".into());
    }
    let data = step.detail;
    if matches!(step.action, Action::Move | Action::Copy | Action::Trash) {
        let items = data["items"].as_array().ok_or("invalid_report")?;
        if items
            .iter()
            .any(|row| !row["id"].as_str().is_some_and(selected))
            || !matches!(data["status"].as_str(), Some("preview" | "dry_run"))
        {
            return Err("invalid_report".into());
        }
    }
    let detail = match step.action {
        Action::Move => Detail::Transfer(transfer::decode(data, serial, transfer::Mode::Move)?),
        Action::Copy => Detail::Transfer(transfer::decode(data, serial, transfer::Mode::Copy)?),
        Action::Trash => {
            Detail::Trash(deletion::decode(data, serial, deletion::Mode::Trash, None)?)
        }
        Action::TrimCaches if selected("trim-caches") => Detail::Cache(optimization::decode(
            data,
            serial,
            optimization::Action::TrimCaches,
            None,
        )?),
        Action::ThumbnailCache if selected("thumbnail-cache") => {
            let id = data["plan_id"].as_str().ok_or("invalid_report")?.to_owned();
            Detail::Thumbnails(cleanup::technical(
                data,
                serial,
                &id,
                "thumbnail-cache",
                None,
            )?)
        }
        Action::Uninstall => {
            let package = data["package"].as_str().ok_or("invalid_report")?.to_owned();
            if !selected(&format!("app:{package}")) {
                return Err("invalid_report".into());
            }
            Detail::App(apps::decode_change(
                apps::Action::Uninstall,
                data,
                serial,
                &package,
                None,
            )?)
        }
        _ => return Err("invalid_report".into()),
    };
    Ok(Step {
        serial: step.serial,
        plan_id: step.plan_id,
        action: step.action,
        review: step.review,
        ready: step.ready,
        requires_media: step.requires_media,
        detail,
    })
}

#[tauri::command]
pub async fn review_space_step(
    engine: State<'_, Engine>,
    serial: String,
    edit: Edit,
    destination: Option<String>,
) -> Result<Step, String> {
    let input = serde_json::to_value(&edit).map_err(|_| "invalid_request")?;
    let phone = format!("--serial={serial}");
    let mut args = vec![phone.as_str(), "space", "step"];
    let folder = destination.map(|path| format!("--dest={path}"));
    if let Some(value) = folder.as_deref() {
        args.push(value);
    }
    preview(engine.run_input(&args, &input).await?, &serial, &edit)
}

#[tauri::command]
pub async fn apply_space_step(
    engine: State<'_, Engine>,
    serial: String,
    edit: Edit,
    review: String,
    allow_media: bool,
) -> Result<SpacePlan, String> {
    if review.len() != 64 || !review.bytes().all(|c| c.is_ascii_hexdigit()) {
        return Err("invalid_request".into());
    }
    let input = serde_json::to_value(&edit).map_err(|_| "invalid_request")?;
    let phone = format!("--serial={serial}");
    let mut args = vec![
        phone.as_str(),
        "space",
        "step",
        "--review",
        &review,
        "--confirm",
    ];
    if allow_media {
        args.push("--allow-media");
    }
    decode(engine.run_input(&args, &input).await?, &serial, &edit)
}
