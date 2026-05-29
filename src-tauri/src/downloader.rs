use reqwest;
use std::collections::HashMap;
use tokio::sync::Mutex;
use lazy_static::lazy_static;

#[derive(Clone)]
struct DownloadState {
    progress: f32,
    paused: bool,
    total_size: u64,
    downloaded: u64,
}

lazy_static! {
    static ref DOWNLOADS: Mutex<HashMap<String, DownloadState>> = Mutex::new(HashMap::new());
}

pub async fn start_download(url: &str, path: &str) -> Result<String, String> {
    let download_id = uuid::Uuid::new_v4().to_string();
    
    let state = DownloadState {
        progress: 0.0,
        paused: false,
        total_size: 0,
        downloaded: 0,
    };
    
    DOWNLOADS.lock().await.insert(download_id.clone(), state);
    
    // Spawn download task
    let url = url.to_string();
    let path = path.to_string();
    let id = download_id.clone();
    
    tokio::spawn(async move {
        let client = reqwest::Client::new();
        
        match client.get(&url).send().await {
            Ok(response) => {
                let total_size = response.content_length().unwrap_or(0);
                
                // Update state with total size
                if let Some(state) = DOWNLOADS.lock().await.get_mut(&id) {
                    state.total_size = total_size;
                }
                
                // Download in chunks
                let mut downloaded = 0u64;
                let mut bytes = response.bytes_stream();
                
                use futures::StreamExt;
                while let Some(chunk) = bytes.next().await {
                    if let Ok(data) = chunk {
                        downloaded += data.len() as u64;
                        
                        // Update progress
                        if let Some(state) = DOWNLOADS.lock().await.get_mut(&id) {
                            if !state.paused {
                                state.downloaded = downloaded;
                                state.progress = if total_size > 0 {
                                    (downloaded as f32 / total_size as f32) * 100.0
                                } else {
                                    0.0
                                };
                            }
                        }
                    }
                }
                
                log::info!("Download {} completed: {}", id, path);
            }
            Err(e) => {
                log::error!("Download {} failed: {}", id, e);
            }
        }
    });
    
    Ok(download_id)
}

pub fn pause_download(download_id: &str) -> Result<(), String> {
    futures::executor::block_on(async {
        if let Some(state) = DOWNLOADS.lock().await.get_mut(download_id) {
            state.paused = true;
            Ok(())
        } else {
            Err("Download not found".to_string())
        }
    })
}

pub fn resume_download(download_id: &str) -> Result<(), String> {
    futures::executor::block_on(async {
        if let Some(state) = DOWNLOADS.lock().await.get_mut(download_id) {
            state.paused = false;
            Ok(())
        } else {
            Err("Download not found".to_string())
        }
    })
}
