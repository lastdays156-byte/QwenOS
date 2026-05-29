<script lang="ts">
  import { downloadProgress } from '$lib/stores/engine';
  import { invoke } from '@tauri-apps/api/core';
  
  let url = '';
  let filename = '';
  let isDownloading = false;
  
  async function startDownload() {
    if (!url || !filename) return;
    
    isDownloading = true;
    
    try {
      await invoke('download_model', {
        args: { url, filename, sha256: null }
      });
    } catch (error) {
      console.error('Download failed:', error);
      isDownloading = false;
    }
  }
</script>

<div class="model-downloader">
  <h3>Download Model</h3>
  
  <div class="input-group">
    <input 
      type="text" 
      bind:value={url} 
      placeholder="Hugging Face URL"
      disabled={isDownloading}
    />
    <input 
      type="text" 
      bind:value={filename} 
      placeholder="Filename.gguf"
      disabled={isDownloading}
    />
    <button 
      on:click={startDownload}
      disabled={isDownloading || !url || !filename}
    >
      {#if isDownloading}
        Downloading...
      {:else}
        Download
      {/if}
    </button>
  </div>
  
  {#if $downloadProgress}
    <div class="progress">
      <div class="progress-bar">
        <div 
          class="fill" 
          style="width: {$downloadProgress.percentage}%"
        ></div>
      </div>
      <div class="stats">
        {Math.round($downloadProgress.downloaded / 1024 / 1024)} MB / 
        {Math.round($downloadProgress.total / 1024 / 1024)} MB 
        ({Math.round($downloadProgress.percentage)}%)
      </div>
    </div>
  {/if}
</div>

<style>
  .model-downloader {
    padding: 16px;
    background: #1e1e1e;
    border-radius: 8px;
    margin-top: 16px;
  }
  
  h3 {
    margin: 0 0 12px 0;
    font-size: 16px;
    color: #fff;
  }
  
  .input-group {
    display: flex;
    gap: 8px;
    margin-bottom: 12px;
  }
  
  input {
    flex: 1;
    padding: 8px 12px;
    background: #2d2d2d;
    border: 1px solid #444;
    border-radius: 4px;
    color: #fff;
    font-size: 14px;
  }
  
  input:disabled {
    opacity: 0.5;
  }
  
  button {
    padding: 8px 16px;
    background: #4caf50;
    border: none;
    border-radius: 4px;
    color: #fff;
    font-weight: 600;
    cursor: pointer;
  }
  
  button:disabled {
    background: #555;
    cursor: not-allowed;
  }
  
  .progress {
    margin-top: 12px;
  }
  
  .progress-bar {
    height: 6px;
    background: #333;
    border-radius: 3px;
    overflow: hidden;
  }
  
  .fill {
    height: 100%;
    background: #2196f3;
    transition: width 0.2s;
  }
  
  .stats {
    margin-top: 6px;
    font-size: 12px;
    color: #888;
    text-align: right;
  }
</style>
