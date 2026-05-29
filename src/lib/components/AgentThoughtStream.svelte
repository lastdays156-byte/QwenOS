<script lang="ts">
  import { agentThoughts } from '$lib/stores/engine';
</script>

<div class="thought-stream">
  <div class="header">
    <span>Agent Thoughts</span>
    <span class="count">{$agentThoughts.length} steps</span>
  </div>
  
  <div class="thoughts-container">
    {#if $agentThoughts.length === 0}
      <div class="empty-state">Waiting for agent reasoning...</div>
    {:else}
      {#each $agentThoughts as thought, index}
        <div class="thought-item">
          <span class="step-number">{index + 1}</span>
          <p>{thought}</p>
        </div>
      {/each}
    {/if}
  </div>
</div>

<style>
  .thought-stream {
    background: #1e1e1e;
    border-radius: 8px;
    padding: 16px;
    font-family: 'Inter', sans-serif;
  }
  
  .header {
    display: flex;
    justify-content: space-between;
    margin-bottom: 12px;
    font-size: 14px;
    color: #ccc;
    border-bottom: 1px solid #333;
    padding-bottom: 8px;
  }
  
  .count {
    background: #333;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 12px;
  }
  
  .thoughts-container {
    max-height: 300px;
    overflow-y: auto;
  }
  
  .empty-state {
    color: #666;
    font-style: italic;
    text-align: center;
    padding: 20px;
  }
  
  .thought-item {
    display: flex;
    gap: 12px;
    padding: 8px 0;
    animation: fadeIn 0.3s ease;
  }
  
  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(5px); }
    to { opacity: 1; transform: translateY(0); }
  }
  
  .step-number {
    flex-shrink: 0;
    width: 24px;
    height: 24px;
    background: #2196f3;
    color: #fff;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    font-weight: 600;
  }
  
  p {
    margin: 0;
    color: #d4d4d4;
    font-size: 13px;
    line-height: 1.5;
  }
</style>
