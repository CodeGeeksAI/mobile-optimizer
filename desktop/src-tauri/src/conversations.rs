//! Only inert text crosses this boundary. There is no provider or plan handle.
use crate::engine::Engine;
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
    },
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
        } => {
            args.extend(["append", "--confirm"]);
            if let Some(id) = id {
                thread = format!("--id={id}");
                args.push(&thread);
            }
            payload = Some(json!({"question": question, "answer": answer}));
        }
    }
    let data = match payload {
        Some(text) => engine.run_input(&args, &text).await?,
        None => engine.run(&args).await?,
    };
    serde_json::from_value(data).map_err(|_| "invalid_report".into())
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "status", rename_all = "lowercase")]
pub enum LocalAnswer {
    Answered { answer: String },
    Unhandled,
}

#[tauri::command]
pub async fn ask_history(
    engine: State<'_, Engine>,
    serial: String,
    question: String,
    connected: bool,
) -> Result<LocalAnswer, String> {
    let identity = format!("--serial={serial}");
    let mut args = vec![identity.as_str(), "conversations", "ask"];
    if connected {
        args.push("--connected");
    }
    let result = engine
        .run_input(&args, &json!({"question":question}))
        .await?;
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
    let result: LocalAnswer = serde_json::from_value(json!({
        "status":"answered","answer":"12 B","summary":{"private":"unused"}
    }))
    .unwrap();
    assert_eq!(
        serde_json::to_value(result).unwrap(),
        json!({"status":"answered","answer":"12 B"})
    );
}
