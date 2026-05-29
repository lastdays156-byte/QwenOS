# QwenOS - Rust/Tauri Implementation

## Overview
This directory contains the complete Rust backend and Svelte frontend for QwenOS, optimized for minimal RAM usage and maximum performance.

## Architecture
- **Backend**: Rust + Tauri v2 (native OS webview)
- **Frontend**: Svelte 5 + TypeScript (compiled to vanilla JS)
- **Database**: LMDB (lightning memory-mapped DB)
- **Communication**: Tauri IPC commands + Events

## Directory Structure
```
src-tauri/
├── Cargo.toml          # Rust dependencies
├── build.rs            # Tauri build script
├── tauri.conf.json     # App configuration
└── src/
    ├── main.rs         # Entry point
    ├── lib.rs          # App setup
    ├── lmdb_manager.rs # LMDB integration
    ├── system_monitor.rs # RAM/CPU monitoring
    ├── model_downloader.rs # HF/Ollama downloads
    ├── sandbox.rs      # OS-level sandboxing
    └── ipc_handlers.rs # UI ↔ Backend commands

src/
├── app.html            # HTML template
├── main.ts             # Svelte entry
├── routes/
│   └── +page.svelte    # Main dashboard
└── lib/
    ├── stores/
    │   └── engine.ts   # Reactive state
    └── components/
        ├── ContextMonitor.svelte
        ├── ModelDownloader.svelte
        ├── CodeViewer.svelte
        └── AgentThoughtStream.svelte
```

## Build Instructions

### Prerequisites
1. **Rust**: `curl --proto '=https' --tlv1.2 -sSf https://sh.rustup.rs | sh`
2. **Node.js**: Download from https://nodejs.org/ (v18+)

### Quick Build
```bash
chmod +x build.sh
./build.sh
```

### Development Mode
```bash
npm install
npm run tauri dev
```

## Key Features Implemented

### 1. LMDB Manager (`lmdb_manager.rs`)
- 6-tier database structure (base, hourly, daily, weekly, monthly, yearly)
- Zero-copy reads for maximum performance
- Automatic environment setup

### 2. System Monitor (`system_monitor.rs`)
- Real-time RAM/CPU usage tracking
- Memory pressure detection
- Dynamic LLM memory reservation (80% of available RAM)

### 3. Model Downloader (`model_downloader.rs`)
- Hugging Face direct downloads
- Resume support with HTTP Range requests
- SHA256 checksum verification
- Progress callbacks to UI

### 4. Sandboxing (`sandbox.rs`)
- Linux: Firejail integration
- Windows: Job Objects (stub)
- macOS: Seatbelt sandbox (stub)
- Workspace-only write restrictions

### 5. IPC Handlers (`ipc_handlers.rs`)
- `download_model`: Async model downloads
- `get_system_stats`: Real-time monitoring
- `check_memory_pressure`: Low-memory warnings
- `execute_sandboxed_command`: Secure command execution

## Frontend Components

### ContextMonitor
Real-time context window visualization with warning thresholds at 70% and 90%.

### ModelDownloader
User interface for downloading models from Hugging Face with progress tracking.

### CodeViewer
Live code preview with diff highlighting for agent modifications.

### AgentThoughtStream
Real-time display of agent reasoning steps.

## Performance Optimizations
- **Tauri v2**: Uses native webview (400-600MB RAM savings vs Electron)
- **Svelte 5**: Compiled to vanilla JS, no runtime overhead
- **LMDB**: Microsecond read latency, memory-mapped files
- **Virtualization**: Ready for large list rendering
- **Backpressure**: Token streaming control to prevent UI freezing

## Next Steps
1. Run `./build.sh` to compile
2. Test model downloads from Hugging Face
3. Integrate with Python backend via CLIP protocol
4. Add language pack support for localization

## Troubleshooting
- **Build fails**: Ensure Rust toolchain is up to date (`rustup update`)
- **WebView blank**: Check frontend build output in `dist/`
- **LMDB errors**: Delete `qwenos_data/` directory and restart
