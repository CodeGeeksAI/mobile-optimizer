//! Only a separate save confirms a review. The engine verifies the active scope.
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use tauri::State;

#[derive(Deserialize, Serialize)]
#[serde(tag = "action", rename_all = "lowercase", deny_unknown_fields)]
pub enum Request {
    List {},
    Review {
        id: Option<String>,
        pattern: String,
        meaning: Option<String>,
    },
    Save {
        id: Option<String>,
        pattern: String,
        meaning: Option<String>,
        review: String,
    },
    Enable {
        id: String,
    },
    Disable {
        id: String,
    },
    Forget {
        id: String,
    },
}

#[tauri::command]
pub async fn assistant_phrases(
    engine: State<'_, Engine>,
    serial: String,
    request: Request,
    professional: Option<bool>,
) -> Result<Value, String> {
    let phone = format!("--serial={serial}");
    let mut args = vec![phone.as_str(), "assistant", "phrases"];
    if !matches!(request, Request::List {} | Request::Review { .. }) {
        args.push("--confirm");
    }
    let mut payload = json!(request);
    if professional == Some(true) {
        payload["scope"] = json!("professional");
    }
    engine.run_input(&args, &payload).await
}

#[test]
fn no_unreviewed_save_or_file_authority() {
    for data in [
        json!({"action":"list", "scope":"professional"}),
        json!({"action":"save", "pattern":"heavy rotation", "meaning":"show videos"}),
        json!({"action":"review", "pattern":"heavy rotation", "meaning":"show videos", "confirm":true}),
        json!({"action":"enable", "id":"a", "plan":"some plan"}),
    ] {
        assert!(serde_json::from_value::<Request>(data).is_err());
    }
}
