<script lang="ts">
  import ContextMonitor from '$lib/components/ContextMonitor.svelte';
  import ModelDownloader from '$lib/components/ModelDownloader.svelte';
  import CodeViewer from '$lib/components/CodeViewer.svelte';
  import AgentThoughtStream from '$lib/components/AgentThoughtStream.svelte';
  import { systemStats, contextUsage, agentThoughts } from '$lib/stores/engine';
  import { listen } from '@tauri-apps/api/event';
  
  let sampleCode = `function hello() {\n  console.log("Hello QwenOS!");\n}`;
  
  // Listen for backend events
  listen('model_download_progress', (event) => {
    console.log('Download progress:', event.payload);
  });
  
  // Simulate agent thoughts for demo
  setTimeout(() => {
    agentThoughts.update(thoughts => [...thoughts, "Analyzing user request..."]);
  }, 1000);
  
  setTimeout(() => {
    agentThoughts.update(thoughts => [...thoughts, "Searching memory database..."]);
  }, 2000);
  
  setTimeout(() => {
    agentThoughts.update(thoughts => [...thoughts, "Generating response..."]);
  }, 3000);
</script>

<main class="dashboard">
  <header class="top-bar">
    <h1>QwenOS Dashboard</h1>
    <ContextMonitor />
  </header>
  
  <div class="grid">
    <section class="panel">
      <ModelDownloader />
    </section>
    
    <section class="panel">
      <AgentThoughtStream />
    </section>
    
    <section class="panel full-width">
      <CodeViewer code={sampleCode} language="typescript" />
    </section>
  </div>
</main>

<style>
  .dashboard {
    padding: 20px;
    background: #0d0d0d;
    min-height: 100vh;
    font-family: 'Inter', sans-serif;
  }
  
  .top-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 20px;
  }
  
  h1 {
    color: #fff;
    font-size: 24px;
    margin: 0;
  }
  
  .grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
  }
  
  .panel {
    background: transparent;
  }
  
  .full-width {
    grid-column: 1 / -1;
  }
</style>
