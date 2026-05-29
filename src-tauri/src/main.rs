#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod commands;
mod database;
mod downloader;
mod sandbox;
mod system;

use tauri::Manager;

fn main() {
    env_logger::init();
    
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .invoke_handler(tauri::generate_handler![
            commands::get_system_info,
            commands::get_memory_stats,
            commands::start_model_download,
            commands::pause_model_download,
            commands::resume_model_download,
            commands::list_models,
            commands::load_model,
            commands::unload_model,
            commands::execute_tool,
            commands::approve_action,
            commands::query_memory,
            commands::create_agent,
            commands::start_workflow,
            commands::get_usage_stats
        ])
        .setup(|app| {
            let app_handle = app.handle().clone();
            
            // Initialize LMDB
            database::init_database()?;
            
            // Start system monitor thread
            std::thread::spawn(move || {
                system::monitor_loop(app_handle);
            });
            
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running QwenOS");
}
