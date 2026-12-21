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

#[derive(Deserialize, Serialize)]
#[serde(tag = "status", rename_all = "lowercase")]
pub enum LocalAnswer {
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
