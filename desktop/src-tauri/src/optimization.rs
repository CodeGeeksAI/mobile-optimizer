//! Only engine-defined optimizations. Confirmation consumes one engine review.
use crate::engine::Engine;
use crate::performance::Animations;
use serde::{Deserialize, Serialize};
use tauri::State;

#[derive(Clone, Copy, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum Action {
    TrimCaches,
    KillBackground,
    Compile,
    Animations,
    RestoreAnimations,
}

impl Action {
    pub(crate) fn argument(self) -> &'static str {
        match self {
            Self::TrimCaches => "trim-caches",
            Self::KillBackground => "kill-background",
            Self::Compile => "compile",
            Self::Animations => "animations",
            Self::RestoreAnimations => "restore-animations",
        }
    }
}

#[derive(PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Status {
    Preview,
    Complete,
    Partial,
    Refused,
    Uncertain,
}

#[derive(Deserialize, Serialize)]
struct Reading {
    animations: Option<Animations>,
    free_bytes: Option<u64>,
    measured_at: Option<String>,
    available_ram_bytes: Option<u64>,
    temperature_c: Option<f64>,
    cpu_percent: Option<f64>,
    cores: Option<u16>,
    sample_seconds: Option<u16>,
}

#[derive(Deserialize, Serialize)]
pub struct Optimization {
    record: Option<String>,
    scale: Option<Scale>,
    current: Option<Animations>,
    target: Option<Animations>,
    serial: String,
    action: Action,
    review: String,
    status: Status,
    estimate_bytes: Option<u64>,
    before: Option<Reading>,
    after: Option<Reading>,
    measured_change_bytes: Option<i64>,
}

pub(crate) fn decode(
    data: serde_json::Value,
    serial: &str,
    action: Action,
    review: Option<&str>,
) -> Result<Optimization, String> {
    let report: Optimization = serde_json::from_value(data).map_err(|_| "invalid_report")?;
    let animation = matches!(action, Action::Animations | Action::RestoreAnimations);
    if report.serial != serial
        || report.action != action
        || (report.status == Status::Partial && action != Action::Compile && !animation)
        || (animation && (report.current.is_none() || report.target.is_none()))
        || (action == Action::Animations) != report.scale.is_some()
        || (action == Action::RestoreAnimations) != report.record.is_some()
        || (action != Action::TrimCaches
            && [&report.before, &report.after]
                .into_iter()
                .flatten()
                .any(|sample| {
                    sample.measured_at.is_none()
                        || sample.sample_seconds != Some(2)
                        || animation && sample.animations.is_none()
                }))
        || report.review.len() != 64
        || !report.review.bytes().all(|c| c.is_ascii_hexdigit())
        || (report.status == Status::Preview) != review.is_none()
        || report.before.is_some() != review.is_some()
        || report.after.is_some() != review.is_some()
        || review.is_some_and(|id| id != report.review)
    {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[derive(Clone, Copy, PartialEq, Deserialize, Serialize)]
pub enum Scale {
    #[serde(rename = "0")]
    Off,
    #[serde(rename = "0.5")]
    Half,
    #[serde(rename = "1.0")]
    Standard,
}

fn animation_option(
    action: Action,
    scale: Option<Scale>,
    record: Option<&str>,
) -> Result<Option<String>, String> {
    match (action, scale, record) {
        (Action::Animations, Some(value), None) => Ok(Some(
            match value {
                Scale::Off => "--scale=0",
                Scale::Half => "--scale=0.5",
                Scale::Standard => "--scale=1.0",
            }
            .into(),
        )),
        (Action::RestoreAnimations, None, Some(id))
            if id.len() == 64 && id.bytes().all(|c| c.is_ascii_hexdigit()) =>
        {
            Ok(Some(format!("--record={id}")))
        }
        (Action::TrimCaches | Action::KillBackground | Action::Compile, None, None) => Ok(None),
        _ => Err("invalid_request".into()),
    }
}

async fn run(
    engine: State<'_, Engine>,
    serial: String,
    action: Action,
    scale: Option<Scale>,
    record: Option<String>,
    review: Option<String>,
) -> Result<Optimization, String> {
    let identity = format!("--serial={serial}");
    let option = animation_option(action, scale, record.as_deref())?;
    let token = review.as_ref().map(|id| format!("--review={id}"));
    let mut args = vec![identity.as_str(), "performance", "apply", action.argument()];
    if let Some(value) = option.as_deref() {
        args.push(value);
    }
    if let Some(value) = token.as_deref() {
        args.extend([value, "--confirm"]);
    }
    let report = decode(engine.run(&args).await?, &serial, action, review.as_deref())?;
    if report.scale != scale || report.record != record {
        return Err("invalid_report".into());
    }
    Ok(report)
}

#[tauri::command]
pub async fn review_optimization(
    engine: State<'_, Engine>,
    serial: String,
    action: Action,
    scale: Option<Scale>,
    record: Option<String>,
) -> Result<Optimization, String> {
    run(engine, serial, action, scale, record, None).await
}

#[tauri::command]
pub async fn apply_optimization(
    engine: State<'_, Engine>,
    serial: String,
    action: Action,
    review: String,
    scale: Option<Scale>,
    record: Option<String>,
) -> Result<Optimization, String> {
    run(engine, serial, action, scale, record, Some(review)).await
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn optimization_checks_animation_scope() {
        let id = "a".repeat(64);
        assert!(serde_json::from_value::<Scale>(json!("0.25")).is_err());
        assert!(animation_option(Action::Animations, None, None).is_err());
        assert!(animation_option(Action::Compile, Some(Scale::Half), None).is_err());
        assert!(animation_option(Action::RestoreAnimations, None, Some("--confirm")).is_err());
        assert!(animation_option(Action::RestoreAnimations, None, Some(&id)).is_ok());
        let mut data = json!({
            "serial":"TEST", "action":"animations", "status":"preview", "review":id, "scale":"0.5"
        });
        assert!(decode(data.clone(), "TEST", Action::Animations, None).is_err());
        data["current"] = json!({"window_animation_scale":"null","transition_animation_scale":"1.0","animator_duration_scale":"2"});
        data["target"] = json!({"window_animation_scale":"0.5","transition_animation_scale":"0.5","animator_duration_scale":"0.5"});
        assert!(decode(data, "TEST", Action::Animations, None).is_ok());
    }

    #[test]
    fn optimization_checks_phone_and_approval() {
        let action = Action::TrimCaches;
        let token = "b".repeat(64);
        let mut data = json!({
            "serial":"TEST", "action":"trim-caches", "status":"preview", "review":token
        });
        assert!(serde_json::from_str::<Action>("\"clear-data\"").is_err());
        assert!(decode(data.clone(), "TEST", action, None).is_ok());
        assert!(decode(data.clone(), "OTHER", action, None).is_err());
        assert!(decode(data.clone(), "TEST", action, Some(&token)).is_err());
        data["status"] = json!("complete");
        data["before"] = json!({"free_bytes": 2048});
        data["after"] = json!({"free_bytes": 1024});
        data["measured_change_bytes"] = json!(-1024);
        assert!(decode(data.clone(), "TEST", action, None).is_err());
        assert!(decode(data.clone(), "TEST", action, Some("wrong")).is_err());
        assert!(decode(data, "TEST", action, Some(&token)).is_ok());
    }
}
