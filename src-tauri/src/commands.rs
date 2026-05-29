use serde::{Deserialize, Serialize};
use tauri::AppHandle;
use crate::database;
use crate::downloader;
use crate::system;

#[derive(Serialize)]
pub struct SystemInfo {
    pub cpu_usage: f32,
    pub memory_total: u64,
    pub memory_used: u64,
    pub memory_available: u64,
}

#[derive(Serialize)]
pub struct MemoryStats {
    pub entries_count: u64,
    pub db_size: u64,
    pub compaction_pending: bool,
}

#[derive(Deserialize)]
pub struct DownloadRequest {
    pub url: String,
    pub path: String,
}

#[tauri::command]
pub fn get_system_info() -> Result<SystemInfo, String> {
    let sys = system::get_system();
    Ok(SystemInfo {
        cpu_usage: sys.cpu_usage(),
        memory_total: sys.total_memory(),
        memory_used: sys.used_memory(),
        memory_available: sys.available_memory(),
    })
}

#[tauri::command]
pub fn get_memory_stats() -> Result<MemoryStats, String> {
    database::get_stats()
}

#[tauri::command]
pub async fn start_model_download(req: DownloadRequest) -> Result<String, String> {
    downloader::start_download(&req.url, &req.path).await
}

#[tauri::command]
pub fn pause_model_download(download_id: String) -> Result<(), String> {
    downloader::pause_download(&download_id)
}

#[tauri::command]
pub fn resume_model_download(download_id: String) -> Result<(), String> {
    downloader::resume_download(&download_id)
}

#[tauri::command]
pub fn list_models() -> Result<Vec<String>, String> {
    Ok(database::list_models())
}

#[tauri::command]
pub fn load_model(model_path: String) -> Result<(), String> {
    // Placeholder for llama.cpp integration
    log::info!("Loading model: {}", model_path);
    Ok(())
}

#[tauri::command]
pub fn unload_model() -> Result<(), String> {
    log::info!("Unloading model");
    Ok(())
}

#[tauri::command]
pub fn execute_tool(tool_name: String, args: serde_json::Value) -> Result<serde_json::Value, String> {
    log::info!("Executing tool: {} with args: {}", tool_name, args);
    Ok(serde_json::json!({"status": "success", "output": "Tool executed"}))
}

#[tauri::command]
pub fn approve_action(action_id: String) -> Result<(), String> {
    log::info!("Approving action: {}", action_id);
    Ok(())
}

#[tauri::command]
pub fn query_memory(query: String, layer: String) -> Result<serde_json::Value, String> {
    database::query_layer(&layer, &query)
}

#[tauri::command]
pub fn create_agent(name: String, tools: Vec<String>) -> Result<String, String> {
    let agent_id = uuid::Uuid::new_v4().to_string();
    log::info!("Creating agent: {} with tools: {:?}", name, tools);
    Ok(agent_id)
}

#[tauri::command]
pub fn start_workflow(workflow_def: serde_json::Value) -> Result<String, String> {
    let workflow_id = uuid::Uuid::new_v4().to_string();
    log::info!("Starting workflow: {}", workflow_id);
    Ok(workflow_id)
}

#[tauri::command]
pub fn get_usage_stats(period: String) -> Result<serde_json::Value, String> {
    Ok(serde_json::json!({
        "period": period,
        "total_calls": 0,
        "total_tokens": 0,
        "avg_response_time": 0.0
    }))
}
