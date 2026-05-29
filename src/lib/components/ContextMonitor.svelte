<script lang="ts">
    import { modelStatus, systemState } from '../stores/engine';
    
    $: contextUsage = $modelStatus.contextSize > 0 
        ? ($modelStatus.usedTokens / $modelStatus.contextSize) * 100 
        : 0;
    
    $: memoryUsage = $systemState.memoryTotal > 0
        ? ($systemState.memoryUsed / $systemState.memoryTotal) * 100
        : 0;
</script>

<div class="context-monitor">
    <div class="stat-row">
        <span class="label">Model Context:</span>
        <div class="progress-bar">
            <div class="progress" style="width: {contextUsage}%"></div>
        </div>
        <span class="value">{$modelStatus.usedTokens} / {$modelStatus.contextSize}</span>
    </div>
    
    <div class="stat-row">
        <span class="label">System Memory:</span>
        <div class="progress-bar">
            <div class="progress {memoryUsage > 90 ? 'critical' : ''}" style="width: {memoryUsage}%"></div>
        </div>
        <span class="value">{Math.round($systemState.memoryUsed / 1024 / 1024)} MB</span>
    </div>
    
    <div class="stat-row">
        <span class="label">CPU Usage:</span>
        <span class="value">{$systemState.cpuUsage.toFixed(1)}%</span>
    </div>
</div>

<style>
    .context-monitor {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding: 12px;
        background: #1a1a1a;
        border-radius: 6px;
        font-family: monospace;
        font-size: 13px;
    }
    
    .stat-row {
        display: flex;
        align-items: center;
        gap: 10px;
    }
    
    .label {
        width: 120px;
        color: #888;
    }
    
    .progress-bar {
        flex: 1;
        height: 6px;
        background: #333;
        border-radius: 3px;
        overflow: hidden;
    }
    
    .progress {
        height: 100%;
        background: linear-gradient(90deg, #4CAF50, #8BC34A);
        transition: width 0.3s ease;
    }
    
    .progress.critical {
        background: linear-gradient(90deg, #f44336, #ff5722);
    }
    
    .value {
        width: 80px;
        text-align: right;
        color: #fff;
    }
</style>
