mod activity;
mod analysis;
mod apps;
mod assistant;
mod assistant_phrases;
mod browser;
mod cleanup;
mod combined;
mod conversations;
mod deletion;
mod destinations;
mod diagnostics;
mod engine;
mod file_filters;
mod folder;
mod health;
mod optimization;
mod pdf_preview;
mod performance;
mod preview;
mod selection;
mod setup;
mod space;
mod storage;
mod transfer;
mod trash;
mod updates;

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
            analysis::analyze_phone,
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
            selection::archive_by_year,
            cleanup::cleanup_plan,
            cleanup::cleanup_group,
            cleanup::review_technical_cleanup,
            cleanup::apply_technical_cleanup,
            combined::combine_files,
            combined::recheck_step,
            connection,
            deletion::delete_plan,
            deletion::delete_run,
            file_filters::filter_files,
            folder::choose_folder,
            apps::app_inventory,
            apps::review_app_removal,
            apps::confirm_app_removal,
            apps::review_app_reset,
            apps::confirm_app_reset,
            apps::review_app_restore,
            apps::confirm_app_restore,
            diagnostics::diagnostic_history,
            diagnostics::set_diagnostic_retention,
            health::health_summary,
            optimization::review_optimization,
            optimization::apply_optimization,
            performance::performance_report,
            rename_profile,
            setup::adb_setup,
            setup::open_adb_license,
            updates::check_update,
            updates::open_update,
            trash::list_trash,
            trash::recover_trash,
            trash::restore_trash,
            trash::change_trash,
            destinations::named_destinations,
            transfer::transfer_destination,
            transfer::transfer_layout,
            transfer::transfer_default_layout,
            transfer::transfer_duplicate_search,
            transfer::transfer_plan,
            transfer::transfer_run,
            transfer::transfer_stop,
            transfer::transfer_pending,
            transfer::review_resume,
            space::space_plan,
            space::review_space_step,
            space::apply_space_step,
            storage::storage_report,
            storage::saved_storage_report,
            storage::storage_suggestions
        ])
        .run(tauri::generate_context!())
        .expect("Mobile Optimizer could not start");
}
