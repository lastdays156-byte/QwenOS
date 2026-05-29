# QwenOS

A similar concept to other LLM OS but built around Qwen.

## ✅ Implementation Status

### Core Logic (Python) - **COMPLETE**
- [x] Configuration Manager (`config/`)
- [x] Tiered Memory System with LMDB (`memory/lmdb/`)
- [x] Tool Registry & Base Tools (`tools/`)
- [x] Security Sandbox (`security/`)
- [x] API Rate Limiting & Recovery (`core/api_manager.py`)
- [x] Task Scheduler (`core/scheduler.py`)
- [x] Usage Analytics (`core/analytics.py`)
- [x] **Inference Engine** (`core/inference_engine.py`) - *Real llama-cpp-python integration*
- [x] **Python-Rust Bridge** (`core/bridge.py`) - *JSON-RPC over STDIO*
- [x] CLIP Protocol (`core/clip_protocol.py`)
- [x] Workflow Engine (`core/workflow_engine.py`)
- [x] Disaster Recovery (`core/disaster_recovery.py`)
- [x] Quality Enhancers (`core/quality_enhancers.py`)
- [x] MCP Host (`tools/mcp_host.py`)

### User Interface (Rust/Tauri + Svelte) - **SOURCE READY**
- [x] Rust Backend Structure (`src-tauri/`)
- [x] Svelte Frontend Components (`src/`)
- [x] Build Script (`build.sh`)
- [ ] *Compilation required on local machine*

### Documentation
- [x] Comprehensive Plan (`plan.md`)
- [x] Open Issues & Next Steps (`open_issues.md`)
- [x] Rust Build Instructions (`README_RUST.md`)

## 🚀 Quick Start

### Development Mode (Python Only)
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python main.py
```

### Production Build (Requires Rust & Node.js)
```bash
./build.sh
```

## 📦 Features

- **Multi-Layer Memory**: LMDB-based temporal storage (Hourly/Daily/Weekly/Monthly/Yearly)
- **Tool System**: Extensible registry with Read/Write/Edit/Search capabilities
- **Security**: Native OS sandboxing without Docker by default
- **Inference**: Direct llama.cpp integration for local models
- **Extensibility**: MCP support and CLIP protocol for external agent communication
