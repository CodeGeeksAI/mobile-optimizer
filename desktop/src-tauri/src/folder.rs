//! Tauri runs synchronous commands on the main thread.
#[tauri::command]
pub fn choose_folder() -> Result<Option<String>, String> {
    #[cfg(target_os = "macos")]
    {
        use objc2::MainThreadMarker;
        use objc2_app_kit::{NSModalResponseOK, NSOpenPanel};
        let panel = NSOpenPanel::openPanel(MainThreadMarker::new().ok_or("main_thread")?);
        panel.setCanChooseDirectories(true);
        panel.setCanChooseFiles(false);
        panel.setAllowsMultipleSelection(false);
        if panel.runModal() != NSModalResponseOK {
            return Ok(None);
        }
        let path = panel
            .URL()
            .and_then(|url| url.path())
            .ok_or("invalid_folder")?;
        Ok(Some(path.to_string()))
    }
    #[cfg(not(target_os = "macos"))]
    Err("unsupported_platform".into())
}
