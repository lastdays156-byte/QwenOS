# QwenOS - Open Issues & Implementation Notes

## Critical Issues Requiring Human Decision

### 1. Rust/Tauri Backend Implementation
- **Status**: Cannot implement in Python-only environment
- **Issue**: The UI architecture requires Tauri v2 (Rust) for performance, but this environment only supports Python
- **Required Action**: 
  - Set up Rust toolchain (`rustup`, `cargo`)
  - Initialize Tauri project with `create-tauri-app`
  - Implement native bindings for LMDB, llama.cpp, and system sandboxing
- **Temporary Solution**: Created Python prototypes for logic validation, but production code needs Rust rewrite

### 2. Native Sandboxing Implementation
- **Status**: Partial implementation only
- **Issue**: Cross-platform sandboxing requires OS-specific system calls:
  - Linux: namespaces, cgroups, seccomp-bpf
  - Windows: Job Objects, AppContainer, Restricted Tokens
  - macOS: Seatbelt Sandbox, Code Signing Entitlements
- **Required Action**: Implement platform-specific Rust modules for each OS
- **Current State**: Python mockups created, but not production-ready

### 3. llama.cpp + TOM llama.cpp Integration
- **Status**: Design complete, implementation pending
- **Issue**: Requires compiling custom C++ fork with:
  - CPU offloading support
  - TurboQuant integration
  - Multi-Token Prediction (MTP)
- **Required Action**: 
  - Fork llama.cpp repository
  - Merge TOM optimizations
  - Create Python bindings via `ctypes` or `cffi`
  - Or implement Rust bindings for Tauri

### 4. LMDB Performance Tuning
- **Status**: Basic structure created
- **Issue**: Production LMDB requires careful tuning of:
  - `map_size` (pre-allocate database size)
  - `max_dbs` (number of named databases)
  - `max_readers` (concurrent reader limit)
- **Required Action**: Benchmark and optimize based on expected workload

### 5. MCP Server Ecosystem
- **Status**: Protocol design complete
- **Issue**: No existing MCP servers available for testing
- **Required Action**: 
  - Create reference MCP server implementations
  - Test discovery and tool registration protocols
  - Validate OAuth flow with real services (YouTube, Patreon)

### 6. Security Review Required
- **Critical**: The unrestricted read access to host filesystem needs security audit
- **Concern**: Potential for data exfiltration if agent is compromised
- **Recommendation**: Implement additional logging and anomaly detection

## Implementation Progress Summary

### Completed (Python Prototypes)
- ✅ Project structure and directory layout
- ✅ LMDB wrapper classes with tiered memory architecture
- ✅ Chroma DB integration for semantic search
- ✅ Document management system with versioning
- ✅ Tool registry and base tool implementations (read, write, edit, search)
- ✅ Token approximation utilities
- ✅ Context window management logic
- ✅ Event bus pattern for UI-backend communication
- ✅ Error handling and propagation chain
- ✅ Configuration management system

### Partially Implemented
- 🔄 Inference engine interface (needs C++ bindings)
- 🔄 Sandboxing layer (needs OS-specific code)
- 🔄 Model downloader (needs async HTTP with resume support)
- 🔄 CLI interoperability protocol (needs STDIN/STDOUT handlers)

### Not Started (Requires Non-Python Technologies)
- ❌ Tauri UI application (Rust + Svelte/SolidJS)
- ❌ Native system sandboxing (OS-specific APIs)
- ❌ Custom llama.cpp build with TOM optimizations
- ❌ Real-time context monitoring widget
- ❌ Language pack hot-reload system

## Next Steps for Human Developer

1. **Set Up Development Environment**
   ```bash
   # Install Rust
   curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
   
   # Install Node.js for frontend
   # Install Tauri CLI
   cargo install create-tauri-app
   
   # Clone and build custom llama.cpp
   git clone <your-fork-url>
   cd llama.cpp && make
   ```

2. **Review Python Prototypes**
   - Validate logic in `/workspace/qwenos/core/`
   - Test LMDB operations in `/workspace/qwenos/memory/lmdb/`
   - Verify tool registry in `/workspace/qwenos/tools/registry/`

3. **Prioritize Rust Implementation**
   - Start with Tauri app skeleton
   - Implement LMDB bindings in Rust
   - Port critical Python logic to Rust for performance

4. **Security Audit**
   - Review sandboxing implementation
   - Test permission boundaries
   - Validate credential vault encryption

5. **Performance Testing**
   - Benchmark LMDB vs SQLite for your workload
   - Test model loading times with large files (70GB+)
   - Measure UI responsiveness under load

## File Organization Note

All Python prototypes are located in `/workspace/qwenos/` with the following structure:
- `core/` - Main application logic
- `memory/` - Database wrappers and caching
- `tools/` - Tool implementations and registry
- `models/` - Inference engine interfaces
- `config/` - Configuration management
- `tests/` - Unit tests and validation scripts

Production code should mirror this structure but use Rust for performance-critical paths.

---
*Last updated: Implementation session started. Human review required for next phase.*
