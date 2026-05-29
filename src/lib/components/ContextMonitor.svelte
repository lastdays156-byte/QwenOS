<script lang="ts">
  import { contextUsage } from '$lib/stores/engine';
  
  $: percentage = ($contextUsage.used / $contextUsage.total) * 100;
  $: available = $contextUsage.total - $contextUsage.used;
</script>

<div class="context-monitor">
  <div class="header">
    <span>Context Window</span>
    <span class="stats">{$contextUsage.used} / {$contextUsage.total} tokens</span>
  </div>
  
  <div class="progress-bar">
    <div 
      class="fill" 
      class:warning={percentage > 70}
      class:danger={percentage > 90}
      style="width: {percentage}%"
    ></div>
  </div>
  
  <div class="details">
    <span>Available: {available}</span>
    {#if percentage > 80}
      <span class="alert">⚠️ Compaction recommended</span>
    {/if}
  </div>
</div>

<style>
  .context-monitor {
    padding: 12px;
    background: #1e1e1e;
    border-radius: 8px;
    font-family: 'Inter', sans-serif;
  }
  
  .header {
    display: flex;
    justify-content: space-between;
    margin-bottom: 8px;
    font-size: 14px;
    color: #ccc;
  }
  
  .progress-bar {
    height: 8px;
    background: #333;
    border-radius: 4px;
    overflow: hidden;
  }
  
  .fill {
    height: 100%;
    background: #4caf50;
    transition: width 0.3s, background 0.3s;
  }
  
  .fill.warning {
    background: #ff9800;
  }
  
  .fill.danger {
    background: #f44336;
  }
  
  .details {
    display: flex;
    justify-content: space-between;
    margin-top: 8px;
    font-size: 12px;
    color: #888;
  }
  
  .alert {
    color: #ff9800;
  }
</style>
