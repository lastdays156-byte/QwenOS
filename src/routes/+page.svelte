<script lang="ts">
    import ContextMonitor from '$lib/components/ContextMonitor.svelte';
    import { addAgentLog } from '$lib/stores/engine';
    
    let message = '';
    
    function sendMessage() {
        if (message.trim()) {
            addAgentLog(`User: ${message}`, 'user');
            message = '';
            
            // Simulate agent response
            setTimeout(() => {
                addAgentLog('Agent: Processing your request...', 'agent');
            }, 500);
        }
    }
</script>

<main>
    <header>
        <h1>QwenOS</h1>
        <ContextMonitor />
    </header>
    
    <div class="content">
        <div class="chat-panel">
            <div class="messages">
                <p class="welcome">Welcome to QwenOS. How can I help you today?</p>
            </div>
            
            <div class="input-area">
                <input 
                    type="text" 
                    bind:value={message} 
                    placeholder="Type your message..."
                    on:keypress={(e) => e.key === 'Enter' && sendMessage()}
                />
                <button on:click={sendMessage}>Send</button>
            </div>
        </div>
        
        <div class="side-panel">
            <h2>Projects</h2>
            <ul>
                <li>Project Alpha</li>
                <li>Code Review</li>
                <li>Data Analysis</li>
            </ul>
        </div>
    </div>
</main>

<style>
    main {
        display: flex;
        flex-direction: column;
        height: 100vh;
        background: #0d0d0d;
        color: #fff;
    }
    
    header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 16px 24px;
        border-bottom: 1px solid #333;
    }
    
    h1 {
        margin: 0;
        font-size: 24px;
        font-weight: 600;
    }
    
    .content {
        display: flex;
        flex: 1;
        overflow: hidden;
    }
    
    .chat-panel {
        flex: 1;
        display: flex;
        flex-direction: column;
        padding: 24px;
    }
    
    .messages {
        flex: 1;
        overflow-y: auto;
        margin-bottom: 20px;
    }
    
    .welcome {
        color: #666;
        text-align: center;
        margin-top: 100px;
    }
    
    .input-area {
        display: flex;
        gap: 12px;
    }
    
    input {
        flex: 1;
        padding: 12px 16px;
        background: #1a1a1a;
        border: 1px solid #333;
        border-radius: 6px;
        color: #fff;
        font-size: 14px;
    }
    
    button {
        padding: 12px 24px;
        background: #4CAF50;
        border: none;
        border-radius: 6px;
        color: #fff;
        font-weight: 600;
        cursor: pointer;
    }
    
    button:hover {
        background: #45a049;
    }
    
    .side-panel {
        width: 300px;
        padding: 24px;
        border-left: 1px solid #333;
        background: #111;
    }
    
    h2 {
        margin: 0 0 16px 0;
        font-size: 18px;
        color: #888;
    }
    
    ul {
        list-style: none;
        padding: 0;
    }
    
    li {
        padding: 12px;
        background: #1a1a1a;
        border-radius: 6px;
        margin-bottom: 8px;
        cursor: pointer;
    }
    
    li:hover {
        background: #252525;
    }
</style>
