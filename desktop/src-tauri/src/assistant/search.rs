//! Public filter suggestions and measured searches. No operation authority.
use super::checked;
#[cfg(test)]
use crate::engine::Engine;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

// Keep the raw candidate string until strict decoding. Deserializing it
// through Value first would silently collapse duplicate fields.
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct SearchRequest {
    version: u8,
    kind: String,
    action: String,
    scope: String,
    #[serde(deserialize_with = "search_filters")]
    criteria: serde_json::Map<String, Value>,
}

// Keep the engine responsible for category, date and cross-field semantics.
// Reject duplicate and private fields before converting the candidate to JSON.
pub(crate) fn search_filters<'de, D: serde::Deserializer<'de>>(
    input: D,
) -> Result<serde_json::Map<String, Value>, D::Error> {
    use serde::de::{Error, MapAccess, Visitor};
    struct Filters;
    impl<'de> Visitor<'de> for Filters {
        type Value = serde_json::Map<String, Value>;

        fn expecting(&self, out: &mut std::fmt::Formatter) -> std::fmt::Result {
            out.write_str("public search criteria")
        }
        fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Self::Value, A::Error> {
            let mut fields = serde_json::Map::new();
            while let Some((key, value)) = map.next_entry::<String, Value>()? {
                let allowed = match key.as_str() {
                    "source" | "category" | "date_basis" | "date_from" | "date_to" => {
                        value.as_str().is_some_and(|s| {
                            !s.is_empty()
                                && s.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'-')
                        })
                    }
                    "largest" | "latest" | "exclude_year" => {
                        matches!(value.as_u64(), Some(1..=9999))
                    }
                    "exclude_month" => matches!(value.as_u64(), Some(1..=12)),
                    "min_bytes" | "max_bytes" => {
                        matches!(value.as_u64(), Some(0..=9_007_199_254_740_991))
                    }
                    "extensions" => value.as_array().is_some_and(|a| {
                        (1..=32).contains(&a.len()) && a.iter().all(Value::is_string)
                    }),
                    _ => false,
                };
                if !allowed || fields.insert(key, value).is_some() {
                    return Err(A::Error::custom("invalid or duplicate search criterion"));
                }
            }
            if fields.is_empty()
                || (fields.contains_key("largest") && fields.contains_key("latest"))
            {
                return Err(A::Error::custom("empty search or incompatible ranking"));
            }
            Ok(fields)
        }
    }
    input.deserialize_map(Filters)
}

