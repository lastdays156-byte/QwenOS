use reqwest::Client;
use tokio::io::AsyncWriteExt;
use std::path::PathBuf;
use sha2::{Sha256, Digest};

pub struct ModelDownloader {
    client: Client,
    download_path: PathBuf,
}

impl ModelDownloader {
    pub fn new(download_path: PathBuf) -> Self {
        Self {
            client: Client::new(),
            download_path,
        }
    }

    pub async fn download(
        &self,
        url: &str,
        filename: &str,
        expected_sha256: Option<&str>,
        on_progress: impl Fn(u64, u64), // (downloaded, total)
    ) -> Result<PathBuf, Box<dyn std::error::Error>> {
        let response = self.client.get(url).send().await?;
        let total_size = response.content_length().unwrap_or(0);
        
        let file_path = self.download_path.join(filename);
        let mut file = tokio::fs::File::create(&file_path).await?;
        
        let mut downloaded: u64 = 0;
        let mut hasher = Sha256::new();
        
        let mut stream = response.bytes_stream();
        while let Some(chunk) = stream.next().await {
            let chunk = chunk?;
            file.write_all(&chunk).await?;
            hasher.update(&chunk);
            
            downloaded += chunk.len() as u64;
            on_progress(downloaded, total_size);
        }
        
        // Verify checksum
        if let Some(expected) = expected_sha256 {
            let actual = format!("{:x}", hasher.finalize());
            if actual != expected {
                return Err(format!("SHA256 mismatch: expected {}, got {}", expected, actual).into());
            }
        }
        
        Ok(file_path)
    }

    pub async fn resume_download(
        &self,
        url: &str,
        filename: &str,
        on_progress: impl Fn(u64, u64),
    ) -> Result<PathBuf, Box<dyn std::error::Error>> {
        let file_path = self.download_path.join(filename);
        let start_pos = tokio::fs::metadata(&file_path)
            .await
            .map(|m| m.len())
            .unwrap_or(0);
        
        let response = self.client
            .get(url)
            .header("Range", format!("bytes={}-", start_pos))
            .send()
            .await?;
            
        let mut file = tokio::fs::OpenOptions::new()
            .append(true)
            .open(&file_path)
            .await?;
            
        let mut stream = response.bytes_stream();
        while let Some(chunk) = stream.next().await {
            let chunk = chunk?;
            file.write_all(&chunk).await?;
            on_progress(start_pos + chunk.len() as u64, 0); // Total unknown in resume
        }
        
        Ok(file_path)
    }
}
