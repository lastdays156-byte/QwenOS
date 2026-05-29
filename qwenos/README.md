# QwenOS - Open Source AI Agent Operating System

**Status**: Python Prototype Phase - Production requires Rust/Tauri implementation

QwenOS is a truly BYOK (Bring Your Own Key), open-source, reliable alternative to other agent platforms. It provides a comprehensive operating system for AI agents with advanced memory management, tool integration, and security features.

## ⚠️ Important Notes

- **This is a Python prototype** for logic validation and testing
- **Production implementation requires Rust/Tauri** for the UI backend (see plan.md Section 16.12)
- **Custom llama.cpp build needed** with TOM optimizations for inference engine
- **Cross-platform sandboxing** requires OS-specific native code

## Features

### Memory Management
- Multi-layer LMDB architecture (base → hourly → daily → weekly → monthly → yearly)
- Chroma DB integration for semantic search
- Automatic context compaction and summarization
- Document management with versioning
- Search result caching to prevent redundant API calls

### Tool System
- Base tools: read, write, edit, search, websearch
- Full and target modes for precise file operations
- MCP (Model Context Protocol) support for external integrations
- Tool registry with Markdown documentation for AI consumption
- Human approval workflows for sensitive operations

### Security
- Native OS sandboxing (Linux namespaces, Windows Job Objects, macOS Seatbelt)
- Workspace isolation with configurable access policies
- Credential vault with AES-256-GCM encryption
- Unrestricted host read access (configurable)
- Write/execute restricted to workspace by default

### Agent Management
- Multi-agent support with per-agent tool permissions
- Project-based organization
- Task execution tracking and logging
- Context window monitoring

## Installation (Prototype)

```bash
# Install Python dependencies
pip install -r requirements.txt

# Run the prototype
cd qwenos
PYTHONPATH=. python core/engine.py
```

## Project Structure

```
qwenos/
├── config/              # Configuration management
│   └── config_manager.py
├── core/                # Core engine and orchestration
│   └── engine.py
├── memory/              # Memory systems
│   └── lmdb/
│       └── tiered_memory.py
├── tools/               # Tool registry and implementations
│   └── registry/
│       └── tool_registry.py
├── models/              # Inference engine interfaces (TODO)
├── skills/              # Skill management (TODO)
├── ui/                  # Tauri UI (requires Rust)
├── docs/                # Documentation
├── tests/               # Unit tests
├── plan.md              # Complete system specification
├── open_issues.md       # Known issues and next steps
└── requirements.txt     # Python dependencies
```

## Usage Example

```python
from core.engine import create_qwenos

# Initialize QwenOS
with create_qwenos() as os:
    # Create an agent with specific tool permissions
    agent = os.create_agent(
        agent_id="coding_agent",
        allowed_tools=["read", "write", "edit", "search"],
        project_id="my_project"
    )
    
    # Execute a task
    result = await os.execute_task(
        agent_id="coding_agent",
        task="Refactor the main module",
        context={"file": "main.py"}
    )
    
    # Check context window status
    context = os.get_context_window_status()
    print(f"Context usage: {context['used_tokens']}/{context['total_context']}")
```

## Configuration

Create `qwenos_config.json` to customize:

```json
{
  "model": {
    "engine_type": "llama_cpp",
    "context_size": 8192,
    "gpu_layers": -1,
    "download_dir": "/path/to/models"
  },
  "memory": {
    "lmdb_map_size": 10737418240,
    "compaction_threshold_tokens": 200
  },
  "security": {
    "workspace_root": "/path/to/workspace",
    "allow_host_read": true,
    "require_approval_write": true
  }
}
```

## Next Steps

See [open_issues.md](open_issues.md) for:
- Critical implementation gaps
- Required Rust/Tauri setup
- Custom llama.cpp build instructions
- Security audit requirements

## Roadmap

1. ✅ Python prototype for core logic
2. ⏳ Rust/Tauri UI implementation
3. ⏳ Custom llama.cpp integration
4. ⏳ Native sandboxing modules
5. ⏳ MCP server ecosystem
6. ⏳ Community language packs
7. ⏳ Plugin marketplace

## License

Open Source - Community-driven development

## Contributing

This project welcomes contributions! See plan.md for complete specifications.

---

**Note**: For production deployment, refer to plan.md Sections 16.12 (Performance Optimization) and 20-22 (Testing, DX, Disaster Recovery).
