//! Only a sign-in, model catalog or explicitly submitted question uses the provider.
use crate::engine::Engine;
use crate::file_filters::Criteria;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::sync::Mutex;
use tauri::{AppHandle, Manager, State};
use tokio::task::AbortHandle;

#[derive(Default)]
pub struct Login(Mutex<Option<AbortHandle>>);

#[derive(Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Provider {
    Codex,
    Claude,
}

#[derive(Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Billing {
    Plan,
    Api,
}

#[derive(Serialize, Deserialize)]
struct Category {
    name: String,
    count: u64,
    bytes: u64,
}

#[derive(Serialize, Deserialize)]
struct FileTotals {
    status: String,
    categories: Vec<Category>,
}

#[derive(Serialize, Deserialize)]
pub struct Measurement {
    serial: String, // Local check against accidental inclusion in the question.
    total_bytes: u64,
    free_bytes: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    measured_at: Option<String>,
    #[serde(default)]
    historical: bool,
    files: Option<FileTotals>,
}

#[derive(Deserialize)]
#[serde(tag = "action", rename_all = "lowercase")]
pub enum Request {
    Connect,
    Models,
    Explain {
        model: Option<String>,
        question: String,
        report: Measurement,
    },
    Propose {
        online: bool,
        model: Option<String>,
        question: String,
        report: Measurement,
        criteria: Option<Criteria>,
        selection_count: u64,
    },
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
enum View {
    Overview,
    Storage,
    Files,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
enum Operation {
    Copy,
    Move,
    Delete,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
enum DeleteCategory {
    Screenshot,
}

#[derive(Serialize, Deserialize)]
#[serde(tag = "action", rename_all = "lowercase", deny_unknown_fields)]
enum Proposal {
    Navigate {
        view: View,
    },
    Show {
        criteria: Criteria,
    },
    Select {
        criteria: Criteria,
    },
    Narrow {
        criteria: Criteria,
    },
    Prepare {
        operation: Operation,
        #[serde(skip_serializing_if = "Option::is_none")]
        delete_category: Option<DeleteCategory>,
        #[serde(skip_serializing_if = "Option::is_none")]
        target_bytes: Option<u64>,
        #[serde(skip_serializing_if = "Option::is_none")]
        criteria: Option<Criteria>,
    },
    Undo {},
    Explain {},
}

fn checked(mut data: Value) -> Result<Value, String> {
    if data["status"] == "proposed" {
        let proposal: Proposal =
            serde_json::from_value(data["proposal"].take()).map_err(|_| "clarify")?;
        data["proposal"] = serde_json::to_value(proposal).map_err(|_| "clarify")?;
    } else if data.get("proposal").is_some() {
        return Err("clarify".into());
    }
    Ok(data)
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum TransferMode {
    Copy,
    Move,
}

#[tauri::command]
pub async fn estimate_goal(
    engine: State<'_, Engine>,
    operation: TransferMode,
    target_bytes: u64,
    selected_bytes: u64,
) -> Result<Value, String> {
    let payload = json!({
        "target_bytes": target_bytes,
        "selected_bytes": selected_bytes,
        "operation": operation,
    });
    engine.run_input(&["assistant", "estimate"], &payload).await
}

#[tauri::command]
pub async fn codex_status(engine: State<'_, Engine>) -> Result<Value, String> {
    engine
        .run(&[
            "assistant",
            "status",
            "--provider",
            "codex",
            "--billing",
            "plan",
        ])
        .await
}

#[tauri::command]
pub fn cancel_login(login: State<'_, Login>) {
    if let Ok(guard) = login.0.lock() {
        if let Some(task) = guard.as_ref() {
            task.abort();
        }
    }
}

#[tauri::command]
pub async fn assistant_request(
    app: AppHandle,
    login: State<'_, Login>,
    provider: Provider,
    billing: Billing,
    api_key: Option<String>,
    request: Request,
) -> Result<Value, String> {
    let name = match provider {
        Provider::Codex => "codex",
        Provider::Claude => "claude",
    };
    let (mode, key) = match billing {
        Billing::Plan => ("plan", None),
        Billing::Api => ("api", api_key),
    };
    match request {
        Request::Connect => {
            let task = {
                let mut guard = login.0.lock().map_err(|_| "busy")?;
                if guard.is_some() {
                    return Err("busy".into());
                }
                let task = tokio::spawn(async move {
                    app.state::<Engine>()
                        .run_input(
                            &[
                                "assistant",
                                "connect",
                                "--provider",
                                name,
                                "--billing",
                                mode,
                            ],
                            &json!({"api_key":key}),
                        )
                        .await
                });
                *guard = Some(task.abort_handle());
                task
            };
            let result = task.await;
            *login.0.lock().map_err(|_| "busy")? = None;
            result.unwrap_or_else(|_| Err("cancelled".into()))
        }
        Request::Models => {
            app.state::<Engine>()
                .run_input(
                    &["assistant", "models", "--provider", name, "--billing", mode],
                    &json!({"api_key":key}),
                )
                .await
        }
        Request::Propose {
            online,
            model,
            question,
            report,
            criteria,
            selection_count,
        } => {
            let mut args = vec!["assistant", "propose"];
            let mut input = json!({"question": question, "selection_count": selection_count});
            if let Some(criteria) = criteria {
                input["criteria"] = json!(criteria);
            }
            if online {
                args.extend(["--provider", name, "--billing", mode, "--confirm"]);
                input["api_key"] = json!(key);
                input["model"] = json!(model);
                input["report"] = json!(report);
                if input["report"]["files"].is_null() {
                    input["report"]["files"] = json!({});
                }
            }
            checked(app.state::<Engine>().run_input(&args, &input).await?)
        }
        Request::Explain {
            model,
            question,
            report,
        } => {
            let mut input =
                json!({"question":question,"api_key":key,"report":report,"model":model});
            if input["report"]["files"].is_null() {
                input["report"]["files"] = json!({});
            }
            app.state::<Engine>()
                .run_input(
                    &[
                        "assistant",
                        "explain",
                        "--provider",
                        name,
                        "--billing",
                        mode,
                        "--confirm",
                    ],
                    &input,
                )
                .await
        }
    }
}

#[test]
fn typed_proposals_from_local_engine() {
    let root =
        std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
    let engine = Engine::new(root);
    tauri::async_runtime::block_on(async {
        let args = ["assistant", "propose"];
        let goal = checked(
            engine
                .run_input(
                    &args,
                    &json!({"question":"Libera 20 GB senza toccare foto o video dal 2024 in poi"}),
                )
                .await
                .unwrap(),
        )
        .unwrap();
        let target = &goal["proposal"]["target_bytes"];
        assert_eq!(target, 20_u64 << 30);
        assert_eq!(goal["proposal"]["criteria"]["date_to"], "2023-12-31");
        let estimate = engine
            .run_input(
                &["assistant", "estimate"],
                &json!({"target_bytes":target,"selected_bytes":15_u64 << 29,"operation":"move"}),
            )
            .await
            .unwrap();
        assert_eq!(estimate["shortfall_bytes"], 25_u64 << 29);
        let selection = checked(
            engine
                .run_input(
                    &args,
                    &json!({
                        "question":"Seleziona tutte le foto dell’estate 2024"
                    }),
                )
                .await
                .unwrap(),
        )
        .unwrap();
        let criteria = &selection["proposal"]["criteria"];
        assert_eq!(criteria["category"], "image");
        assert_eq!(criteria["date_from"], "2024-06-01");
        let ranked = checked(
            engine
                .run_input(&args, &json!({"question":"mostrami i 5 video più grandi"}))
                .await
                .unwrap(),
        )
        .unwrap();
        assert_eq!(ranked["proposal"]["criteria"]["largest"], 5);
        let latest = checked(
            engine
                .run_input(
                    &args,
                    &json!({"question":"mostrami le ultime 5 foto", "criteria": ranked["proposal"]["criteria"]}),
                )
                .await
                .unwrap(),
        )
        .unwrap();
        assert_eq!(latest["proposal"]["criteria"]["latest"], 5);
        assert!(latest["proposal"]["criteria"].get("largest").is_none());
        let mut narrowed = checked(
            engine
                .run_input(
                    &args,
                    &json!({
                        "question":"Exclude July", "criteria":criteria, "selection_count":3
                    }),
                )
                .await
                .unwrap(),
        )
        .unwrap();
        assert_eq!(narrowed["proposal"]["action"], "narrow");
        assert_eq!(narrowed["proposal"]["criteria"]["exclude_month"], 7);
        narrowed["proposal"]["confirm"] = json!(true);
        assert!(checked(narrowed).is_err());
        assert!(checked(json!({"status":"proposed","proposal":{"action":"delete"}})).is_err());
    });
}

#[test]
fn strips_inventory_before_piping_to_the_engine() {
    let report: Measurement = serde_json::from_value(json!({
        "serial": "FAKE", "total_bytes": 100, "free_bytes": 15,
        "files": {"status":"partial","categories":[],"largest":[{"path":"private.jpg"}]},
        "root": "/sdcard"
    }))
    .unwrap();
    let data = serde_json::to_string(&report).unwrap();
    assert!(!data.contains("private") && !data.contains("sdcard"));
}
