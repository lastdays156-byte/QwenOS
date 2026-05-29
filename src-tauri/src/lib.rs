mod lmdb_manager;
mod system_monitor;
mod model_downloader;
mod sandbox;
mod ipc_handlers;

use tauri::{Manager, RunEvent};
use std::sync::Arc;

pub fn run_app() {
    env_logger::init();
    
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_fs::init())
        .plugin(tauri_plugin_http::init())
        .setup(|app| {
            // Initialize LMDB
            let lmdb_env = lmdb_manager::LMDBEnvironment::new()?;
            app.manage(Arc::new(lmdb_env));
            
            // Initialize System Monitor
            let monitor = system_monitor::SystemMonitor::new();
            app.manage(Arc::new(monitor));
            
            // Setup IPC handlers
            ipc_handlers::register_handlers(app.handle())?;
            
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building tauri application");

    app.run(|_app_handle, event| {
        if let RunEvent::ExitRequested { api, .. } = event {
            api.prevent_exit();
        }
    });
}
