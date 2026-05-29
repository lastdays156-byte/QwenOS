<script lang="ts">
  export let code = '';
  export let language = 'typescript';
  export let changes = [] as Array<{line: number, type: 'add' | 'remove'}>;
  
  function getLineClass(lineNum: number): string {
    const change = changes.find(c => c.line === lineNum);
    if (!change) return '';
    return change.type === 'add' ? 'line-add' : 'line-remove';
  }
</script>

<div class="code-viewer">
  <div class="header">
    <span class="language">{language}</span>
    <span class="status">Live Preview</span>
  </div>
  
  <div class="code-content">
    {#each code.split('\n') as line, index}
      <div class="code-line {getLineClass(index + 1)}">
        <span class="line-number">{index + 1}</span>
        <span class="line-content">{line || ' '}</span>
      </div>
    {/each}
  </div>
</div>

<style>
  .code-viewer {
    background: #1e1e1e;
    border-radius: 8px;
    overflow: hidden;
    font-family: 'Fira Code', 'Consolas', monospace;
    font-size: 13px;
  }
  
  .header {
    display: flex;
    justify-content: space-between;
    padding: 8px 12px;
    background: #252526;
    border-bottom: 1px solid #333;
    color: #ccc;
    font-size: 12px;
  }
  
  .language {
    font-weight: 600;
    text-transform: uppercase;
  }
  
  .status {
    color: #4caf50;
  }
  
  .code-content {
    max-height: 400px;
    overflow-y: auto;
    padding: 8px 0;
  }
  
  .code-line {
    display: flex;
    padding: 2px 12px;
    line-height: 1.5;
  }
  
  .code-line:hover {
    background: #2a2a2a;
  }
  
  .line-add {
    background: rgba(76, 175, 80, 0.15);
  }
  
  .line-remove {
    background: rgba(244, 67, 54, 0.15);
    text-decoration: line-through;
    opacity: 0.7;
  }
  
  .line-number {
    width: 40px;
    text-align: right;
    padding-right: 12px;
    color: #666;
    user-select: none;
    flex-shrink: 0;
  }
  
  .line-content {
    white-space: pre;
    color: #d4d4d4;
  }
</style>
