//! Only a sign-in, model catalog or explicitly submitted question uses the provider.
mod search;

pub(crate) use self::search::search_filters;
use self::search::{checked_search, search_input};
use crate::engine::Engine;
use crate::file_filters::Criteria;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::future::Future;
use std::process::Stdio;
use std::sync::Mutex;
use tauri::{AppHandle, Manager, State};
use tokio::io::AsyncReadExt;
use tokio::process::Command;
use tokio::task::AbortHandle;

#[derive(Default)]
pub struct AssistantTasks(Mutex<HashMap<String, AbortHandle>>);

impl AssistantTasks {
    pub fn cancel_all(&self) {
        for task in self.0.lock().unwrap().values() {
            task.abort();
        }
    }

    // Only assistant subprocesses have handles here. Dropping the engine future
    // terminates its child, never a scan, transfer, deletion or restore.
    async fn run(
        &self,
        id: String,
        work: impl Future<Output = Result<Value, String>> + Send + 'static,
    ) -> Result<Value, String> {
        let task = {
            let mut tasks = self.0.lock().map_err(|_| "busy")?;
            if tasks.contains_key(&id) {
                return Err("busy".into());
            }
            let task = tokio::spawn(work);
            tasks.insert(id.clone(), task.abort_handle());
            task
        };
        let result = task.await;
        self.0.lock().map_err(|_| "busy")?.remove(&id);
        result.unwrap_or_else(|_| Err("cancelled".into()))
    }

    fn cancel(&self, id: &str) {
        if let Ok(tasks) = self.0.lock() {
            if let Some(task) = tasks.get(id) {
                task.abort();
            }
        }
    }