pub(super) fn search_input(question: &str, raw: &str) -> Result<Value, String> {
    if raw.len() > 16384 || question.trim().is_empty() || question.chars().count() > 1600 {
        return Err("invalid".into());
    }
    let search: SearchRequest = serde_json::from_str(raw).map_err(|_| "invalid")?;
    if search.version != 1
        || search.kind != "request"
        || search.action != "show"
        || search.scope != "library"
    {
        return Err("invalid".into());
    }
    Ok(json!({"question": question, "candidate": search}))
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct MeasuredFile {
    id: String,
    size: u64,
    modified: u64,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Evidence {
    serial: String,
    measured_at: String,
    coverage: String,
    gap_count: u64,
    count: usize,
    bytes: u64,
    uncertain: u64,
    files: Vec<MeasuredFile>,
}

pub(super) fn checked_search(data: Value, serial: &str, input: &Value) -> Result<Value, String> {
    let result = checked(data)?;
    let allowed = [
        "version",
        "status",
        "reason",
        "host_usage",
        "interpretation",
        "provider",
        "billing",
        "budget",
        "proposal",
        "evidence",
    ];
    if result
        .as_object()
        .ok_or("invalid")?
        .keys()
        .any(|key| !allowed.contains(&key.as_str()))
        || result["version"] != 1
        || result.get("host_usage") != Some(&Value::Null)
        || !result["provider"].is_null()
        || !result["billing"].is_null()
        || (result.get("budget").is_some() && result["budget"]["calls"] != 0)
    {
        return Err("invalid".into());
    }
    if result["status"] != "proposed" {
        if result.get("evidence").is_some()
            || result.get("interpretation").is_some_and(|meaning| {
                meaning["action"] != "show" || meaning["criteria"] != input["candidate"]["criteria"]
            })
            || !matches!(
                (result["status"].as_str(), result["reason"].as_str()),
                (Some("invalid"), Some("invalid_candidate"))
                    | (Some("clarify"), Some("unverified_meaning" | "result_limit"))
                    | (Some("redirect"), Some("unsupported" | "device_unavailable"))
            )
        {
            return Err("invalid".into());
        }
        return Ok(result);
    }
    let evidence: Evidence =
        serde_json::from_value(result["evidence"].clone()).map_err(|_| "invalid")?;
    let criteria = &result["proposal"]["criteria"];
    let supplied = input["candidate"]["criteria"]
        .as_object()
        .ok_or("invalid")?;
    let limit = criteria["largest"]
        .as_u64()
        .or_else(|| criteria["latest"].as_u64())
        .unwrap_or(50_000);
    // Compare every effective constraint in both directions. The engine
    // normalizes suffix spelling and expands omitted fields to defaults.
    let mut expected = json!({"category":null, "source":null, "date_from":null,
        "date_to":null, "date_basis":"auto",
        "name":"", "exact_name":false, "min_bytes":null, "max_bytes":null});
    for (field, value) in supplied {
        if field == "extensions" {
            let mut suffixes = vec![];
            for s in value.as_array().ok_or("invalid")? {
                let text = s.as_str().ok_or("invalid")?;
                let clean = text.strip_prefix('.').unwrap_or(text).to_lowercase();
                if !suffixes.contains(&clean) {
                    suffixes.push(clean);
                }
            }
            expected[field] = json!(suffixes);
        } else {
            expected[field] = value.clone();
        }
    }
    if result["reason"] != "ready"
        || result["budget"]["calls"] != 0
        || result["proposal"]["action"] != "show"
        || *criteria != expected
        || evidence.serial != serial
        || !matches!(evidence.coverage.as_str(), "partial" | "complete")
        || evidence.count != evidence.files.len()
        || evidence.count as u64 > limit
        || evidence
            .files
            .iter()
            .try_fold(0_u64, |sum, file| sum.checked_add(file.size))
            != Some(evidence.bytes)
    {
        return Err("invalid".into());
    }
    Ok(result)
}

#[test]
fn ranking_candidate_rejects_untrusted_fields_before_dispatch() {
    let candidate = r#"{"version":1,"kind":"request","action":"show","scope":"library","criteria":{"category":"video","largest":5}}"#;
    for invalid in [
        candidate.replace("1,", "2,"),
        candidate.replace("show", "prepare"),
        candidate.replace("library", "marked"),
        candidate.replace("5", "5.0"),
        candidate.replace("5", "true"),
        candidate.replace("5", "4,\"largest\":5"),
        candidate.replace("5", "5,\"confirm\":true"),
        candidate.replace("5", "5,\"path\":\"/sdcard/\""),
    ] {
        assert!(search_input("Show the five largest videos", &invalid).is_err());
    }
}

#[test]
fn ranking_candidate_round_trips_the_shared_phone() {
    use std::{env, path::Path};
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/mobile-optimizer");
    let fixture = root.join("tests/fixtures/bridge");
    assert!(fixture.join("adb").is_file());
    let path = env::var_os("PATH").unwrap();
    let paths = env::join_paths(std::iter::once(fixture).chain(env::split_paths(&path))).unwrap();
    let engine = Engine::new(root);
    let for_phone = || {
        let mut command = engine.command();
        command
            .env("PATH", &paths)
            .env("FAKE_ADB_STATE", "pair")
            .env("FAKE_SCAN", "structured");
        command
    };
    let command = for_phone();
    let photos = search_input(
        "Mostrami le ultime 2 foto",
        r#"{"version":1,"kind":"request","action":"show","scope":"library","criteria":{"category":"photo","latest":2}}"#,
    ).unwrap();
    let measured = tauri::async_runtime::block_on(Engine::run_with_input(
        for_phone(),
        &["--serial=FAKE123", "assistant", "propose"],
        &photos,
    ))
    .unwrap();
    let recent = checked_search(measured, "FAKE123", &photos).unwrap();
    assert_eq!(recent["evidence"]["count"], 2);
    assert_eq!(recent["proposal"]["criteria"]["category"], "photo");
    let turn: Value = serde_json::from_str(include_str!(
        "../../../../plugins/mobile-optimizer/tests/fixtures/structured-requests/ranking.json"
    ))
    .unwrap();
    let input = search_input(
        turn["question"].as_str().unwrap(),
        &turn["candidate"].to_string(),
    )
    .unwrap();
    assert_eq!(input, turn);
    let result = tauri::async_runtime::block_on(Engine::run_with_input(
        command,
        &["--serial=FAKE123", "assistant", "propose"],
        &input,
    ))
    .unwrap();
    let mut checked = checked_search(result.clone(), "FAKE123", &input).unwrap();
    assert_eq!(checked["evidence"], result["evidence"]);
    assert_eq!(checked["proposal"]["criteria"]["largest"], 5);
    assert_eq!(checked["evidence"]["bytes"], 367);
    // Resolve the opaque IDs against an independent unfiltered inventory.
    let args = ["--serial=FAKE123", "files", "scan"];
    let output = for_phone().into_std().args(args).output().unwrap();
    let inventory = crate::engine::decode(&args, output).unwrap();
    let review: Value = serde_json::from_str(include_str!(
        "../../../../plugins/mobile-optimizer/tests/fixtures/structured-requests/review.json"
    ))
    .unwrap();
    let files = inventory["files"].as_array().unwrap();
    let ordered: Vec<_> = checked["evidence"]["files"]
        .as_array()
        .unwrap()
        .iter()
        .map(|row| &files.iter().find(|f| f["id"] == row["id"]).unwrap()["path"])
        .collect();
    assert_eq!(json!(ordered), review["largest"]["expected"]["files"]);
    assert_eq!(checked["evidence"]["coverage"], "partial");
    assert!(checked_search(result.clone(), "FAKE456", &input).is_err());
    checked["evidence"]["files"][0]["path"] = json!("/sdcard/");
    assert!(checked_search(checked, "FAKE123", &input).is_err());
    let mut changed = result.clone();
    changed["proposal"]["criteria"]["source"] = json!("camera");
    assert!(checked_search(changed, "FAKE123", &input).is_err());
    let mut shared = result;
    shared["shared"] = json!({"question":"Show videos"});
    assert!(checked_search(shared, "FAKE123", &input).is_err());
}
