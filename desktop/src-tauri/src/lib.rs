mod activity;
mod assistant;
mod assistant_phrases;
mod browser;
mod combined;
mod conversations;
mod deletion;
mod destinations;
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

fn stop_reads(app: &tauri::AppHandle) {
    app.state::<assistant::AssistantTasks>().cancel_all();
    app.state::<browser::Scans>().cancel_all();
    app.state::<preview::Previews>().cancel_all();
}

#[tauri::command]
async fn operator_session(app: tauri::AppHandle, action: String) -> Result<String, String> {
    stop_reads(&app);
    app.state::<Engine>().change_session(&action).await
}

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
        .manage(assistant::AssistantTasks::default())
        .manage(browser::Scans::default())
        .manage(preview::Previews::default())
        .setup(|app| {
            let root = if cfg!(debug_assertions) {
                std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
                    .join("../../plugins/mobile-optimizer")
            } else {
                app.path().resource_dir()?.join("engine")
            };
            app.manage(Engine::locked(root));
            Ok(())
        })
        .on_window_event(|window, event| {
            if matches!(event, tauri::WindowEvent::Destroyed) {
                stop_reads(window.app_handle());
                window.state::<Engine>().end_on_exit();
            }
        })
        .invoke_handler(tauri::generate_handler![
            operator_session,
            activity::phone_activity,
            assistant::codex_status,
            assistant::assistant_request,
            assistant_phrases::assistant_phrases,
            assistant::estimate_goal,
            assistant::cancel_login,
            assistant::cancel_assistant,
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
            destinations::named_destinations,
            transfer::transfer_destination,
            transfer::transfer_plan,
            transfer::transfer_run,
            transfer::transfer_stop,
            transfer::transfer_pending,
            transfer::review_resume,
            storage::storage_report,
            storage::saved_storage_report,
            storage::storage_suggestions
        ])
        .run(tauri::generate_context!())
        .expect("Mobile Optimizer could not start");
}
