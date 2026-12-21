//! Only an explicit settings action may change the local names of mounted folders.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use tauri::State;

#[derive(Deserialize)]
#[serde(tag = "action", rename_all = "lowercase", deny_unknown_fields)]
pub enum Change {
    Register {
        name: String,
        folder: String,
        template: Option<String>,
    },
    Rename {
        id: String,
        name: String,
        template: Option<String>,
    },
    Forget {
        id: String,
    },
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Availability {
    Ready,
    Ambiguous,
    Unavailable,
}

#[derive(Deserialize, Serialize)]
struct Entry {
    id: String,
    name: String,
    destination: String,
    template: Option<String>,
    status: Availability,
    capacity_bytes: Option<u64>,
    free_bytes: Option<u64>,
}

#[derive(Deserialize, Serialize)]
pub struct Registry {
    serial: String,
    aliases: Vec<Entry>,
    dry_run: bool,
}

#[tauri::command]
pub async fn named_destinations(
    engine: State<'_, Engine>,
    serial: String,
    change: Option<Change>,
) -> Result<Registry, String> {
    let identity = format!("--serial={serial}");
    let mut args = vec![identity.as_str(), "transfer", "aliases"];
    let (mut options, template) = match change {
        Some(Change::Register {
            name,
            folder,
            template,
        }) => (
            vec![format!("--register={name}"), format!("--dest={folder}")],
            template,
        ),
        Some(Change::Rename { id, name, template }) => (
            vec![format!("--rename={id}"), format!("--name={name}")],
            template,
        ),
        Some(Change::Forget { id }) => (vec![format!("--forget={id}")], None),
        None => (vec![], None),
    };
    if let Some(value) = template {
        options.push(format!("--template={value}"));
    }
    if !options.is_empty() {
        args.extend(options.iter().map(String::as_str));
        args.push("--confirm");
    }
    let data = engine.run(&args).await?;
    let result: Registry = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    if result.serial != serial || result.dry_run {
        return Err("invalid_report".into());
    }
    Ok(result)
}
