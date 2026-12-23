//! Only inert text, filters and display references cross this boundary. There is no provider or plan handle.
use crate::{engine::Engine, file_filters::Criteria};
use serde::{Deserialize, Serialize};
use serde_json::json;
use tauri::State;

#[derive(Deserialize)]
#[serde(tag = "action", rename_all = "lowercase", deny_unknown_fields)]
pub enum Request {
    List,
    Open {
        id: String,
    },
    History {
        enabled: bool,
    },
    Delete {
        id: String,
    },
    Append {
        id: Option<String>,
        question: String,
        answer: String,
        view: Option<Box<View>>,
    },
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Reference {
    id: String,
    size: u64,
    modified: u64,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct View {
    criteria: Criteria,
    files: Vec<Reference>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Summary {
    number: usize,
    count: usize,
    category: Option<String>,
    extensions: Vec<String>,
}

#[derive(Deserialize, Serialize)]
struct Item {
    id: String,
    updated: String,
    count: usize,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Turn {
    time: String,
    question: String,
    answer: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    summary: Option<Summary>,
}

#[derive(Deserialize, Serialize)]
pub struct History {
    history: bool,
    conversations: Vec<Item>,
    id: Option<String>,
    turns: Vec<Turn>,
}

#[tauri::command]
pub async fn conversation(
    engine: State<'_, Engine>,
    serial: String,
    request: Request,
) -> Result<History, String> {
    let identity = format!("--serial={serial}");
    let mut args = vec![identity.as_str(), "conversations"];
    let mut payload = None;
    let thread;
    match &request {
        Request::List => args.push("list"),
        Request::Open { id } => {
            thread = format!("--id={id}");
            args.extend(["open", &thread]);
        }
        Request::History { enabled } => args.extend([
            "history",
            "--history",
            if *enabled { "on" } else { "off" },
            "--confirm",
        ]),
        Request::Delete { id } => {
            thread = format!("--id={id}");
            args.extend(["delete", &thread, "--confirm"]);
        }
        Request::Append {
            id,
            question,
            answer,
            view,
        } => {
            args.extend(["append", "--confirm"]);
            if let Some(id) = id {
                thread = format!("--id={id}");
                args.push(&thread);
            }
            let mut input = json!({"question": question, "answer": answer});
            if let Some(view) = view {
                input["view"] = json!(view);
            }
            payload = Some(input);
        }
    }
    let data = match payload {
        Some(text) => engine.run_input(&args, &text).await?,
        None => engine.run(&args).await?,
    };
    serde_json::from_value(data).map_err(|_| "invalid_report".into())
}

#[derive(Deserialize, Serialize)]
pub struct Capability {
    available: bool,
}

// Only local, built-in navigation can be offered. Never forward a command.
#[derive(Deserialize, Serialize)]
pub struct HelpActions {
    files: Capability,
    storage: Capability,
}

// App and recovery targets are resolved locally. These destinations can
// open a manual review but never carry a plan or an approval.
#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum AppFilter {
    All,
    Unused,
    Preinstalled,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum Group {
    TempFiles,
    ThumbnailCache,
    GalleryBin,
    AppInstallers,
    WhatsappSent,
    AppCaches,
    EmptyFolders,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Indicator {
    BatteryCondition,
    TemperatureC,
    AvailableRamBytes,
    ChargePercent,
    UptimeDays,
    PatchAgeDays,
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "action", rename_all = "kebab-case", deny_unknown_fields)]
pub enum Maintenance {
    Analysis {},
    Priorities {},
    Space {
        target_bytes: std::num::NonZeroU64,
        exclude_photos: bool,
    },
    Uninstall {
        package: String,
    },
    ClearData {
        package: String,
    },
    RestoreAccess {
        record: String,
    },
    TrimCaches {},
    KillBackground {},
    Compile {},
    Animations {
        scale: crate::optimization::Scale,
    },
    RestoreAnimations {
        record: String,
    },
    Apps {
        filter: AppFilter,
        #[serde(skip_serializing_if = "Option::is_none")]
        days: Option<std::num::NonZeroU32>,
    },
    Cleanup {
        #[serde(skip_serializing_if = "Option::is_none")]
        group: Option<Group>,
    },
    Health {
        #[serde(skip_serializing_if = "Option::is_none")]
        indicator: Option<Indicator>,
    },
    Performance {},
    Diagnostics {
        #[serde(skip_serializing_if = "Option::is_none")]
        days: Option<u16>,
        #[serde(skip_serializing_if = "Option::is_none")]
        date_from: Option<String>,
        #[serde(skip_serializing_if = "Option::is_none")]
        date_to: Option<String>,
    },
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "status", rename_all = "lowercase")]
pub enum LocalAnswer {
    Maintenance {
        proposal: Maintenance,
        #[serde(skip_serializing_if = "Option::is_none")]
        answer: Option<String>,
    },
    Revisit {
        number: usize,
        view: Option<Box<View>>,
    },
    Answered {
        answer: String,
    },
    Help {
        answer: String,
        capabilities: HelpActions,
    },
    Redirect {
        answer: String,
    },
    Unhandled {
        #[serde(default)]
        investigating: bool,
    },
}

#[tauri::command]
pub async fn ask_history(
    engine: State<'_, Engine>,
    serial: Option<String>,
    question: String,
    connected: bool,
    id: Option<String>,
    views: Option<Vec<Summary>>,
) -> Result<LocalAnswer, String> {
    let identity = serial.map(|serial| format!("--serial={serial}"));
    let mut args = vec!["conversations", "ask"];
    if let Some(serial) = identity.as_deref() {
        args.insert(0, serial);
    }
    if connected {
        args.push("--connected");
    }
    let thread = id.map(|id| format!("--id={id}"));
    if let Some(thread) = thread.as_deref() {
        args.push(thread);
    }
    let mut input = json!({"question": question});
    if let Some(views) = views {
        input["views"] = json!(views);
    }
    let result = engine.run_input(&args, &input).await?;
    serde_json::from_value(result).map_err(|_| "invalid_report".into())
}

#[test]
fn rejects_action_metadata_and_private_credentials() {
    assert!(serde_json::from_value::<Request>(json!({
        "action":"append","question":"Move","answer":"Review","api_key":"example"
    }))
    .is_err());
    assert!(serde_json::from_value::<Turn>(json!({
        "time":"2026-04-04","question":"Move","answer":"Review","confirm":true
    }))
    .is_err());
    assert!(serde_json::from_value::<Reference>(json!({
        "id":"a", "size":1, "modified":2, "path":"private"
    }))
    .is_err());
    let recalled: LocalAnswer = serde_json::from_value(json!({
        "status":"revisit", "number":4, "confirm":true, "question":"old message"
    }))
    .unwrap();
    assert_eq!(
        serde_json::to_value(recalled).unwrap(),
        json!({"status":"revisit", "number":4, "view":null})
    );
    let result: LocalAnswer = serde_json::from_value(json!({
        "status":"answered","answer":"12 B","summary":{"private":"unused"}
    }))
    .unwrap();
    assert_eq!(
        serde_json::to_value(result).unwrap(),
        json!({"status":"answered","answer":"12 B"})
    );
}

#[test]
fn help_only_passes_built_in_availability() {
    let result: LocalAnswer = serde_json::from_value(json!({
        "status": "help", "answer": "Browse",
        "capabilities": {
            "files": {"available": true, "command": "ignored"},
            "storage": {"available": false},
            "other": {"available": true}
        }
    }))
    .unwrap();
    assert_eq!(
        serde_json::to_value(result).unwrap()["capabilities"],
        json!({"files":{"available":true},"storage":{"available":false}})
    );
}

#[test]
fn maintenance_views_only_accept_local_controls() {
    let item =
        json!({"status":"maintenance","proposal":{"action":"apps","filter":"unused","days":182}});
    let parsed = serde_json::from_value::<LocalAnswer>(item.clone()).unwrap();
    assert_eq!(serde_json::to_value(parsed).unwrap(), item);
    for proposal in [
        json!({"action":"apps","filter":"unused","days":0}),
        json!({"action":"cleanup","group":"unknown"}),
        json!({"action":"health","indicator":"execute"}),
        json!({"action":"performance","confirm":true}),
        json!({"action":"diagnostics","serial":"other"}),
        json!({"action":"uninstall"}),
        json!({"action":"clear-data","package":"org.example","confirm":true}),
        json!({"action":"animations","scale":"2"}),
        json!({"action":"space","target_bytes":0,"exclude_photos":true}),
        json!({"action":"space","target_bytes":1024,"plan_id":"invented"}),
        json!({"action":"restore-access","record":"fake","command":"run"}),
    ] {
        assert!(serde_json::from_value::<Maintenance>(proposal).is_err());
    }
}

#[test]
fn editable_goals_keep_exact_scope_without_authorization() {
    for proposal in [
        json!({"action":"space","target_bytes":10737418240_u64,"exclude_photos":true}),
        json!({"action":"clear-data","package":"org.example"}),
        json!({"action":"animations","scale":"0.5"}),
        json!({"action":"restore-animations","record":"a".repeat(64)}),
    ] {
        let reply = json!({"status":"maintenance","proposal":proposal});
        let parsed = serde_json::from_value::<LocalAnswer>(reply.clone()).unwrap();
        assert_eq!(serde_json::to_value(parsed).unwrap(), reply);
    }
}
