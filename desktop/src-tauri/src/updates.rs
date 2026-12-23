// Manual checks only. The webview never supplies a URL or access token.
use serde_json::Value;
use tokio::process::Command;

const API: &str = "https://api.github.com/repos/CodeGeeksAI/mobile-optimizer/releases/latest";
const RELEASES: &str = "https://github.com/CodeGeeksAI/mobile-optimizer/releases";
const ZIP: &str = "Mobile-Optimizer-macOS-arm64.zip";

fn version(s: &str) -> Option<[u32; 3]> {
    let mut parts = s.split('.');
    let mut numbers = [0; 3];
    for n in &mut numbers {
        let part = parts.next()?;
        *n = part.parse().ok()?;
        if n.to_string() != part {
            return None;
        }
    }
    parts.next().is_none().then_some(numbers)
}

fn available(data: &Value, current: &str) -> Result<Option<String>, &'static str> {
    let next = data["tag_name"]
        .as_str()
        .and_then(|tag| tag.strip_prefix('v'))
        .ok_or("invalid")?;
    if data["draft"] != false || data["prerelease"] != false {
        return Err("invalid");
    }
    if version(next).ok_or("invalid")? <= version(current).ok_or("invalid")? {
        return Ok(None);
    }
    let assets = data["assets"].as_array().ok_or("invalid")?;
    for name in [ZIP, "SHA256SUMS"] {
        if !assets
            .iter()
            .any(|a| a["name"] == name && a["state"] == "uploaded")
        {
            return Err("incomplete");
        }
    }
    Ok(Some(next.to_owned()))
}

#[tauri::command]
pub async fn check_update() -> Result<Option<String>, &'static str> {
    let response = Command::new("/usr/bin/curl")
        .args([
            "-q",
            "--fail",
            "--silent",
            "--max-time",
            "12",
            "--max-filesize",
            "1048576",
            API,
        ])
        .kill_on_drop(true)
        .output()
        .await
        .map_err(|_| "network")?;
    if !response.status.success() {
        return Err("network");
    }
    let data = serde_json::from_slice(&response.stdout).map_err(|_| "invalid")?;
    available(&data, env!("CARGO_PKG_VERSION"))
}

#[tauri::command]
pub async fn open_update(release: String, download: bool) -> Result<(), &'static str> {
    version(&release).ok_or("invalid")?;
    let url = if download {
        format!("{RELEASES}/download/v{release}/{ZIP}")
    } else {
        format!("{RELEASES}/tag/v{release}")
    };
    let status = Command::new("/usr/bin/open")
        .arg(url)
        .status()
        .await
        .map_err(|_| "open")?;
    status.success().then_some(()).ok_or("open")
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn stable_desktop_releases_only() {
        let mut data = json!({"tag_name":"v1.10.0","draft":false,"prerelease":false,"assets":[
            {"name":ZIP,"state":"uploaded"},{"name":"SHA256SUMS","state":"uploaded"}]});
        assert_eq!(available(&data, "1.9.9"), Ok(Some("1.10.0".into())));
        assert_eq!(available(&data, "1.10.0"), Ok(None));
        assert_eq!(available(&data, "2.0.0"), Ok(None));
        data["prerelease"] = json!(true);
        assert!(available(&data, "1.0.0").is_err());
        data["prerelease"] = json!(false);
        data["assets"] = json!([]);
        assert!(available(&data, "1.0.0").is_err());
        for bad in [
            "1.0.0-rc.1",
            "1.0.1/..",
            "1.2",
            "01.0.0",
            "1.2.3.4",
            "+1.0.0",
        ] {
            assert!(version(bad).is_none());
        }
    }
}
