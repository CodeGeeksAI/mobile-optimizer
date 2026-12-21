mod activity;
mod assistant;
mod browser;
mod combined;
mod conversations;
mod deletion;
mod engine;
mod file_filters;
mod folder;
mod pdf_preview;
mod preview;
mod selection;
mod setup;
mod storage;
mod transfer;
mod trash;

use engine::Engine;
use serde_json::Value;
use tauri::{Manager, State};

#[tauri::command]
async fn connection(engine: State<'_, Engine>, serial: Option<String>) -> Result<Value, String> {
    match serial {
        Some(id) => engine.run(&[&format!("--serial={id}"), "doctor"]).await,
        None => engine.run(&["doctor"]).await,
    }
}

#[tauri::command]
async fn rename_profile(
    engine: State<'_, Engine>,
    serial: String,
    name: String,
) -> Result<Value, String> {
    engine
        .run(&[
            &format!("--serial={serial}"),
            "profiles",
            &format!("--name={name}"),
            "--confirm",
        ])
        .await
}

pub fn run() {
    tauri::Builder::default()
        .manage(assistant::Login::default())
        .manage(browser::Scans::default())
        .manage(preview::Previews::default())
        .setup(|app| {
            let root = if cfg!(debug_assertions) {
                std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
                    .join("../../plugins/mobile-optimizer")
            } else {
                app.path().resource_dir()?.join("engine")
            };
            app.manage(Engine::new(root));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            activity::phone_activity,
            assistant::codex_status,
            assistant::assistant_request,
            assistant::estimate_goal,
            assistant::cancel_login,
            conversations::conversation,
            conversations::ask_history,
            browser::scan_files,
            browser::cancel_scan,
            preview::start_preview,
            preview::cancel_preview,
            pdf_preview::render_pdf_page,
            selection::edit_selection,
            combined::combine_files,
            combined::recheck_step,
            connection,
            deletion::delete_plan,
            deletion::delete_run,
            file_filters::filter_files,
            folder::choose_folder,
            rename_profile,
            setup::adb_setup,
            setup::open_adb_license,
            trash::list_trash,
            trash::recover_trash,
            trash::restore_trash,
            trash::change_trash,
            transfer::transfer_destination,
            transfer::transfer_plan,
            transfer::transfer_run,
            transfer::transfer_pending,
            transfer::review_resume,
            storage::storage_report,
            storage::saved_storage_report,
            storage::storage_suggestions
        ])
        .run(tauri::generate_context!())
        .expect("Mobile Optimizer could not start");
}