    // Keep the private dispatch receipt outside the abortable child. A
    // cancelled local lookup or preview has no receipt and incurs no call.
    async fn question(
        &self,
        id: String,
        mut command: Command,
        step: &'static str,
        provider: &'static str,
        billing: &'static str,
        input: Value,
    ) -> Result<Value, String> {
        let (sender, pipe) = std::sync::mpsc::channel();
        let response = self
            .run(id, async move {
                let args = [
                    "assistant",
                    step,
                    "--provider",
                    provider,
                    "--billing",
                    billing,
                    "--confirm",
                ];
                command
                    .env("MOBILE_OPTIMIZER_DISPATCH_PIPE", "1")
                    .stderr(Stdio::piped());
                let mut child = Engine::spawn_with_input(command, &args, &input).await?;
                if let Some(stderr) = child.stderr.take() {
                    let _ = sender.send(stderr);
                }
                let output = child
                    .wait_with_output()
                    .await
                    .map_err(|_| "engine_failed")?;
                let data = crate::engine::decode(&args, output)?;
                if step == "explain" && data.get("proposal").is_some() {
                    return Err("clarify".into());
                }
                checked(data)
            })
            .await;
        if matches!(&response, Err(e) if e == "cancelled") {
            if let Ok(stderr) = pipe.try_recv() {
                let mut bytes = vec![];
                if stderr.take(16_384).read_to_end(&mut bytes).await.is_ok() {
                    if let Ok(receipt) = serde_json::from_slice::<Dispatch>(&bytes) {
                        return Ok(json!({
                            "status":"cancelled", "provider":provider, "billing":billing,
                            "budget":receipt.budget, "requested_model":receipt.requested_model,
                            "shared":receipt.shared
                        }));
                    }
                }
            }
        }
        response
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Dispatch {
    budget: Budget,
    requested_model: String,
    shared: Value,
}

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
    phone_name: Option<String>,
    phone_model: Option<String>,
    total_bytes: Option<u64>,
    free_bytes: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    measured_at: Option<String>,
    #[serde(default)]
    historical: bool,
    files: Option<FileTotals>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Budget {
    token_limit: u32,
    tokens: u64,
    calls: u32,
    wait_ms: u32,
    consultations: u32,
    correcting: bool,
    corrected: bool,
}

#[derive(Deserialize)]
#[serde(tag = "action", rename_all = "lowercase", deny_unknown_fields)]
pub enum Request {
    Connect,
    Models,
    Candidate {
        serial: String,
        question: String,
        candidate: String,
    },
    Explain {
        model: Option<String>,
        consent: Option<String>,
        token_limit: Option<u32>,
        budget: Option<Budget>,
        question: String,
        report: Measurement,
    },
    Propose {
        online: bool,
        model: Option<String>,
        consent: Option<String>,
        token_limit: Option<u32>,
        budget: Option<Budget>,
        question: String,
        report: Measurement,
        criteria: Option<Criteria>,
        selection_count: u64,
        visible_count: Option<u64>,
        same_set: Option<bool>,
        previous_question: Option<String>,
        interpretation: Option<Interpretation>,
        verified_filters: Option<VerifiedFilters>,
    },
}

// Only re-submit public filters to the offline engine. It independently
// checks the binding against the original question, phone and customer.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct VerifiedFilters {
    #[serde(deserialize_with = "search_filters")]
    criteria: serde_json::Map<String, Value>,
    binding: String,
}

// A meaning choice is never a draft. The local engine rechecks the
// original words, context and review digest before issuing a proposal.
#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Interpretation {
    action: FilterAction,
    #[serde(deserialize_with = "search_filters")]
    criteria: serde_json::Map<String, Value>,
    review: String,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
enum FilterAction {
    Show,
    Select,
    Narrow,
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
enum Scope {
    Visible,
    Marked,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
enum DeleteCategory {
    Screenshot,
}

#[derive(Serialize, Deserialize)]
#[serde(tag = "action", rename_all = "lowercase", deny_unknown_fields)]
enum Proposal {
    Total {
        criteria: Criteria,
    },
    Measure {
        scope: Scope,
    },
    Navigate {
        view: View,
    },
    Show {
        criteria: Criteria,
    },
    Select {
        criteria: Criteria,
        #[serde(skip_serializing_if = "Option::is_none")]
        within_results: Option<bool>,
    },
    Add {
        criteria: Criteria,
        #[serde(skip_serializing_if = "Option::is_none")]
        within_results: Option<bool>,
    },
    Narrow {
        criteria: Criteria,
        #[serde(skip_serializing_if = "Option::is_none")]
        within_results: Option<bool>,
    },
    Prepare {
        operation: Operation,
        #[serde(skip_serializing_if = "Option::is_none")]
        destination_alias: Option<String>,
        #[serde(skip_serializing_if = "Option::is_none")]
        destination_kind: Option<crate::destinations::Kind>,
        #[serde(skip_serializing_if = "Option::is_none")]
        scope: Option<Scope>,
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
    if ["command", "confirm", "approval", "plan"]
        .iter()
        .any(|key| data.get(*key).is_some())
    {
        return Err("clarify".into());
    }
    if data.get("investigation").is_some()
        && (data.get("shared").is_some()
            || data.get("proposal").is_some()
            || data["budget"]["calls"] != 0
            || (data["status"] != "investigated" && data["limit_reason"] != "consultations"))
    {
        return Err("clarify".into());
    }
    if let Some(value) = data.get("editable_filters") {
        search_filters(value.clone()).map_err(|_| "clarify")?;
        if data.get("proposal").is_some() || data.get("verified_filters").is_some() {
            return Err("clarify".into());
        }
    }
    if data["status"] == "filters" || data.get("verified_filters").is_some() {
        let filters: VerifiedFilters =
            serde_json::from_value(data["verified_filters"].clone()).map_err(|_| "clarify")?;
        if data["status"] != "filters"
            || data["shared"].as_object().is_none_or(|map| map.len() != 1)
            || !data["shared"]["question"].is_string()
            || filters.binding.len() != 64
            || !filters.binding.bytes().all(|c| c.is_ascii_hexdigit())
            || data.as_object().is_none_or(|map| {
                map.keys().any(|key| {
                    !matches!(
                        key.as_str(),
                        "status"
                            | "provider"
                            | "billing"
                            | "shared"
                            | "recipient"
                            | "model"
                            | "requested_model"
                            | "usage"
                            | "estimated_cost_usd"
                            | "budget"
                            | "verified_filters"
                    )
                })
            })
        {
            return Err("clarify".into());
        }
    }
    if let Some(value) = data.get("interpretation") {
        let reading: Interpretation =
            serde_json::from_value(value.clone()).map_err(|_| "clarify")?;
        if data["status"] != "clarify"
            || data["reason"] != "unverified_meaning"
            || data.get("choices").is_some()
            || data.get("previous_question").is_some()
            || reading.review.len() != 64
            || !reading.review.bytes().all(|c| c.is_ascii_hexdigit())
        {
            return Err("clarify".into());
        }
    }
    if data["status"] == "proposed" {
        let proposal: Proposal =
            serde_json::from_value(data["proposal"].take()).map_err(|_| "clarify")?;
        // A provider-assisted search may edit filters only. The local parser
        // is the only source of drafts, navigation and selection references.
        if data.get("shared").is_some()
            && !matches!(
                proposal,
                Proposal::Show { .. }
                    | Proposal::Select {
                        within_results: None,
                        ..
                    }
                    | Proposal::Narrow {
                        within_results: None,
                        ..
                    }
            )
        {
            return Err("clarify".into());
        }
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
pub fn cancel_login(tasks: State<'_, AssistantTasks>) {
    tasks.cancel("login");
}

#[tauri::command]
pub fn cancel_assistant(tasks: State<'_, AssistantTasks>, request_id: String) {
    tasks.cancel(&format!("question-{request_id}"));
}

#[tauri::command]
pub async fn assistant_request(
    app: AppHandle,
    tasks: State<'_, AssistantTasks>,
    request_id: Option<String>,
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
    let question_id = format!("question-{}", request_id.unwrap_or_default());
    match request {
        Request::Candidate {
            serial,
            question,
            candidate,
        } => {
            let input = search_input(&question, &candidate)?;
            tasks
                .run(question_id, async move {
                    let result = app
                        .state::<Engine>()
                        .run_input(
                            &[&format!("--serial={serial}"), "assistant", "propose"],
                            &input,
                        )
                        .await?;
                    checked_search(result, &serial, &input)
                })
                .await
        }
        Request::Connect => {
            tasks
                .run("login".into(), async move {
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
                })
                .await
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
            consent,
            token_limit,
            budget,
            question,
            report,
            criteria,
            selection_count,
            visible_count,
            same_set,
            previous_question,
            interpretation,
            verified_filters,
        } => {
            let mut input = json!({
                "question": question, "selection_count": selection_count,
                "visible_count": visible_count, "same_set": same_set,
                "previous_question": previous_question,
                "token_limit": token_limit, "budget":budget,
                "report": {"serial": report.serial, "historical": report.historical},
            });
            if let Some(criteria) = criteria {
                input["criteria"] = json!(criteria);
            }
            if let Some(filters) = verified_filters {
                if online || interpretation.is_some() || consent.is_some() {
                    return Err("invalid".into());
                }
                input["verified_filters"] = json!(filters);
            }
            if let Some(reading) = interpretation {
                if online || previous_question.is_some() {
                    return Err("invalid".into());
                }
                input["interpretation"] = json!(reading);
            }
            if online {
                if report.total_bytes.is_none() || report.free_bytes.is_none() {
                    return Err("invalid".into());
                }
                input["api_key"] = json!(key);
                input["model"] = json!(model);
                input["consent"] = json!(consent);
                input["report"] = json!(report);
                if input["report"]["files"].is_null() {
                    input["report"]["files"] = json!({});
                }
                return tasks
                    .question(
                        question_id,
                        app.state::<Engine>().command(),
                        "propose",
                        name,
                        mode,
                        input,
                    )
                    .await;
            }
            tasks
                .run(question_id, async move {
                    checked(
                        app.state::<Engine>()
                            .run_input(&["assistant", "propose"], &input)
                            .await?,
                    )
                })
                .await
        }
        Request::Explain {
            model,
            consent,
            token_limit,
            budget,
            question,
            report,
        } => {
            if report.total_bytes.is_none() || report.free_bytes.is_none() {
                return Err("invalid".into());
            }
            let mut input = json!({
                "question":question,"api_key":key,"report":report,"model":model,"consent":consent,
                "token_limit": token_limit, "budget":budget
            });
            if input["report"]["files"].is_null() {
                input["report"]["files"] = json!({});
            }
            tasks
                .question(
                    question_id,
                    app.state::<Engine>().command(),
                    "explain",
                    name,
                    mode,
                    input,
                )
                .await
        }
    }
}

#[test]
fn providers_cannot_prepare_or_approve_operations() {
    for provider in ["codex", "claude"] {
        let draft = json!({
            "provider":provider, "status":"proposed", "shared":{"question":"Show videos"},
            "proposal":{"action":"prepare","operation":"delete","scope":"marked"}
        });
        assert!(checked(draft.clone()).is_err());
        assert!(checked(json!({
            "status":"proposed", "shared":{"question":"Show videos"},
            "proposal":{"action":"uninstall","package":"org.example"}
        }))
        .is_err());
        let mut local = draft;
        local.as_object_mut().unwrap().remove("shared");
        assert!(checked(local).is_ok());
        assert!(
            checked(json!({"provider":provider, "status":"answered", "command":"adb"})).is_err()
        );
        assert!(
            checked(json!({"provider":provider, "status":"answered", "confirm":true})).is_err()
        );
    }
}

#[test]
fn investigations_cannot_come_from_model_replies() {
    let mut result = json!({
        "status":"investigated", "budget":{"calls":0},
        "investigation":{"kind":"slowness", "checks":{}}
    });
    assert!(checked(result.clone()).is_ok());
    result["shared"] = json!({"question":"My phone is slow"});
    assert!(checked(result).is_err());
}

#[test]
fn typed_proposals_from_local_engine() {
    let root =
        std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
    let engine = Engine::new(root);
    tauri::async_runtime::block_on(async {
        let args = ["assistant", "propose"];
        let total = checked(
            engine
                .run_input(&args, &json!({"question":"Quanto occupa WhatsApp?"}))
                .await
                .unwrap(),
        )
        .unwrap();
        assert_eq!(total["proposal"]["action"], "total");
        assert_eq!(total["proposal"]["criteria"]["source"], "whatsapp");
        let draft = checked(
            engine
                .run_input(
                    &args,
                    &json!({"question":"Spostami le foto del 2024 sulla nas"}),
                )
                .await
                .unwrap(),
        )
        .unwrap();
        assert_eq!(draft["proposal"]["destination_alias"], "nas");
        assert_eq!(draft["proposal"]["destination_kind"], "network");
        assert_eq!(draft["proposal"]["criteria"]["date_to"], "2024-12-31");
        assert!(draft["proposal"].get("confirm").is_none());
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
        assert_eq!(criteria["category"], "photo");
        assert_eq!(criteria["date_from"], "2024-06-01");
        let ranked = checked(
            engine
                .run_input(&args, &json!({"question":"mostrami i 5 video più grandi"}))
                .await
                .unwrap(),
        )
        .unwrap();
        assert_eq!(ranked["proposal"]["criteria"]["largest"], 5);
        for (question, action) in [("Fra questi solo WhatsApp", "narrow"), ("Add these", "add")] {
            let result = checked(
                engine
                    .run_input(
                        &args,
                        &json!({"question":question, "criteria": ranked["proposal"]["criteria"]}),
                    )
                    .await
                    .unwrap(),
            )
            .unwrap();
            assert_eq!(result["proposal"]["action"], action);
            assert_eq!(result["proposal"]["within_results"], true);
            assert_eq!(result["proposal"]["criteria"]["largest"], 5);
        }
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
        let pdf = checked(
            engine
                .run_input(
                    &args,
                    &json!({"question":"ci sono dei pdf?", "criteria": latest["proposal"]["criteria"]}),
                )
                .await
                .unwrap(),
        )
        .unwrap();
        let format = &pdf["proposal"]["criteria"];
        assert_eq!(format["extensions"], json!(["pdf"]));
        assert!(format["category"].is_null() && format.get("latest").is_none());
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
fn disclosure_is_rechecked_before_credentials_or_network() {
    let root =
        std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
    let engine = Engine::new(root);
    tauri::async_runtime::block_on(async {
        let mut payload = json!({
            "question":"How much space for example@invalid.test on Workshop?",
            "report":{"serial":"FAKE","phone_name":"Workshop","total_bytes":100,"free_bytes":50},
        });
        for provider in ["codex", "claude"] {
            let args = [
                "assistant",
                "propose",
                "--provider",
                provider,
                "--billing",
                "api",
                "--confirm",
            ];
            let preview = checked(engine.run_input(&args, &payload).await.unwrap()).unwrap();
            assert_eq!(preview["status"], "preview");
            assert_eq!(preview["provider"], provider);
            assert_eq!(
                preview["shared"]["question"],
                "How much space for [local-1] on [phone]?"
            );
            assert_ne!(preview["disclosure_id"], payload["consent"]);
            payload["consent"] = preview["disclosure_id"].clone();
        }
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

#[test]
fn stopping_a_dispatched_request_preserves_only_the_receipt() {
    let root =
        std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
    let home = std::env::temp_dir().join(format!("optimizer-stop-{}", std::process::id()));
    std::fs::create_dir(&home).unwrap();
    let ready = home.join("waiting");
    let mut command = Command::new("python3");
    command
        .current_dir(root.join("scripts"))
        .kill_on_drop(true)
        .env("MOBILE_OPTIMIZER_HOME", &home)
        .args([
            "-E",
            "-S",
            "-B",
            "-c",
            r#"
import os, pathlib, time
from mobopt.assistant import codex
from mobopt.cli import main
def hold(*args, **kwargs):
    pathlib.Path(os.environ["MOBILE_OPTIMIZER_HOME"], "waiting").touch()
    time.sleep(20)
codex.request = hold
main()
"#,
            "--json",
        ]);
    tauri::async_runtime::block_on(async {
        let tasks = AssistantTasks::default();
        let mut pending = Box::pin(tasks.question(
            "old".into(),
            command,
            "explain",
            "codex",
            "api",
            json!({
                "question":"How much space is free?", "api_key":"fake-key",
                "report":{"serial":"FAKE123", "total_bytes":100, "free_bytes":50}
            }),
        ));
        for _ in 0..100 {
            if ready.exists() {
                break;
            }
            assert!(
                tokio::time::timeout(std::time::Duration::from_millis(20), &mut pending)
                    .await
                    .is_err()
            );
        }
        assert!(ready.is_file());
        tasks.cancel("old");
        let receipt = pending.await.unwrap();
        assert_eq!(receipt["status"], "cancelled");
        assert_eq!(receipt["budget"]["calls"], 1);
        assert!(receipt["budget"]["tokens"].as_u64().unwrap() > 0);
        assert_eq!(receipt["shared"]["free_bytes"], 50);
        assert!(receipt["usage"].is_null() && receipt["answer"].is_null());
        assert!(!receipt.to_string().contains("fake-key"));
        assert!(!receipt.to_string().contains("FAKE123"));
    });
    std::fs::remove_dir_all(&home).unwrap();
}

#[test]
fn stopping_a_question_leaves_sign_in_and_newer_requests_alone() {
    tauri::async_runtime::block_on(async {
        let tasks = AssistantTasks::default();
        let other = tokio::spawn(std::future::pending::<()>());
        let login = tokio::spawn(std::future::pending::<()>());
        {
            let mut handles = tasks.0.lock().unwrap();
            handles.insert("login".into(), login.abort_handle());
            handles.insert("question-new".into(), other.abort_handle());
        }
        let old = tasks.run("question-old".into(), std::future::pending());
        let mut old = Box::pin(old);
        assert!(
            tokio::time::timeout(std::time::Duration::from_millis(5), &mut old)
                .await
                .is_err()
        );
        tasks.cancel("question-old");
        assert_eq!(old.await.unwrap_err(), "cancelled");
        assert!(!other.is_finished() && !login.is_finished());
        assert_eq!(tasks.0.lock().unwrap().len(), 2);
        login.abort();
        other.abort();
    });
}

#[test]
fn local_reference_choices_are_inert_until_resubmitted() {
    let root =
        std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
    let engine = Engine::new(root);
    tauri::async_runtime::block_on(async {
        let args = ["assistant", "propose"];
        let mut input = json!({
            "question":"cancella questi", "visible_count":5, "selection_count":2,
            "criteria":{"category":"video", "largest":5}
        });
        let result = checked(engine.run_input(&args, &input).await.unwrap()).unwrap();
        assert_eq!(result["status"], "clarify");
        assert!(result.get("proposal").is_none());
        input["previous_question"] = input["question"].clone();
        input["question"] = result["choices"][0]["reply"].clone();
        let reply = checked(engine.run_input(&args, &input).await.unwrap()).unwrap();
        assert_eq!(reply["proposal"]["scope"], "visible");
        assert_eq!(reply["proposal"]["action"], "prepare");
        assert_eq!(reply["proposal"]["criteria"]["largest"], 5);
        assert!(reply["proposal"].get("confirm").is_none());
    });
}

#[test]
fn meaning_review_never_carries_remote_controls_or_a_draft() {
    let mut result = json!({
        "status":"clarify","reason":"unverified_meaning",
        "shared":{"question":"Show my five largest dreamreel files"},
        "interpretation":{
            "action":"show", "criteria":{"category":"video", "largest":5}, "review":"a".repeat(64)
        }
    });
    assert!(checked(result.clone()).is_ok());
    result["interpretation"]["action"] = json!("prepare");
    assert!(checked(result.clone()).is_err());
    result["interpretation"]["action"] = json!("show");
    result["interpretation"]["criteria"]["command"] = json!("upload");
    assert!(checked(result.clone()).is_err());
    result["interpretation"]["criteria"] = json!({"category":"video"});
    result["choices"] = json!([{"label":"show", "reply":"delete all"}]);
    assert!(checked(result).is_err());
}

#[test]
fn assisted_transfer_only_allows_bound_filters() {
    let result = json!({
        "status":"filters", "shared":{"question":"the two heaviest videos"},
        "verified_filters":{"criteria":{"category":"video","largest":2},"binding":"a".repeat(64)}
    });
    assert!(checked(result.clone()).is_ok());
    for key in ["operation", "destination", "proposal", "scope", "confirm"] {
        let mut extra = result.clone();
        extra[key] = json!("anything");
        assert!(checked(extra).is_err());
        let mut nested = result.clone();
        nested["verified_filters"][key] = json!("anything");
        assert!(checked(nested).is_err());
        let mut filters = result.clone();
        filters["verified_filters"]["criteria"][key] = json!("anything");
        assert!(checked(filters).is_err());
    }
    let mut changed = result.clone();
    changed["verified_filters"]["binding"] = json!("yes");
    assert!(checked(changed).is_err());
    let mut draft = result;
    draft["status"] = json!("proposed");
    draft["proposal"] = json!({"action":"prepare","operation":"copy","scope":"marked"});
    assert!(checked(draft).is_err());
}
