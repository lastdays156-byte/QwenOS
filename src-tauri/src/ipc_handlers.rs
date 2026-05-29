use tauri::{AppHandle, Manager, State};
use serde::{Deserialize, Serialize};
use crate::lmdb_manager::LMDBEnvironment;
use crate::system_monitor::SystemMonitor;
use crate::model_downloader::ModelDownloader;
use crate::sandbox::Sandbox;

#[derive(Debug, Deserialize)]
pub struct DownloadModelArgs {
    pub url: String,
    pub filename: String,
    pub sha256: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct DownloadProgress {
    pub downloaded: u64,
    pub total: u64,
    pub percentage: f64,
}

#[tauri::command]
async fn download_model(
    app: AppHandle,
    args: DownloadModelArgs,
) -> Result<String, String> {
    let downloader = ModelDownloader::new(std::path::PathBuf::from("/models"));
    
    let app_handle = app.clone();
    let result = downloader
        .download(
            &args.url,
            &args.filename,
            args.sha256.as_deref(),
            move |downloaded, total| {
                let progress = DownloadProgress {
                    downloaded,
                    total,
                    percentage: if total > 0 { (downloaded as f64 / total as f64) * 100.0 } else { 0.0 },
                };
                
                app_handle.emit_all("model_download_progress", progress).ok();
            },
        )
        .await;

    match result {
        Ok(path) => Ok(path.to_string_lossy().to_string()),
        Err(e) => Err(e.to_string()),
    }
}

#[tauri::command]
fn get_system_stats(mut monitor: State<'_, SystemMonitor>) -> Result<crate::system_monitor::SystemStats, String> {
    Ok(monitor.get_stats())
}

#[tauri::command]
fn check_memory_pressure(mut monitor: State<'_, SystemMonitor>) -> Result<bool, String> {
    Ok(monitor.is_memory_pressure_high())
}

#[tauri::command]
fn execute_sandboxed_command(
    sandbox: State<'_, Sandbox>,
    cmd: String,
    args: Vec<String>,
) -> Result<String, String> {
    let args_ref: Vec<&str> = args.iter().map(|s| s.as_str()).collect();
    sandbox.execute_command(&cmd, &args_ref)
        .map_err(|e| e.to_string())
}

pub fn register_handlers(app: AppHandle) -> Result<(), Box<dyn std::error::Error>> {
    app.register_uri_scheme_protocol("qwenos", |_app, request| {
        // Custom protocol for internal resources
        tauri::http::ResponseBuilder::new()
            .body(tauri::ResponseBody::Bytes(vec![]))
            .unwrap()
    });

    Ok(())
}
