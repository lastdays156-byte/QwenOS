# QwenOS Execution Plan

## Project Overview
QwenOS is an AI-centric operating system framework built around Qwen models, featuring autonomous task execution, multi-layer memory management, tool orchestration, and workflow automation.

---

## 1. Memory Management System

### 1.1 Architecture Overview
**Multi-Layer Database Structure:**
- **Base Layer (LMDB):** Raw chat history, tool usage logs, action histories with full fidelity.
  - *Why LMDB?* Replaces SQLite for base storage. Since Chroma handles semantic search, we only need microsecond key-value lookups and massive write throughput for appending logs. LMDB's memory-mapped architecture offers ~100x faster reads and significantly lower write latency than SQLite.
  - *Data Format:* Key = `UUID`, Value = `Compressed JSON Blob`.
- **Hourly Layer (LMDB):** Summaries of agent activities and messages per hour.
- **Daily Layer (LMDB):** Daily aggregated summaries.
- **Weekly Layer (LMDB):** Weekly consolidated summaries.
- **Monthly Layer (LMDB):** Monthly overview summaries.
- **Yearly Layer (LMDB):** Annual strategic summaries.

**Chroma DB Integration:**
- Contains only essential semantic embeddings from each layer.
- Each entry points to corresponding LMDB keys (UUIDs).
- Enables fast semantic search before drilling into detailed records.
- Bidirectional linking: LMDB entries reference Chroma IDs and vice versa.

**Cross-Layer Referencing:**
- Each summary entry stores pointers (UUIDs) to all lower-layer entries used in its creation.
- Enables traceability from yearly summaries down to individual actions.
- Supports progressive detail retrieval when information degradation is unacceptable.

**Data Flow:**
Query -> Chroma DB (Semantic Search) -> Returns LMDB Keys -> LMDB (Zero-Copy Fetch) -> Context Injection.

### 1.2 Context Window Management
**Dynamic Monitoring:**
- Track available context window size for the active Qwen model
- Auto-detect Qwen model version (1, 2, 3, etc.) for tokenizer selection
- Real-time token counting using integrated Qwen tokenizer databases

**Compaction Trigger Logic:**
- Default threshold: 200 tokens remaining
- Configurable per-model thresholds based on task complexity
- Compaction process:
  1. Identify oldest non-pinned context entries
  2. Generate summary for hourly layer
  3. Store summary in LMDB with references (UUIDs) to compacted entries
  4. Create/embed essential parts in Chroma DB
  5. Remove raw entries from active context
  6. Preserve last prompt uncompressed for continuity

**Context Pinning System:**
- Active task contexts are pinned against compaction
- Automatic unpinning after task completion or timeout (default: 10 minutes)
- Manual pin/unpin commands available for critical operations

### 1.3 RAG Pipeline
**Retrieval Process:**
1. User query/task received
2. Qwen3-Reranker-0.6B processes query against Chroma DB
3. Top-k relevant entries retrieved with confidence scores
4. Related lower-layer entries fetched via stored pointers if needed
5. Injected into prompt within token budget

**Direct Query Fallback:**
- Large Qwen model can request direct database queries when context insufficient
- Query sandbox with rate limiting (default: 5 queries/minute)
- Template-based safe querying to prevent injection attacks
- Full audit logging of all direct queries

### 1.4 Evaluation & Refinements

**Strengths:**
- Hierarchical storage provides exponential reduction in long-term storage needs
- Proactive context management prevents overflow without user intervention
- Hybrid retrieval combines semantic search speed with exact record access
- Full traceability maintains accountability across all abstraction layers
- Temporal awareness supports different time-scale reasoning
- Information degradation is acceptable due to layer-below querying capability
- Qwen-native design ensures optimal model compatibility

**Identified Challenges & Solutions:**

| Challenge | Proposed Solution | Implementation Detail |
|-----------|------------------|----------------------|
| **Information Loss Accumulation** | Entity preservation validation | Two-pass summarization: first extract critical entities (names, dates, IDs, goals), then generate summary ensuring 80%+ entity retention. Validation rejects summaries failing threshold. |
| **Performance Overhead** | Asynchronous write queue | Priority-based batching: High (immediate queries), Medium (summarization), Low (archival). Batch sizes: 25 LMDB entries, 20 Chroma embeddings. Writes occur during idle cycles. |
| **Fixed Threshold Limitations** | Adaptive threshold calculation | Formula: `threshold = base_threshold * task_complexity_factor * urgency_multiplier`. Task complexity derived from historical token usage patterns. |
| **Cross-Layer Reference Complexity** | Materialized path indexing | Use hierarchical paths (e.g., `2024/03/12/14`) in both databases. Single query retrieves entire branch. Cache frequently accessed paths in Redis. |
| **Security Risks in Direct Queries** | Query sandbox with intent classification | Classify query intent before execution. Allow only read-only templates. Rate limit per session. Require confirmation for cross-layer queries. |
| **Model Dependency** | Tokenizer registry with fallback chain | Singleton pattern supporting all Qwen variants. Fallback: exact model → same Qwen family → default Qwen tokenizer. YAML config for model-to-tokenizer mapping. |
| **Summary Quality Variance** | Iterative refinement loop | Generate summary → validate against source → identify missing critical info → regenerate with focused prompt. Max 3 iterations before accepting. |

**Implementation Priorities:**
1. Core LMDB schema with cross-layer referencing (Week 1)
2. Chroma DB integration with embedding pipeline (Week 1)
3. Qwen tokenizer registry and context monitoring (Week 2)
4. Compaction engine with pinning system (Week 2)
5. RAG pipeline with Qwen3-Reranker integration (Week 3)
6. Query sandbox and security layer (Week 3)
7. Performance optimization (async writes, caching) (Week 4)

**Configuration Options:**
- Token approximator selection per Qwen model series
- Compaction threshold overrides per task type
- Summary retention policies (how many hourly/daily/weekly to keep)
- Chroma DB embedding dimension and distance metric selection
- Rate limiting parameters for direct queries

---

### 1.5 Document Memory System (Hard Facts Store)

**Architecture Overview:**
Separate filesystem-based document storage for immutable facts, knowledge base articles, and reference materials. Inspired by Obsidian's markdown file approach. Operates independently from temporal memory layers to avoid latency and sharding complexity.

**Core Principles:**
- **Immutability:** Documents represent hard facts that rarely change
- **Separation:** Physical filesystem storage distinct from LMDB/Chroma conversational memory
- **Direct Access:** Filesystem operations for zero database overhead
- **Markdown Native:** Primary format for human readability and Git compatibility
- **Linking Support:** Wiki-style internal links (`[[document-name]]`)

**Storage Structure:**
```
/documents/
├── knowledge/          # Domain knowledge, technical specifications
├── procedures/         # SOPs, step-by-step guides, runbooks
├── references/         # API documentation, code snippets, configurations
├── personal/           # User profiles, preferences, contacts
└── projects/           # Project-specific documentation
```

**Indexing Strategy:**
- **Metadata Index (LMDB):** Lightweight key-value store storing path, title, tags, created/modified dates, word count, hash, validity_status, expiration_date, source_url. Key = `document_path`, Value = `JSON metadata blob`.
- **Semantic Index (Chroma DB - Optional):** Document-level embeddings (not chunked) for semantic search
- **Full-Text Search (Elasticsearch Lite / Whoosh):** Keyword search within document contents (replaces SQLite FTS5 for better performance)
- **Link Graph:** Track inter-document references for navigation and impact analysis

**Retrieval Pipeline:**
1. Query classification: document lookup vs. conversational memory
2. Hybrid search: keyword (metadata index) + semantic (optional Chroma)
3. Ranking: Qwen3-Reranker-0.6B scores retrieved documents against query
4. Context injection: full document or relevant sections into prompt
5. Citation tracking: maintain source references for hallucination prevention

**Document Operations:**
- Create: Natural language or template-based creation
- Update: Versioned updates with changelog tracking
- Delete: Soft delete with archive capability (hard delete for expired volatile content)
- Link: Create/edit wiki-style internal links
- Tag: Add/remove organizational tags
- Export: Convert to PDF, HTML, or other formats

**Human Input Integration:**
- **Chat Interface Drop:** User drops file in chat → Qwen classifier auto-categorizes → Store in appropriate folder → Index immediately → Notify user of location
- **Project Folder Drop:** Monitor project directories → Trigger re-indexing on new files → Auto-categorize based on content and folder context
- **Manual Override:** Commands available for recategorization, tag editing, metadata correction
- **Bulk Import:** Directory scan with batch categorization and duplicate detection

**Search Engine Integration:**
- **Web Scraping Pipeline:** Browsing tool submits scraped content → Validity classifier (Qwen-based) assigns content_type and validity_score
- **Volatile Content Detection:** Identify sales, limited-time offers, perishable info, time-sensitive posts → Mark with expiration_timestamp
- **Permanent Content:** Evergreen information (documentation, tutorials, reference data) → Store indefinitely
- **Auto-Deletion Job:** Daily cron job scans for expired documents → Delete file → Log deletion event in LMDB memory layer (timestamp, reason, original_url, content_summary) → Agent can query logs to inform users "That piece of info expired on [date] and is no longer valid"
- **Validity Categories:** 
  - `permanent`: No expiration
  - `long_term`: 1+ year validity (research, documentation)
  - `medium_term`: 1-12 months (market analysis, product specs)
  - `short_term`: Days to weeks (news, announcements)
  - `volatile`: Hours to days (sales, flash events, social media posts)

**MCP/Tool Integration Point:**
- **API Endpoints:** Defined interface for browsing tools to submit scraped content
- **Metadata Schema:** Standardized fields (source_url, scrape_timestamp, content_type, validity_score, expiration_hint, extracted_entities)
- **Async Queue:** Non-blocking processing for incoming web content with priority levels
- **Feedback Loop:** Tools can query document store to avoid re-scraping existing content

**Integration Points:**
- Memory System: Cross-references between documents and temporal memory entries
- Tool System: Tools can reference documents (e.g., "check API doc")
- Workflow System: Workflows read/write documents during execution
- Security Layer: Per-document or per-folder access control

**Performance Optimizations:**
- Lazy loading: Load content only when explicitly needed
- In-memory caching: LRU cache for frequently accessed documents
- Background indexing: Async metadata and semantic index updates
- Batch operations: Bulk import/export capabilities

**Evaluation: Pros & Cons**

| Pros ✅ | Cons ❌ |
|---------|---------|
| Zero latency for create/edit (direct filesystem writes) | No built-in concurrency control (requires file locking) |
| Human-readable format enables manual editing and Git versioning | Limited query capabilities vs. structured databases |
| Clear separation reduces database complexity | Scaling to 100k+ documents requires optimization |
| Natural fit for knowledge management (Obsidian, Logseq patterns) | Backup must handle filesystem, not just database dumps |
| Easy backup/sync (just copy files) | External modifications can cause inconsistency |
| Volatile content auto-cleanup keeps knowledge base fresh | Deletion logging adds write overhead to memory database |
| Multi-source ingestion (chat, folders, web) unified in one system | Validity classification accuracy depends on Qwen model performance |

**Refinements & Solutions:**

| Challenge | Solution | Implementation Approach |
|-----------|----------|------------------------|
| **Concurrency Control** | Advisory file locking | Use `fcntl` (Unix) or `msvcrt` (Windows). Add timeout/retry logic. Status indicator for locked docs. Stale lock detection. |
| **Limited Query Power** | Hybrid query engine | Combine Whoosh/Elasticsearch Lite (keyword) + Chroma (semantic). Query routing: simple→FTS, complex→semantic. Boolean operators, field searches (title:, tag:). Result caching with TTL. |
| **Scalability** | Partitioning + optimization | Partition by first-level folder. Background metadata compaction. Memory-mapped files for random access. Pagination for 100+ results. |
| **Consistency** | Change detection guards | File watcher for external modifications. Hash-based integrity check on load. Auto re-indexing on change detection. Comprehensive audit log. |
| **Version Control** | Optional Git integration | Auto-init Git in /documents. Auto-commit on save with meaningful messages. Branch support for experimental docs. Diff view for version comparison. |
| **Duplicate Detection** | Content hashing + similarity check | SHA-256 hash for exact duplicates. Embedding similarity for near-duplicates. Prompt user before storing duplicate with merge option. |
| **Validity Classification** | Multi-stage Qwen pipeline | Stage 1: Content type classification. Stage 2: Expiration hint extraction. Stage 3: Confidence scoring. Low-confidence items flagged for human review. |
| **Search Result Caching & Reuse** | Persistent search log with direct referencing | Store query_text, timestamp, urls_found[], selected_urls[], content_summary, and full page content (compressed). AI can query past searches by topic or reference specific results without re-fetching. Search tool checks cache before executing new queries. Eliminates 40-60% redundant operations. |
| **Automated Subject Registry** | Subject-based URL tracking with Bloom filter | Auto-categorize URLs by subject using Qwen classification. Pre-filter search engine results against registry to exclude already-processed URLs. Track status (processed/expired/review). Prevents re-scraping and enables freshness prioritization. |

**Implementation Priorities:**
1. Filesystem structure and basic CRUD operations (Week 1)
2. LMDB metadata index with Whoosh FTS (Week 1)
3. File locking mechanism (Week 2)
4. Hybrid search pipeline with reranker (Week 2)
5. Human input pipeline (chat drop, folder monitoring) (Week 3)
6. Search engine integration + validity classifier (Week 3)
7. Auto-deletion job + expiration tracking (Week 4)
8. MCP/tool API endpoints + async queue (Week 4)
9. Link graph tracking and navigation (Week 5)
10. Optional Chroma semantic index (Week 5)
11. **Search result caching & reuse system** (Week 5)
12. **Automated subject registry with Bloom filter** (Week 6)
13. Git integration module (Week 6)
14. Performance optimizations (caching, batching) (Week 7)

---

### 1.6 Memory Health & Operational Reliability

**Focus**: Ensuring long-term system stability, data integrity, and user trust through proactive maintenance and compliance features.

#### Components
- **Integrity Monitor**: Weekly automated scans validating bidirectional references between layers; detects orphaned entries, broken pointers, and summary drift. Auto-repairs where possible or flags for manual review.
- **User-Controlled Pruning**: Granular deletion commands (`/forget [subject]`, `/purge [date_range]`) allowing users to remove sensitive data while maintaining structural integrity of remaining layers.
- **Usage Analytics Dashboard**: Real-time metrics on storage growth per layer, compaction frequency, cache hit rates, and token savings from search reuse. Provides optimization recommendations.
- **Cross-Session Persistence**: Session state snapshots capturing active task context, pinned entities, and recent interaction patterns. Restores full continuity when users return after extended absences.
- **Overflow Protection**: Hard storage limits with graceful degradation strategies (e.g., aggressive compaction, temporary read-only mode) preventing system crashes during edge cases.

#### Evaluation
| Pros | Cons |
|------|------|
| Prevents silent data corruption over months of operation | Adds background processing overhead |
| Empowers users with GDPR-compliant data control | Requires careful UI design to prevent accidental data loss |
| Data-driven optimization reduces operational costs | Dashboard development adds initial complexity |
| Eliminates "where were we?" friction in long-running projects | Snapshot storage increases baseline memory usage |
| Guarantees system availability even under extreme load | Degradation modes require thorough testing |

#### Solutions
- Schedule integrity checks during low-activity periods using incremental validation
- Implement soft-delete with 30-day recovery window before permanent purging
- Build dashboard as optional module with REST API for external monitoring tools
- Compress session snapshots using delta encoding to minimize storage impact
- Define clear escalation paths: warning → compaction → read-only → emergency archive

#### Implementation Timeline
- Week 9: Integrity monitor core logic + repair algorithms
- Week 10: User pruning interface + audit logging
- Week 11: Analytics dashboard MVP + alerting system
- Week 12: Session persistence + overflow protection protocols

---

### 1.7 Long-Horizon Task Fidelity & Anti-Drift Mechanisms

**Focus**: Maintaining high data fidelity and preventing context drift during complex, multi-day tasks through specialized tracking and validation.

#### Components
- **Task Anchor System**: Persistent identifiers for long-running tasks that pin critical context across compaction cycles, ensuring core objectives never get summarized away.
- **Drift Detection Engine**: Compares current task execution against original intent using embedding similarity; triggers alerts when divergence exceeds threshold.
- **Fidelity Checkpoints**: Mandatory validation points at task milestones where AI confirms understanding matches user expectations before proceeding.
- **Historical Replay Mode**: Ability to reconstruct exact context state from any previous checkpoint for debugging or course correction.
- **Multi-Turn Consistency Validator**: Monitors logical consistency across hundreds of interactions, flagging contradictions in real-time.

#### Evaluation
| Pros | Cons |
|------|------|
| Eliminates goal drift in week-long autonomous operations | Requires additional embedding computations |
| Catches subtle misunderstandings before they compound | Checkpoint interruptions may slow rapid iteration |
| Enables precise post-mortem analysis of task failures | Replay mode demands significant storage for full state snapshots |
| Builds user trust through transparent consistency tracking | Validator logic adds complexity to core interaction loop |
| Supports complex multi-step workflows without supervision | Anchor management requires careful lifecycle handling |

#### Solutions
- Use lightweight embedding models for continuous drift monitoring, reserving heavy models for checkpoints
- Make checkpoints configurable per task criticality level (high/medium/low)
- Store replay states differentially to minimize storage overhead
- Integrate validator into existing compaction pipeline to share computational resources
- Implement automatic anchor expiration based on task completion signals

#### Implementation Timeline
- Week 13: Task anchor infrastructure + pinning logic
- Week 14: Drift detection algorithms + alerting system
- Week 15: Checkpoint framework + user confirmation flows
- Week 16: Replay engine + consistency validator integration

---

## 2. Tools & Integration System

### 2.1 Sandboxing & Security Architecture

**Core Principle:**
- **Read Access:** AI has unrestricted read access to the entire host machine filesystem (`/`, `/home`, `/Users`, `C:\`, etc.).
- **Write/Execute Access:** Restricted strictly to the QwenOS workspace directory (`/workspace/qwen_os_data`) by default.
- **External Actions:** Any action outside the workspace (system modifications, network calls, API interactions, installing packages) requires explicit human permission via approval gates.

**Design Philosophy**: Native OS-level isolation without Docker by default, addressing Windows resource overhead and virtual disk configuration issues. Docker available as optional backend via settings for users who prefer containerization.

**Native Sandboxing Layers**:

| OS | Process Isolation | Filesystem Control | Network Control | Capability Restrictions |
|----|------------------|-------------------|-----------------|------------------------|
| **Linux** | namespaces (PID, user), cgroups | mount namespaces, read-only bind mounts | network namespace, iptables rules | seccomp-bpf, POSIX capabilities drop |
| **Windows** | Job Objects, Restricted Tokens | AppContainer, Integrity Levels | Windows Firewall API, network restrictions | Token privileges removal, UI access denial |
| **macOS** | Seatbelt Sandbox profiles | sandbox-exec rules, SIP | pfctl firewall, network extension | Code signing entitlements, syscall filtering |

**Unified SandboxManager**:
- **OS Detection**: Auto-detect host OS and select appropriate native primitives
- **Profile System**: Predefined security profiles (Minimal, Standard, Strict) with escalating restrictions
- **Virtual Workspace**: Per-session isolated directory with controlled host filesystem access
  - Full read access to host filesystem mounted read-only
  - Write access limited to `/workspace/qwen_os_data` with overlay filesystem
- **Network Policies**: 
  - Outbound connections blocked by default
  - Whitelist-based access for approved tools/APIs
  - Per-connection approval prompts for new domains
- **Resource Limits**: CPU, memory, disk I/O quotas enforced via native mechanisms
- **Fallback Chain**: Graceful degradation if advanced features unavailable (e.g., no seccomp → stricter capability dropping)

**Security Enforcement**:
- **Capability-Based Access Control**: Tools declare required permissions; denied by default, explicitly granted
- **Approval Gates**: Human-in-the-loop for sensitive actions (file writes outside workspace, network calls, credential access, system modifications)
- **Audit Logging**: Complete record of all tool executions, system calls, access attempts, and permission grants
- **Escape Detection**: Monitor for sandbox evasion techniques; terminate and alert on suspicious behavior
- **Credential Vault**: Encrypted storage for OAuth tokens, API keys (never exposed directly to AI; injected at runtime by SandboxManager)

**Docker Optional Backend**:
- Settings toggle: `use_docker_sandbox: false` (default) vs `true`
- When enabled: Lightweight container with minimal base image, volume mounts for workspace
- Addresses Windows concerns: No automatic VM creation, manual data directory configuration, resource limit controls
- Use cases: Users needing maximum isolation, CI/CD environments, multi-tenant deployments

**Implementation Priorities**:
1. OS abstraction layer with primitive detection (Week 7)
2. Native sandbox wrappers for Linux/Windows/macOS (Week 8)
3. Profile system and configuration management (Week 8)
4. Virtual workspace and filesystem virtualization (Week 9)
5. Network control integration (Week 9)
6. Audit logging and monitoring dashboard (Week 10)
7. Docker backend option with settings integration (Week 10)
8. Escape detection and emergency shutdown protocols (Week 11)

---

*Note: This document will be updated as implementation progresses. Each section below will follow similar detailed structure without code snippets.*

---

## 2. MCP Integration & Tool Ecosystem

### Architecture Overview
- **Goal**: Enable seamless integration of Model Context Protocol (MCP) servers with minimal user effort
- **User Experience**: Single-field interface where users paste GitHub repository URLs to automatically download, configure, and activate MCP servers
- **Security Model**: Sandboxed execution with capability-based access control (see Section 2.2)

### Automated MCP Installation Pipeline
1. **URL Parsing & Validation**
   - Accept GitHub URLs (e.g., `https://github.com/org/mcp-server`)
   - Validate repository structure for MCP compliance (`mcp.json` or `package.json` with MCP keywords)
   - Check compatibility with QwenOS version

2. **Automatic Download & Setup**
   - Clone repository to isolated `/mcp-servers/{server-name}` directory
   - Detect language/runtime (Node.js, Python, Rust, etc.)
   - Auto-install dependencies in sandboxed environment
   - Generate default configuration template

3. **Credential Management Integration**
   - Scan MCP server manifest for required OAuth scopes/API keys
   - Trigger secure credential flow:
     - Redirect user to platform authorization (YouTube, Patreon, etc.)
     - Receive callback with authorization code
     - Exchange code for tokens via secure backend proxy
     - Store encrypted tokens in Credential Vault (Section 2.2)
   - Inject credentials into MCP server runtime without exposing to AI agent

4. **Dynamic Tool Registration**
   - Start MCP server in sandboxed process
   - Discover available tools via MCP handshake protocol
   - Register tools with QwenOS tool registry
   - Generate natural language descriptions for AI discovery
   - Map tool permissions to capability tiers (read-only, write, admin)

5. **Lifecycle Management**
   - Hot-reload support for server updates
   - Health monitoring with automatic restart on failure
   - Version tracking with rollback capability
   - Usage analytics per MCP server

### Authentication Flow Design
- **OAuth 2.0 Proxy Service**: Lightweight internal service handles all OAuth flows
  - Maintains client secrets securely (never exposed to AI or MCP servers)
  - Implements PKCE (Proof Key for Code Exchange) for enhanced security
  - Supports multiple platforms: Google (YouTube), Patreon, GitHub, Discord, etc.
- **Token Refresh Daemon**: Automatically refreshes expiring tokens
- **Scoped Permissions**: Users grant minimal required scopes per MCP server
- **Revocation Interface**: One-click token revocation per platform/server

### Security Considerations
- MCP servers run in isolated sandboxes (Section 2.2)
- No direct filesystem access outside designated `/mcp-servers` directory
- Network access restricted to whitelisted domains per server
- Input/output validation on all tool calls
- Audit logging of all MCP server activities
- User approval required for first-time use of sensitive tools (write/delete operations)

### User Interface Components
- **MCP Marketplace**: Browse curated list of verified MCP servers
- **Install Dialog**: Simple text field for GitHub URL + "Install" button
- **Configuration Wizard**: Step-by-step OAuth setup for required platforms
- **Server Dashboard**: View active servers, resource usage, logs, and toggle on/off
- **Permission Manager**: Granular control over what each MCP server can access

### Implementation Phases
- **Phase 1** (Weeks 17-18): Core installation pipeline + basic GitHub cloning
- **Phase 2** (Weeks 19-20): OAuth proxy service + credential vault integration
- **Phase 3** (Weeks 21-22): Dynamic tool registration + AI discovery layer
- **Phase 4** (Weeks 23-24): UI components + marketplace curation
- **Phase 5** (Weeks 25-26): Advanced features (hot-reload, analytics, rollback)

### Pros ✅
- Zero-config installation from GitHub URLs
- Secure credential handling without AI exposure
- Automatic dependency management across languages
- Dynamic tool discovery reduces manual configuration
- Sandboxed execution prevents malicious server impact

### Cons ❌
- Complexity in supporting multiple runtimes (Node, Python, Rust, etc.)
- OAuth flow requires maintaining client apps for each platform
- Potential for broken MCP servers if upstream changes
- Initial setup overhead for OAuth app registrations
- Debugging distributed tool failures can be challenging

### Refinements Needed 🔧
- Implement MCP server verification/signing to prevent malicious servers
- Add timeout limits on tool execution to prevent hangs
- Create fallback mechanism when OAuth platforms change APIs
- Build testing framework for MCP server compatibility
- Develop rate limiting per MCP server to prevent abuse

---

## 2.2 Sandboxing & Security Architecture

### Core Security Principles
- **Read Access**: AI agent can read any file on host machine (no restrictions)
- **Write/Execute Access**: Restricted strictly to `/workspace` (QwenOS root directory)
- **External Actions**: Require explicit human permission before execution
- **Network Access**: Whitelist-based with per-tool granularity

### Native OS Sandboxing (Default)
Uses operating system-native primitives for isolation without Docker:

**Linux Implementation:**
- User namespaces for UID/GID isolation
- Mount namespaces to restrict filesystem view
- Network namespaces with custom firewall rules (iptables/nftables)
- seccomp-bpf profiles to filter dangerous syscalls
- cgroups v2 for resource limits (CPU, memory, I/O)

**Windows Implementation:**
- Job Objects for process group isolation
- AppContainer for capability restriction
- Integrity Levels (Low/Medium) for privilege separation
- Restricted Tokens to remove dangerous privileges
- Windows Firewall API for network control

**macOS Implementation:**
- Seatbelt Sandbox profiles (`sandbox_exec`)
- Code Signing Entitlements for capability declaration
- System Integrity Protection (SIP) awareness
- Application Firewall for network restrictions
- Resource limits via `launchd` or `ulimit`

### Unified SandboxManager
Abstracts OS-specific implementations behind common interface:
- Automatic OS detection and profile selection
- Profile templates for different tool categories (read-only, network, file-write)
- Dynamic policy generation based on tool requirements
- Fallback to less restrictive mode if native features unavailable (with warning)

### Filesystem Virtualization
- **Virtual Workspace**: Each tool sees `/workspace` as its root
- **Redirected Paths**: Attempts to access outside paths are blocked or redirected
- **Copy-on-Write**: Modifications to host files create copies in workspace
- **Ephemeral Layers**: Temporary filesystem layers discarded after tool execution

### Network Control
- **Default Deny**: All outbound traffic blocked unless explicitly allowed
- **Whitelist Management**: Per-MCP-server domain whitelists
- **DNS Isolation**: Custom DNS resolution to prevent DNS rebinding attacks
- **Connection Tracking**: Log all network connections with timestamps and destinations

### Process Isolation
- **Low-Privilege Execution**: Tools run as dedicated low-privilege user/group
- **Resource Limits**: CPU time, memory, file descriptors capped per tool
- **No Inter-Process Communication**: Prevent tools from communicating with each other
- **Signal Handling**: Block dangerous signals (SIGKILL, SIGSTOP) from reaching host

### Capability-Based Access Control
- **Tier 1 (Read-Only)**: File read, database query, web search (auto-approved)
- **Tier 2 (Write)**: File create/modify, database insert/update (user confirmation once per session)
- **Tier 3 (Admin)**: External API calls, payments, deletions (explicit confirmation per action)
- **Dynamic Escalation**: Tools can request elevated permissions with user prompt

### Credential Vault
- **Encryption**: AES-256-GCM encryption at rest
- **Access Control**: Credentials never exposed to AI agent or MCP servers directly
- **Injection Mechanism**: Credentials injected as environment variables at runtime
- **Rotation Support**: Automatic token refresh without AI involvement
- **Audit Trail**: Log all credential usage with timestamps and purpose

### Optional Docker Backend
- **Configuration Toggle**: Enable via settings for users who prefer containerization
- **Not Default**: Disabled by default due to Windows resource usage and virtual disk complexity
- **Use Cases**: Advanced users needing stronger isolation or specific runtime environments
- **Integration**: Same SandboxManager interface, different backend implementation

### Permission Request Flow
1. Tool attempts action requiring permission
2. SandboxManager intercepts and checks capability tier
3. If approval needed, pause execution and notify user
4. User reviews action details in UI (what, why, potential impact)
5. User approves/denies with optional "remember choice"
6. Execution resumes or aborts based on decision
7. Action logged in audit trail

### Implementation Timeline
- **Weeks 17-18**: Core SandboxManager with Linux namespace support
- **Weeks 19-20**: Windows and macOS implementations
- **Weeks 21-22**: Filesystem virtualization and network control
- **Weeks 23-24**: Credential vault and OAuth integration
- **Weeks 25-26**: UI for permission requests and audit logs
- **Weeks 27-28**: Docker backend option and advanced features

### Pros ✅
- Strong isolation without Docker overhead
- Cross-platform compatibility using native primitives
- Fine-grained permission control
- Transparent to end users for common operations
- Prevents accidental or malicious system damage

### Cons ❌
- Complexity in maintaining OS-specific implementations
- Some advanced features may not work on older OS versions
- Debugging sandbox violations can be difficult
- Performance overhead from syscall filtering (minimal but present)
- User friction from frequent permission prompts initially

### Refinements Needed 🔧
- Implement smart prompting to reduce repetitive confirmations
- Add "trust levels" for frequently used tools
- Create sandbox violation debugger for development
- Build automated test suite for security boundary validation
- Develop migration path for existing tools to new permission model

---

## 3. Tools System Architecture

**Core Components:**
- **Tool Registry (`tools_registry.md`)**: Single source of truth fed to AI on every call. Contains tool names, command signatures, descriptions, and parameter schemas. Auto-generated from tool metadata.
- **Tool Code Repository**: Isolated folder structure storing executable code for all tools (MCP wrappers, native file ops, API connectors).
- **Project-Based Context**: 
  - Every chat belongs to a specific Project.
  - Projects contain standard chats (LLM + DB context enrichment) and Agents.
  - **Agent Tool Permissions**: Users explicitly select which tools (MCPs, file ops, APIs) each Agent can access. Granular control per agent instance.

**Base Native Tools:**
1. **Read Tool**: 
   - `full`: Reads entire file content.
   - `target`: Reads specific line ranges (start_line, end_line) to save tokens.
2. **Write Tool**: 
   - `full`: Overwrites entire file.
   - `target`: Writes to specific line ranges, preserving surrounding content.
3. **Edit Tool** (Precision Surgery):
   - `line_target`: Inserts/replaces text at specific character index within a line.
   - `char_range_target`: Replaces text between specific character indices on a specific line.
   - *Benefit*: Drastically reduces token usage by avoiding full file reads/writes; limits blast radius of accidental edits.
4. **Search Tool**: Local codebase/file content search (regex, semantic, keyword).
5. **WebSearch Tool**: Internet search with result caching and validity filtering (integrated with Memory System).

**Tool Lifecycle Management:**
- **Staging Area (`tools_pending/`)**: AI can propose new tools or updates by pushing code/metadata to this folder.
- **Human Review Gate**: Pending tools remain inactive until human approval.
- **Deployment**: Approved tools move to active `tools/` directory and become available for assignment to Agents.
- **Versioning**: Automatic version tracking for rollback capabilities.

**Implementation Timeline:** Weeks 29-34

## 4. Tool Updates & Versioning

### Architecture
- **Hot-Reload Mechanism**: Script to refresh tool registry and code without restarting the agent session
- **Dual Operation Modes**:
  - **Yolo Mode**: Agent has autonomous permission to update, create, or delete tools instantly. Ideal for rapid prototyping or trusted environments.
  - **Review Mode** (Default): Agent pushes updates/new tools to a `staging/` directory. Changes await human approval via CLI or UI before moving to the active `tools/` directory.
- **Version Control**: Each tool maintains a semantic version (e.g., v1.2.0). Rollback capability to previous versions if an update causes errors.
- **Dependency Management**: Tools can specify required Python packages; the system manages virtual environment updates safely.

### Implementation Strategy
- File watcher service detects changes in `tools/` or `staging/`.
- Dynamic import system reloads Python modules on demand.
- Audit log tracks who (AI or Human) made changes and when.

---

## 5. Skills Framework

### System-Managed Skills (Immutable)
- **Connection Graph**: A read-only skill generated dynamically by the system based on:
  - Active MCP servers
  - Assigned tools per agent
  - Global permission settings
- **Purpose**: Provides the AI with an accurate, real-time map of available capabilities without hallucination risk. Cannot be edited by hand or AI.

### User/AI-Managed Skills (Dynamic)
- **Skill Repository**: Folder containing modular skill definitions (prompts, few-shot examples, logic patterns).
- **Retrieval Mechanism**:
  - Local embedding model indexes skills.
  - Context-aware retrieval fetches relevant skills based on user prompt or current task context.
  - Minimizes token usage by only injecting necessary skill definitions into the context window.
- **Graph Integration**: Skills are nodes in the memory graph, linked to relevant projects and tools.

---

## 6. System Access Protocols

### Access Control Model
- **Default Restriction**: Agents operate strictly within `/workspace` (QwenOS root).
- **External Access**:
  - **Read**: Allowed globally (host filesystem) as per previous security decisions.
  - **Write/Execute**: Blocked outside `/workspace` unless explicitly granted.
- **Permission Workflow**:
  1. Agent requests access to specific path/resource.
  2. System prompts user for approval (One-time, Session-based, or Permanent).
  3. Approved paths added to agent's capability allowlist.
- **Configuration**: Global settings define default behavior (e.g., "Always ask", "Allow read-only", "Deny all").

### Enforcement
- Middleware intercepts all file/system calls.
- Violations trigger immediate termination of the action and alert the user.

---

## 7. Quality Enhancing Scripts & Safety Layers

This section details the auxiliary scripts and systems designed to enhance the AI's understanding, safety, and output quality. These components act as middleware between the raw model and the execution environment.

### 7.1 RepoMapper (Codebase Understanding)
**Function:** Generates concise, structural representations of codebases (file trees, dependency graphs, function signatures) without loading full file contents into context.
**Goal:** Reduce token usage while providing global context awareness.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [Aider Map Mode](https://aider.chat/docs/usage/map.html) | Tool Docs | Demonstrates "map mode" which creates a condensed outline of the repo structure for context efficiency. |
| [RepoGraph (GitHub)](https://github.com/ai-christianson/Repograph) | Open Source | A tool specifically for mapping repository structures and dependencies for LLM consumption. |
| [Tree-sitter](https://tree-sitter.github.io/tree-sitter/) | Parser Library | High-performance parsing library used to extract syntax trees and function definitions efficiently. |
| [Source Graph Intelligence](https://sourcegraph.com/docs) | Platform Docs | Examples of how to index and query large codebases using semantic graph structures. |

**Implementation Strategy:**
- Use `tree-sitter` to parse files and extract only class/function signatures.
- Generate a "skeleton" view of the project directory.
- Cache the map and only update it when file changes are detected.

### 7.2 Semantic Decoders/Encoders (Context Compression)
**Function:** Compresses verbose logs or code diffs into dense semantic vectors or summarized text before injection; expands model outputs back into actionable commands.
**Goal:** Maximize information density per token.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [LLMLingua](https://github.com/microsoft/LLMLingua) | Microsoft Research | Prompt compression technique that removes irrelevant tokens while preserving perplexity and meaning. |
| [AutoCompressors](https://arxiv.org/abs/2306.07892) | Research Paper | Methods for training models to generate their own compressed context summaries. |
| [LangChain Contextual Compression](https://python.langchain.com/docs/modules/chains/how_to/contextual_compression) | Framework Docs | Retrieves documents and compresses them based on the specific query context. |
| [Vector Quantization for Text](https://huggingface.co/blog/vector-quantization) | Hugging Face Blog | Techniques for representing text blocks as single vector tokens for extreme compression. |

**Implementation Strategy:**
- Integrate `LLMLingua-2` as a pre-processing step for long tool outputs.
- Use a small local model (e.g., Qwen-0.5B) to summarize tool results before passing to the main agent.

### 7.3 Sandboxed Code Execution Container
**Function:** Isolates code execution to prevent system damage, infinite loops, or malicious actions.
**Goal:** Safe "dry-run" environment for code validation.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [Pyodide](https://pyodide.org/en/stable/) | WebAssembly | Runs Python safely in a browser-like sandbox without OS-level access; ideal for lightweight isolation. |
| [Firecracker MicroVMs](https://firecracker-microvm.github.io/) | AWS Open Source | Lightweight virtualization used by Lambda; provides strong isolation with minimal overhead. |
| [E2B (Sandbox SDK)](https://e2b.dev/docs) | SDK/Platform | Open-source infrastructure specifically designed for running AI-generated code securely. |
| [gVisor](https://gvisor.dev/) | Google Open Source | Application kernel that intercepts syscalls, providing a container sandbox without full VM overhead. |

**Implementation Strategy:**
- Default to `Pyodide` for simple Python snippets (fast, no setup).
- Use `Firecracker` or native OS namespaces (as defined in Sec 2.2) for complex shell scripts or system interactions.
- Implement timeout and resource limits (CPU/RAM) strictly.

### 7.4 Humanizer Script (Output Refinement)
**Function:** Post-processes AI output to remove robotic phrasing, excessive markdown, or overly formal tone.
**Goal:** Make interactions feel natural and conversational.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [Humanize AI Tools](https://github.com/koalaz/humanize) | GitHub Repo | Collection of scripts and prompts designed to make AI text sound more natural. |
| [Style Transfer in NLP](https://huggingface.co/tasks/text-style-transfer) | Hugging Face Task | Models trained to rewrite text in different styles (e.g., formal to casual). |
| [Prompt Engineering Guide - Tone](https://www.promptingguide.ai/techniques/tone) | Guide | Best practices for instructing models on tone, which can be encoded into a system script. |

**Implementation Strategy:**
- Apply a lightweight rule-based filter to remove common AI artifacts (e.g., "Certainly!", "Here is the code").
- Optional: Run output through a small fine-tuned Qwen model configured for "casual/concise" tone.

### 7.5 Thought Process Encoder (CoT & Trajectory)
**Function:** Structures the model's reasoning into explicit steps (Plan -> Act -> Observe -> Reflect) before generating final output.
**Goal:** Improve accuracy on complex tasks by forcing structured thinking.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [Chain of Thought (CoT) Paper](https://arxiv.org/abs/2201.11903) | Google Research | Foundational paper demonstrating how step-by-step reasoning improves performance. |
| [ReAct Prompting](https://react-lm.github.io/) | Research Project | Combines reasoning and acting; essential for agent trajectories. |
| [LangGraph (State Machines)](https://langchain-ai.github.io/langgraph/) | Framework | Library for defining cyclic graphs and stateful agent workflows (planning loops). |
| [Tree of Thoughts](https://arxiv.org/abs/2305.10601) | Princeton Research | Method for exploring multiple reasoning paths before selecting the best one. |

**Implementation Strategy:**
- Inject a system prompt template that forces `<thought>` tags before any `<action>`.
- Parse these tags to log the reasoning trace in the memory database (Section 1.1) for future retrieval.
- Implement a "Reflection" step where the model critiques its own plan before execution.

### 7.6 Integration Plan
These scripts will be implemented as modular Python classes within the `qwenos/core/quality` directory. They will be invoked automatically by the `AgentOrchestrator` based on the task type:
- **Coding Tasks:** Trigger RepoMapper + Sandbox.
- **Long Context:** Trigger Semantic Compressor.
- **Chat/Response:** Trigger Humanizer.
- **Complex Planning:** Trigger Thought Encoder.

## 8. API Connections & Rate Limit Management

This section defines the protocols for handling external API interactions, focusing on resilience, automatic recovery from rate limits, and comprehensive error handling without human intervention.

### 8.1 Automatic Rate Limit Recovery (Exponential Backoff)
**Function:** Detects HTTP 429 (Too Many Requests) or specific rate limit headers and automatically pauses execution with a progressively increasing wait time before retrying.
**Goal:** Ensure long-running tasks complete successfully even when hitting API limits, without requiring user presence.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [AWS Exponential Backoff](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/) | Architecture Guide | Best practices for implementing backoff with jitter to prevent thundering herd problems. |
| [Tenacity (Python Library)](https://tenacity.readthedocs.io/) | Library Docs | Robust retry library supporting exponential backoff, stop conditions, and custom retry logic. |
| [HTTP Retry-After Header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Retry-After) | Web Standard | Standard header used by APIs to tell clients exactly how long to wait before retrying. |
| [Google API Client Libraries](https://googleapis.dev/python/google-api-core/latest/retry.html) | Framework Docs | Examples of built-in retry mechanisms used in production-grade API clients. |

**Implementation Strategy:**
- **State Persistence:** Save the current retry state (attempt count, next retry timestamp) to the LMDB memory layer. This allows the agent to shut down or sleep and resume the retry later.
- **Algorithm:** Implement `wait = base_delay * (2 ^ attempt_count) + random_jitter`.
- **Max Cap:** Set a maximum wait time (e.g., 1 hour) to prevent indefinite blocking, then log a "paused" status for user review.
- **Header Parsing:** Automatically parse `Retry-After` headers if provided by the API; otherwise, use the exponential algorithm.

### 8.2 Comprehensive Error Handling
**Function:** Categorizes and handles all standard HTTP and network errors appropriately.
**Goal:** Distinguish between transient issues (retryable) and permanent failures (require user action or workflow change).

| Error Category | Status Codes | Action |
| :--- | :--- | :--- |
| **Transient Errors** | 408, 429, 500, 502, 503, 504 | Auto-retry with exponential backoff. |
| **Authentication Errors** | 401, 403 | Pause task, notify user, trigger OAuth refresh if possible. |
| **Client Errors** | 400, 404, 422 | Log error details, stop retry loop, report to user as "Task Failed". |
| **Network Errors** | Connection Timeout, DNS Failure | Retry with fixed delay (e.g., 30s) up to 3 times, then fail. |

**Implementation Strategy:**
- **Circuit Breaker Pattern:** If an API fails repeatedly (e.g., 5 times in 1 minute), temporarily "open" the circuit to stop all requests to that service for a cooldown period (e.g., 5 mins).
- **Fallback Mechanisms:** If a primary API fails permanently, check for alternative tools/sources (e.g., if Google Search fails, try DuckDuckGo tool).
- **Detailed Logging:** Store full error responses, headers, and request payloads in the Memory Database (Section 1.1) for debugging.

### 8.3 Unified API Manager
**Function:** Centralized service managing all outbound API calls, enforcing rate limits locally before they are hit, and handling authentication injection.
**Goal:** Prevent rate limits proactively and standardize security.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [Resilience4j](https://resilience4j.readthedocs.io/) | Java Library | Reference architecture for Circuit Breakers and Rate Limiters (concepts applicable to Python). |
| [PyRateLimiter](https://pyrate-limiter.readthedocs.io/) | Python Library | Token bucket and leaky bucket algorithms for local rate limiting. |
| [OAuthlib](https://oauthlib.readthedocs.io/) | Python Library | Secure handling of OAuth tokens and automatic refresh logic. |

**Implementation Strategy:**
- **Token Bucket:** Maintain a local token bucket per API service to pace requests and avoid hitting server limits entirely.
- **Credential Injection:** Automatically attach valid tokens from the Credential Vault (Section 2.2) to requests.
- **Health Checks:** Periodically ping API status pages to detect widespread outages before attempting tasks.

### 8.4 Integration with Memory System
- **Retry State Storage:** Use LMDB to store `task_id`, `api_endpoint`, `next_retry_time`, and `attempt_count`.
- **Wake-Up Mechanism:** A background daemon checks LMDB for due retries and re-queues the task into the Agent's active context.
- **User Notification:** If a task fails permanently or hits the max retry cap, send a notification via the UI with the error details and suggested fixes.

## 9. Workflow Tools Integration

*[To be defined - Will cover third-party workflow platform connectors]*

## 10. Self-Managed Workflow Creation

*[To be defined - Will cover AI-native workflow builder and executor]*

## 11. Safety & Containment Protocols

*[To be defined - Will cover additional safety layers beyond sandboxing]*

---

## 12. CLIP (CLI Interoperability Protocol)

A standardized protocol enabling QwenOS to connect with external AI coding agents (Cursor, Windsurf, Claude Code, Antigravity, Codex, Hermess, etc.) via CLI, allowing bi-directional tool access and context synchronization.

### 12.1 Architecture Overview
- **Transport Layer**: JSON-over-STDIN/STDOUT for CLI communication
- **Message Types**: Handshake, context_push, tool_invoke, session_sync, tool_list
- **Dynamic Skill Generation**: Auto-creates "Connection Skills" based on connected tools
- **Context Transmission**: Sends file paths, session IDs, plans, and hard data between agents
- **Tool Proxy**: Exposes external agent commands (e.g., `/session`, `/reload`) as native QwenOS tools

### 12.2 Protocol Specification
| Message Type | Direction | Payload Structure | Purpose |
| :--- | :--- | :--- | :--- |
| `handshake` | Bidirectional | `{protocol_version, agent_id, capabilities}` | Establish connection and exchange capabilities |
| `tool_list` | External → QwenOS | `{tools: [{name, description, args}]}` | Discover available tools in external agent |
| `context_push` | Bidirectional | `{files: [], summary: "", active_task: ""}` | Share current context and working state |
| `tool_invoke` | Bidirectional | `{tool_name, args, timeout}` | Execute remote tool and await result |
| `session_sync` | Bidirectional | `{session_id, history: [], state: {}}` | Synchronize session state and history |

### 12.3 Bi-Directional CLI Management
**Function:** Allows external applications to manage QwenOS agents, trigger workflows, and query status via CLI.
**Goal:** Enable QwenOS to be a sub-routine or managed service within other ecosystems (e.g., IDE plugins, CI/CD pipelines).

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [ZeroMQ Guide](http://zguide.zeromq.org/) | Documentation | High-performance messaging library ideal for bi-directional CLI/data pipes between processes. |
| [gRPC CLI Gateway](https://github.com/grpc-ecosystem/grpc-gateway) | Open Source | Pattern for exposing gRPC services (internal OS logic) as REST/CLI endpoints. |
| [VS Code Extension API](https://code.visualstudio.com/api) | Documentation | Examples of how external apps expose CLI commands to control IDE state. |
| [Unix Socket Security](https://man7.org/linux/man-pages/man7/unix.7.html) | Man Page | Using Unix domain sockets for secure, local-only CLI communication between trusted apps. |

**Implementation Strategy:**
- **Inbound Listener:** A dedicated daemon listening on a local Unix socket (Linux/macOS) or Named Pipe (Windows) for incoming JSON commands.
- **Command Schema:** Standardized input format: `{ "action": "start_agent", "params": {...}, "auth_token": "..." }`.
- **Session Bridging:** External CLI commands can spawn new QwenOS agents or inject tasks into existing running sessions.
- **Telemetry Stream:** Option to stream real-time agent logs/thoughts back to the calling CLI application.
- **Security Handshake:** Mutual authentication required before any external app can issue management commands.

### 12.4 Dynamic Connection Skill
- **Auto-Generation**: When connecting to a new agent, QwenOS parses `tool_list` and creates a temporary skill module
- **Command Mapping**: Maps external commands (e.g., `/reload`) to internal tool calls
- **Permission Inheritance**: Inherits user-defined permissions for the connected agent
- **Lifecycle Management**: Skills are loaded on connection and unloaded on disconnect

### 12.5 Security & Control
- **Explicit Handshake Approval**: User must approve initial connection and exposed tools
- **Sensitive Operation Gates**: Commands affecting global state require user confirmation
- **Sandboxed Execution**: External tool outputs are validated before injection into QwenOS context
- **Audit Logging**: All cross-agent communications logged in LMDB for traceability

### 12.6 Implementation References
| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [MCP CLI Standards](https://modelcontextprotocol.io/docs/concepts/transports#stdio) | Protocol Docs | Standard for STDIO-based tool communication used by Anthropic MCP. |
| [Language Server Protocol (LSP)](https://microsoft.github.io/language-server-protocol/) | Microsoft Spec | Reference for structured JSON-RPC communication over STDIN/STDOUT. |
| [Cursor CLI Integration](https://docs.cursor.com/cli) | Tool Docs | Examples of CLI commands and session management in Cursor IDE. |
| [Claude Code CLI](https://github.com/anthropics/claude-code) | GitHub Repo | Open-source CLI implementation for Claude Code agent interactions. |

### 12.7 Integration Strategy
- Implement `CLIPManager` class to handle spawn, handshake, and message routing
- Create `ExternalToolProxy` wrapper to expose remote tools as local QwenOS tools
- Add `context_serializer` to convert QwenOS state into portable format for transmission
- Integrate with Section 5 (Skills Framework) to dynamically load/unload connection skills
- Use Section 2.2 (Sandboxing) to validate all incoming data from external agents
- **Bidirectional Support:** The `CLIPManager` will run both outbound (QwenOS → External) and inbound (External → QwenOS) listeners
- **Unified Protocol:** Same JSON schema used for both directions to simplify parsing and validation

---

## 13. Usage Tracking & Analytics

### 13.1 Core Metrics Collection
The system will implement a comprehensive usage tracker to monitor performance, costs, and efficiency across all operations.

**Key Metrics Tracked:**
- **Task Duration:** Start time, end time, and total elapsed time for every task.
- **Call Volume:** Total API calls, tool invocations, and database queries.
- **Throughput Rates:**
  - Requests Per Second (RPS)
  - Requests Per Minute (RPM)
  - Requests Per Hour (RPH)
  - Requests Per Day (RPD)
- **Token Efficiency:** Tokens Per Second (TPS), total tokens consumed per task/conversation.
- **Reliability:** Failed call count, error rates by type, average time to answer (latency).
- **Cost Estimation:** Real-time cost calculation based on token usage and API pricing tiers.

### 13.2 Hierarchical Statistics
Data will be aggregated at three distinct levels to provide granular insights:
1.  **Global Stats:** System-wide performance and cost overview.
2.  **Project Stats:** Aggregated metrics per project (e.g., "Website Redesign", "Data Analysis").
3.  **Conversation Stats:** Detailed breakdown per individual chat session or agent run.

### 13.3 Implementation Architecture
- **Storage:** High-write optimized LMDB database with time-series buckets for efficient range queries.
- **Real-Time Aggregation:** In-memory counters flushed to disk every 5 seconds to minimize I/O overhead.
- **Dashboard Interface:** CLI and Web UI components to visualize trends, spot bottlenecks, and audit costs.
- **Alerting:** Configurable thresholds for cost spikes, high error rates, or latency degradation.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [Prometheus Data Model](https://prometheus.io/docs/concepts/data_model/) | Documentation | Standard for time-series metric collection and labeling (Global/Project/Session). |
| [OpenTelemetry Metrics](https://opentelemetry.io/docs/concepts/metrics/) | Standard | Industry standard for capturing traces and metrics in distributed systems. |
| [SQLite Time-Series Patterns](https://github.com/paperless-ngx/paperless-ngx/wiki/Database-Schema#time-series) | Pattern Guide | Best practices for storing time-bucketed data (applicable to LMDB structure). |
| [LangSmith Analytics](https://docs.smith.langchain.com/) | Platform Example | Reference for LLM-specific analytics (token usage, latency, cost estimation). |

---

## 14. Future Considerations & Extensibility

This section outlines potential future enhancements to the QwenOS architecture.

- **Multi-Agent Swarms**: Coordinating multiple QwenOS instances for parallel task execution
- **Plugin Marketplace**: Community-driven repository for shared MCP servers, tools, and skills
- **Voice Interface**: Integrating speech-to-text and text-to-speech for hands-free operation
- **Visual Context Understanding**: Adding multimodal capabilities for screenshot and UI analysis
- **Federated Learning**: Allowing local models to improve from anonymized usage patterns across instances

---

## 15. Inference Engine & Model Management

### 15.1 Hybrid Engine Architecture
**Core Objective:** Merge standard `llama.cpp` with `TOM llama.cpp` (Turbo Optimized Models) to leverage advanced features while maintaining stability.

**Key Features:**
- **CPU Offloading:** Dynamic layer splitting between CPU and GPU based on available VRAM and system RAM.
- **TurboQuant Integration:** Support for advanced quantization methods (e.g., Q4_K_M, Q6_K) optimized for speed/accuracy trade-offs.
- **Multi-Token Prediction (MTP):** Implement speculative decoding to generate multiple tokens per step, significantly increasing throughput for large local models.
- **Direct Library Integration:** The engine will be embedded directly into the QwenOS process as a native library (via CFFI or pybind11), avoiding the overhead of spinning up a separate HTTP server (like llama-server) for inference. This reduces latency and simplifies deployment.

**Implementation Strategy:**
1.  **Fork/Merge Strategy:** Maintain a unified build of `llama.cpp` that incorporates TOM patches for MTP and TurboQuant.
2.  **Native Binding:** Create a Python wrapper that loads the compiled `.dll`/`.so` directly, exposing `generate()`, `load_model()`, and `offload_config()` functions.
3.  **Hardware Detection:** Auto-detect CPU instruction sets (AVX2, AVX512) and GPU topology (CUDA, Metal, Vulkan) at startup to optimize backend selection.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [llama.cpp Repository](https://github.com/ggerganov/llama.cpp) | Official Repo | Base C++ library for efficient LLM inference on consumer hardware. |
| [TOM llama.cpp (Turbo)](https://github.com/TurboWarp/llama.cpp) | Fork/Repo | Specialized fork focusing on multi-token prediction and quantization optimizations. |
| [Speculative Decoding Paper](https://arxiv.org/abs/2302.01318) | Research | Academic foundation for Multi-Token Prediction (MTP) techniques. |
| [llama-cpp-python](https://github.com/abetlen/llama-cpp-python) | Binding Example | Reference implementation for Python bindings to llama.cpp (to be adapted for direct integration). |

### 15.2 Model Management System
**Primary Source: Hugging Face**
- **Native Downloader:** Built-in module to fetch models directly from Hugging Face Hub.
- **Authentication:** Securely stores and uses HF Tokens from the Credential Vault for gated models.
- **Resume Capability:** Supports interrupted downloads with resume functionality for large model files.
- **Versioning:** Tracks model versions and SHA256 hashes to ensure integrity and allow rollbacks.

**Secondary Source: Ollama Compatibility**
- **Ollama Local Integration:** Can connect to a local Ollama instance if the user prefers managing models via Ollama CLI.
- **Ollama Cloud Support:** Optional connector for Ollama Cloud subscriptions, allowing QwenOS to offload inference to Ollama's cloud infrastructure when local resources are insufficient.
- **Model Conversion:** Ability to import Ollama-formatted models (GGUF) into the local QwenOS model store.

**Model Lifecycle:**
1.  **Discovery:** Search HF/Ollama via CLI or UI.
2.  **Download:** Fetch GGUF files with progress tracking.
3.  **Validation:** Verify checksums and compatibility.
4.  **Registration:** Add to local model registry with metadata (params, quant, license).
5.  **Cleanup:** Archive or delete unused models to free space.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [Hugging Face Hub API](https://huggingface.co/docs/huggingface_hub/package_reference/file_download) | Documentation | Official Python library for downloading files and managing repositories on HF. |
| [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md) | API Docs | REST API specification for interacting with local or remote Ollama instances. |
| [GGUF Format Spec](https://github.com/ggerganov/ggml/blob/master/docs/gguf.md) | Specification | Technical details of the GGUF file format used by llama.cpp and Ollama. |
| [ModelScope](https://www.modelscope.cn/) | Alternative Repo | Potential secondary source for Qwen-specific models optimized for the region. |

### 15.3 Hardware Optimization
- **Dynamic Offloading:** Automatically adjusts the split between CPU and GPU layers based on real-time memory pressure.
- **Context Size Tuning:** Dynamically sets the maximum context window based on available RAM/VRAM to prevent OOM crashes.
- **Batch Processing:** Optimizes prompt processing batch sizes for maximum throughput during initial ingestion.
- **Thermal Throttling Awareness:** Monitors system temperature and reduces compute load if thermal limits are approached (optional feature).


## Section 16: User Interface & Experience Architecture

This section defines the graphical user interface (GUI) layout, navigation flow, and interactive components required to expose the complex backend systems (Memory, Tools, Inference, Security) to the user in an intuitive manner.

### 16.1 Main Dashboard (Customizable Home)
*   **Dynamic Widget System:** The main screen layout adapts based on active MCPs and connected data sources (e.g., a "YouTube Analytics" widget appears if the YouTube MCP is active).
*   **Quick Access Panels:** Immediate visibility into scheduled tasks, running agents, and system status.
*   **Global Activity Feed:** A real-time stream of background operations, completed jobs, and system notifications.

### 16.2 Project Workspace (The Core Work Area)
*   **Three-Pane Layout:**
    1.  **File Explorer & Document Interpreter:** Left sidebar showing project file tree with built-in preview/rendering for documents (PDF, MD, Code).
    2.  **Agent Chat & Thought Stream:** Bottom or Right panel dedicated to conversation history, agent reasoning logs (`<thought>` tags), and command input.
    3.  **Multi-Panel Code Viewer:** Central area supporting split views to observe real-time code modifications alongside the agent's current plan or next command.
*   **Context Switching:** Seamless transition between "Chat Mode" (discussing strategy) and "Review Mode" (inspecting generated code).

### 16.3 IDE Integration (VS Code Bridge)
*   **LSP Connectivity:** Native protocol support to connect to VS Code instances, leveraging existing Language Servers for IntelliSense, linting, and error checking within the QwenOS interface.
*   **Remote Execution:** Ability to trigger code execution in the linked VS Code environment or local sandbox directly from the QwenOS UI.
*   **Sync State:** Real-time synchronization of open files and cursor position between QwenOS and the external IDE.

### 16.4 Settings & Configuration Hub
*   **Inference Engine Config:** Controls for model selection, quantization levels, GPU/CPU offloading ratios, and context window limits.
*   **API & Credential Vault:** Secure management of API keys (HF, Ollama, Third-party), with test connection utilities.
*   **MCP Manager:** Interface to paste GitHub URLs for MCP installation, view installed servers, and configure their specific settings.
*   **Access Control:** Global and project-specific permission toggles (Read/Write/Execute/Network).
*   **Connector Setup:** Configuration for external app integrations (Slack, Jira, GitHub, etc.).

### 16.5 Memory Manager
*   **Dual-View Architecture:**
    *   **Global vs. Project Scope:** Toggle between system-wide memory and project-specific memory.
    *   **Documents Tab:** Visualizes the Knowledge Graph, allowing users to browse, edit, and link static documents.
    *   **Interactions Tab:** Provides access to the layered temporal database (Hourly/Daily/Weekly summaries), with search capabilities across raw logs and compressed summaries.
*   **Manual Pruning:** Tools for users to manually delete sensitive entries or force compaction.

### 16.6 Skill Manager
*   **Skill Library:** List of available skills (System, User, AI-generated) with enable/disable toggles.
*   **Connection Graph Visualization:** Displays the immutable skill graph showing active tool connections and permissions.
*   **Import/Export:** Ability to share skill configurations or import community-created skills.

### 16.7 Usage Analytics Dashboard
*   **Visual Metrics:** Graphs and charts for Token Usage, Task Duration, Cost Estimates, and Success Rates.
*   **Drill-Down Capability:** Filter stats by Global, Project, or specific Conversation IDs.
*   **Performance Heatmaps:** Identify peak usage times and slow-performing tools.

### 16.8 Approval & Intervention Center
*   **Pending Requests Queue:** Dedicated view for "Human-in-the-Loop" actions (e.g., file writes outside workspace, tool updates in 'review' mode, sensitive API calls).
*   **One-Click Actions:** Approve, Deny, or Modify pending requests without breaking workflow context.
*   **Audit Log:** History of all user interventions and decisions.

### 16.9 Workflow Builder UI
*   **Visual Canvas:** Node-based drag-and-drop interface for designing autonomous workflows.
*   **Logic Nodes:** Pre-built nodes for conditions, loops, tool calls, and memory operations.
*   **Live Monitoring:** Real-time visualization of active workflow execution paths and state.

### 16.10 Onboarding & Setup Wizard
*   **First-Run Experience:** Guided setup for Inference Engine (download models), Security Boundaries (define workspace), and Initial MCP connections.
*   **Hardware Detection:** Automatic scanning of CPU/GPU/RAM to recommend optimal engine settings.

### Implementation Notes
*   **Framework:** Recommended use of Tauri (Rust + React/Vue) for high performance, low memory footprint, and native OS integration.
*   **State Management:** Reactive state sync between the backend (Python/Rust) and frontend to ensure real-time updates of logs and file changes.
*   **Theming:** Support for Light/Dark modes and customizable accent colors.

| Resource Link | Type | Summary |
| :--- | :--- | :--- |
| [Tauri Apps](https://tauri.app/) | Framework | Build smaller, faster, and more secure desktop applications with a web frontend. |
| [Monaco Editor](https://microsoft.github.io/monaco-editor/) | Component | The code editor that powers VS Code, ideal for embedding IDE features. |
| [React Flow](https://reactflow.dev/) | Library | Node-based UI library perfect for the Workflow Builder and Knowledge Graph visualization. |
| [Recharts](https://recharts.org/) | Library | Composable charting library for React to build the Analytics Dashboard. |

### 16.12 Performance Optimization & Resource Management

To ensure the UI remains responsive while leaving maximum RAM/VRAM for local LLM inference (llama.cpp/TOM), the following architectural patterns and technologies will be employed:

#### Core Architecture: Tauri v2 (Rust Backend)
Instead of Electron (which spawns a heavy Chromium instance per window), we will use **Tauri**.
*   **Why:** Tauri uses the OS's native webview (WebView2 on Windows, WebKit on macOS, WebKitGTK on Linux), reducing memory footprint by ~400-600MB compared to Electron. The backend logic runs in a lightweight Rust binary.
*   **Implementation:**
    *   **Backend:** Rust for file system access, model downloading, and LMDB interaction.
    *   **Frontend:** Svelte or SolidJS (compiled to vanilla JS) for minimal runtime overhead.
    *   **IPC:** Asynchronous message passing between UI and Rust core to prevent blocking the main thread.

#### Virtualized Rendering for Large Lists
For chat histories, file trees, and logs, we must implement **Windowing/Virtualization**.
*   **Technique:** Only render DOM nodes currently visible in the viewport. As the user scrolls, nodes are recycled.
*   **Benefit:** Allows rendering lists with 100,000+ items while maintaining a constant DOM node count (e.g., 20-50 nodes), preventing UI freezing and high RAM usage.
*   **Implementation:** Use `tanstack-virtual` or native Tauri virtual list components.

#### Streaming & Backpressure Handling
To handle real-time agent thoughts and code generation without buffering lag:
*   **Technique:** Server-Sent Events (SSE) or WebSockets with **backpressure control**. The UI signals how many tokens it can render per frame; the Rust backend throttles the stream accordingly.
*   **Token Approximation:** Perform token counting in the Rust backend (using `tiktoken-rs` or `llama.cpp` bindings) before sending to UI to avoid JS calculation overhead.
*   **Incremental Parsing:** Parse Markdown/Code blocks incrementally as they stream, rather than waiting for the full block.

#### Model Downloader & Storage Configuration
*   **User-Defined Paths:** The settings interface will allow users to specify multiple download directories (e.g., secondary HDD/SSD).
*   **Symbolic Links / Mount Points:** The Rust backend will manage a unified logical path map. If a user sets `D:/AI_Models`, the app writes directly there, avoiding duplication.
*   **Resume & Chunking:** Downloads will use HTTP Range requests to support pausing/resuming. Files are written in chunks to prevent RAM spikes during large model downloads (e.g., 70GB+ files).
*   **Verification:** SHA256 checksums verified on-the-fly during download chunks.

#### Memory Pressure Monitoring & Throttling
*   **System Awareness:** The Rust backend will poll system RAM/VRAM usage (via `sysinfo` crate).
*   **Dynamic Throttling:** If available RAM drops below a threshold (e.g., 2GB remaining for the LLM):
    *   Pause non-critical background tasks (e.g., semantic indexing, summary generation).
    *   Reduce UI refresh rate (e.g., limit log updates to 5fps).
    *   Trigger "Low Memory" warning to the user.
*   **Garbage Collection:** Explicitly trigger JS garbage collection hints and drop Rust buffers after streaming completes.

#### Implementation Strategy Summary
1.  **Framework:** Initialize project with `create-tauri-app` using Svelte/SolidJS template.
2.  **State Management:** Use lightweight stores (Zustand/Svelte Stores) with persistent storage in LMDB, not RAM.
3.  **Download Manager:** Implement a Rust service using `reqwest` with range requests, writing directly to user-configured paths.
4.  **Rendering:** Enforce virtualization on all list components (Chat, Files, Logs).
5.  **Monitoring:** Integrate `sysinfo` in the main Rust thread to act as a circuit breaker for memory usage.

This approach ensures the OS remains "invisible" in terms of resource consumption, prioritizing the LLM inference engine while providing a fluid, native-like user experience.

### 16.13 Future Considerations
*   Multi-agent swarms
*   Plugin marketplace
*   Voice interface enhancements
*   Visual context understanding
*   Federated learning capabilities

---

## 17. Integration Architecture & Data Contracts

This section defines the "glue layer" – the specific data contracts, event buses, and state synchronization mechanisms that bind the UI to the backend services. This ensures the AI implementation phase creates a unified system rather than disconnected silos.

### 17.1 Unified Event Bus Specification
**Purpose:** Enable real-time, low-latency communication from the Rust backend to the Frontend without polling.
**Technology:** Tauri v2 Event System (`app.emit()` / `app.listen()`).

**Event Schema:**
All events must follow this strict JSON structure:
```json
{
  "event_type": "string",  // e.g., "task.completed", "memory.compacted", "agent.state_change"
  "timestamp": "ISO8601",
  "payload": { ... },      // Type-specific data
  "source_id": "string"    // UUID of the agent or service emitting the event
}
```

**Critical Events to Implement:**
| Event Name | Payload Structure | UI Action |
| :--- | :--- | :--- |
| `agent.thought_stream` | `{ agent_id, thought_text, token_count }` | Append to "Thoughts" panel in real-time. |
| `tool.execution_start` | `{ tool_name, args, estimated_duration }` | Show loading spinner on tool widget. |
| `tool.execution_end` | `{ tool_name, result_preview, status }` | Update tool widget with result/success icon. |
| `memory.compacted` | `{ layer, entries_compacted, summary_uuid }` | Refresh memory view; show compaction notification. |
| `system.low_memory` | `{ available_ram, threshold }` | Trigger "Low Memory" warning modal; pause background tasks. |
| `task.scheduled` | `{ task_id, scheduled_time, description }` | Add entry to "Scheduled Tasks" dashboard widget. |

**Implementation Rule:** The UI must *never* poll for these states. It must subscribe to events on mount and update its local store reactively.

### 17.2 State Synchronization Protocol
**Purpose:** Maintain consistency between the UI's local state (Svelte/Solid stores) and the "Source of Truth" (LMDB/Chroma).

**Rules:**
1.  **Read Path:** UI reads data via IPC commands (`get_project_state`, `get_chat_history`). Backend fetches from LMDB/Chroma and returns a snapshot with a `version_vector`.
2.  **Write Path (Optimistic Updates):**
    *   User performs action (e.g., "Delete Chat").
    *   UI immediately updates local store and marks item as `pending`.
    *   UI sends IPC command (`delete_chat`).
    *   Backend processes, writes to LMDB, emits `chat.deleted` event.
    *   UI listens for event to confirm `pending` -> `confirmed`.
3.  **Conflict Resolution:**
    *   If Backend returns a `version_mismatch` error, UI must discard local changes and re-fetch the latest state from LMDB.
    *   Use **Vector Clocks** in LMDB values to detect concurrent modifications (e.g., if an agent modifies a file while the user is viewing it).
4.  **Re-validation:** Every 5 minutes, the UI should trigger a silent `sync_check` IPC command to ensure no drift occurred due to missed events.

### 17.3 IPC Command Schema
**Purpose:** Standardize all communication from UI to Backend.
**Protocol:** JSON-RPC 2.0 over Tauri IPC.

**Request Structure:**
```json
{
  "jsonrpc": "2.0",
  "id": "uuid-string",
  "method": "namespace.action",
  "params": { ... }
}
```

**Response Structure:**
```json
{
  "jsonrpc": "2.0",
  "id": "uuid-string",
  "result": { ... },  // Present on success
  "error": {          // Present on failure
    "code": -32000,
    "message": "Human readable message",
    "data": { "details": "...", "recoverable": true }
  }
}
```

**Core Namespaces:**
*   `memory.*`: `query`, `get_summary`, `delete_entry`, `compact`
*   `agent.*`: `spawn`, `stop`, `inject_context`, `get_status`
*   `tool.*`: `list_available`, `invoke`, `approve_request`, `reject_request`
*   `model.*`: `download`, `list_local`, `unload`, `get_config`
*   `project.*`: `create`, `switch`, `export_portfolio`

### 17.4 Error Propagation Chain
**Purpose:** Translate low-level C++/Rust errors into user-friendly UI notifications.

**Flow:**
1.  **Low Level:** `llama.cpp` returns `GGML_EXIT_OOM` (Out of Memory).
2.  **Rust Backend:** Catches panic/error, maps to `InferenceError::OutOfMemory`.
3.  **IPC Layer:** Wraps error in JSON-RPC `error` object with code `-32001`.
4.  **UI Handler:** Global error interceptor catches code `-32001`.
5.  **UI Action:** Displays a non-blocking Toast Notification: *"Model ran out of VRAM. Try unloading other models or reducing context size."* with a button to *"Open Settings"*.

**Error Categories:**
*   **Recoverable:** Network timeout, Rate limit (Auto-retry with backoff).
*   **User Action Required:** Permission denied, Out of memory, Invalid API key.
*   **Fatal:** Database corruption, Disk full (Requires immediate intervention).

### 17.5 Plugin/MCP UI Extension Points
**Purpose:** Allow external MCP servers to inject custom UI components (widgets) into the dashboard dynamically.

**Mechanism:**
1.  **Capability Declaration:** MCP Server includes `ui_capabilities` in its manifest:
    ```json
    {
      "ui_capabilities": [
        {
          "widget_id": "github_stats",
          "endpoint": "http://localhost:PORT/widget", 
          "location": "dashboard.main"
        }
      ]
    }
    ```
2.  **Rendering:** QwenOS UI detects `ui_capabilities` during MCP handshake.
3.  **Sandboxed Injection:** UI renders the widget inside an `<iframe>` or isolated Web Component pointing to the MCP's local server endpoint.
4.  **Communication:** Widget communicates with QwenOS via `window.postMessage` using the defined IPC schema (Section 17.3) to request data or trigger actions.

**Security:**
*   Widgets run in a sandboxed context with no direct access to the file system.
*   All widget requests must be signed by the MCP server's session token.
*   User must explicitly approve "UI Injection" when installing a new MCP.

---

## 18. Implementation Roadmap & Phasing

*(Formerly Section 16.13/17)*

**Phase 1: Core Foundation (Weeks 1-8)**
- LMDB + Chroma DB architecture
- Basic Inference Engine (llama.cpp integration)
- CLI-only interface for testing

**Phase 2: Tooling & Security (Weeks 9-16)**
- MCP Integration & OAuth Proxy
- Native Sandboxing (Firejail/Job Objects)
- Base Tools (Read/Write/Search)

**Phase 3: UI & Experience (Weeks 17-24)**
- Tauri App Shell
- Dashboard & Project Workspace
- Real-time Event Bus integration

**Phase 4: Advanced Features (Weeks 25-32)**
- Workflow Builder
- Self-Healing & Anti-Drift Mechanisms
- Usage Analytics Dashboard

**Phase 5: Ecosystem & Polish (Weeks 33-40)**
- Plugin Marketplace
- Voice Interface
- Performance Optimization & Profiling
- Community Localization Packages

---

## 19. System Lifecycle, Observability & UX Refinements

### 19.1 Bootstrap & Migration Protocols
**Cold Start Handling:**
- **Splash Screen:** Displays during engine initialization with progress indicators for:
  - LMDB/Chroma DB health checks
  - Model loading progress (see Section 16.13)
  - MCP server initialization
- **Schema Migrations:** Automatic detection of database version mismatches; applies incremental migration scripts before app launch.
- **Config Validation:** Checks `config.yaml` for deprecated keys or missing required fields; auto-generates defaults or prompts user for repair.
- **Backup/Restore:** Automated daily snapshots of LMDB and config files to a `.backup` directory; manual trigger available in Settings.

### 19.2 Observability & Debugging Tools
**"Black Box" Recorder:**
- Continuously buffers the last 5 minutes of system state (memory pointers, active tool calls, agent thoughts) in a ring buffer.
- On crash or user trigger, dumps buffer to `logs/crash_<timestamp>.json` for deterministic reproduction.
- **Crash Reporter:** Generates anonymized stack traces + context snapshot; prompts user to submit to GitHub Issues.

**Developer Console:**
- Built-in UI panel (toggleable via `Ctrl+Shift+D`) showing:
  - Real-time LMDB read/write latency
  - Chroma DB query times
  - Active event bus subscriptions
  - IPC command queue depth

### 19.3 Model Management Dashboard (UI)
**Dedicated Model Screen:**
- **Model Library View:** Grid layout displaying all downloaded models with metadata (size, quantization, architecture).
- **Download Manager:** 
  - Supports HuggingFace (primary) and Ollama (optional) sources.
  - User-configurable download paths (Settings > Storage) allowing secondary drives.
  - Pause/Resume capability via HTTP Range requests.
  - SHA256 verification on completion.
- **Startup Loading Screen:**
  - Progress bar specifically for `llama.cpp` model loading (weights into RAM/VRAM).
  - Estimated time remaining based on file size and disk speed.
  - "Cancel" option to fallback to a smaller default model.

**Real-Time Context Monitor (Top Bar Widget):**
- Persistent display showing:
  - `Total Context`: Model's maximum context window (e.g., 32k).
  - `Used Tokens`: Current prompt + history token count (updated per generation step).
  - `Free Space`: Visual bar graph turning red when <200 tokens remain (triggers compaction).

### 19.4 Community-Driven Localization
**Open-Source Language Packs:**
- **Architecture:** JSON-based resource files (`locales/{lang}.json`) containing all UI strings.
- **Default:** `en-US.json` bundled with the application.
- **Discovery:** "Language Store" in Settings fetches available packs from a GitHub Repository (community contributions).
- **Installation:** One-click install downloads pack to `~/.qwenos/locales`; hot-reloads UI without restart.
- **Contribution SDK:** Documentation for users to create/submit new language packs via Pull Request.
- **Fallback:** Missing keys in a translated pack automatically fall back to English.

### 19.5 Implementation Checklist
- [ ] Create Tauri splash screen window with Rust backend progress events.
- [ ] Implement `lmdb-migrate` CLI tool for schema versioning.
- [ ] Build Model Dashboard UI with virtualized list for large libraries.
- [ ] Integrate `hf-hub` Rust crate for direct HuggingFace downloads with resume support.
- [ ] Develop "Context Bar" React component subscribing to token count events.
- [ ] Set up GitHub Template Repository for community language packs.
- [ ] Implement ring-buffer logger in Rust for crash diagnostics.

---

## Section 20: Testing, Quality Assurance & Resilience

### 20.1 Chaos Engineering & Fault Injection
**Objective:** Ensure system stability under unpredictable failure conditions.
- **Chaos Scripts:** Automated tests that randomly kill agent processes, disconnect network, or corrupt temporary files during execution.
- **Recovery Validation:** System must detect failures, rollback transactions, and resume tasks without user intervention.
- **Resource Starvation Tests:** Simulate low-RAM/low-disk scenarios to verify graceful degradation (e.g., pausing indexing instead of crashing).

### 20.2 Deterministic Replay Mechanism
**Objective:** Enable bug reproduction from user reports.
- **Event Log Recording:** Log all non-deterministic inputs (user clicks, API responses, timestamps) during a session.
- **Replay Engine:** CLI tool (`qwenos replay <session_id>`) that re-executes the exact sequence of events to reproduce bugs locally.
- **Snapshotting:** Save full memory state (LMDB dump) before and after critical operations for diff analysis.

### 20.3 Performance Budgets & CI/CD Enforcement
**Objective:** Prevent performance regressions in updates.
- **Strict Limits:**
  - UI Render Time: <16ms (60 FPS) for all views.
  - Cold Start: <5 seconds to interactive UI.
  - Memory Overhead: <300MB RAM when idle (excluding model weights).
- **CI Pipeline:** Automated benchmarks run on every PR; builds fail if thresholds are exceeded.

---

## Section 21: Developer Experience (DX) & Plugin SDK

### 21.1 QwenOS Plugin SDK
**Objective:** Enable third-party developers to extend QwenOS safely.
- **MCP Server Scaffolding:** CLI tool (`qwenos create-mcp <name>`) generating boilerplate code, manifest files, and security policies.
- **Language Pack Schema:** JSON structure definition + validation tool for community translations.
- **UI Widget API:** TypeScript definitions for creating custom dashboard widgets (charts, logs, controls) that run in sandboxed iframes.

### 21.2 Mocking & Local Testing Layer
**Objective:** Allow development without running the full OS.
- **Mock Backend:** Rust library simulating LMDB, Chroma, and Agent responses for unit testing plugins.
- **Hot-Reload Dev Server:** Watch mode for plugin developers to see UI changes instantly without rebuilding the entire app.
- **Security Simulator:** Tool to test permission boundaries (e.g., attempt file write outside workspace) and verify rejection.

### 21.3 Documentation & Examples
- **Interactive Docs:** Embedded tutorial within the OS showing how to build a simple "Hello World" MCP.
- **Example Repository:** Curated list of official plugins (GitHub connector, Slack bot, Custom Calculator) as reference implementations.

---

## Section 22: Disaster Recovery & Hardware Compatibility

### 22.1 Data Integrity & Write-Ahead Logging (WAL)
**Objective:** Prevent data loss during crashes or power failures.
- **LMDB WAL Mode:** All writes logged before commit; automatic recovery on restart.
- **Atomic Snapshots:** Before high-risk operations (e.g., bulk delete, schema migration), create a point-in-time snapshot of the database.
- **Corruption Detection:** Background daemon verifying checksums of database pages; auto-repairs from backup if corruption detected.

### 22.2 Automatic Backup & Restore
**Objective:** User-friendly data protection.
- **Scheduled Backups:** Daily incremental backups of `~/.qwenos/data` to user-specified location (external drive/cloud).
- **One-Click Restore:** UI wizard to revert to a previous backup point in case of catastrophic failure.
- **Export Formats:** Ability to export conversations, documents, and settings as portable ZIP archives.

### 22.3 Dynamic Hardware Capability Profiling
**Objective:** Adapt to any hardware configuration without rigid schemas or artificial limits (e.g., no Ollama-style context caps).
- **Startup Benchmark:** On first run, execute micro-benchmarks for CPU (AVX2/AVX512), GPU (VRAM size, CUDA/Metal support), and RAM speed.
- **Capability Manifest:** Generate `capabilities.json` defining:
  - Max supported context window (based on available RAM/VRAM).
  - Supported quantization types (Q4_K_M, Q8_0, etc.).
  - Parallel thread count for inference.
- **Adaptive Feature Toggling:**
  - Enable Multi-Token Prediction (MTP) only if CPU/GPU meets throughput threshold.
  - Disable heavy UI animations on low-end integrated graphics.
  - Fallback to CPU-only inference if GPU drivers fail.
- **User Override:** Advanced users can manually edit `capabilities.json` to force-enable features at their own risk.

### 22.4 Implementation Checklist
- [ ] Write chaos test scripts for process/network failure.
- [ ] Build `qwenos replay` CLI tool for deterministic debugging.
- [ ] Set up GitHub Actions workflow with performance budget checks.
- [ ] Create `qwenos init-plugin` scaffolding command.
- [ ] Develop mock backend library for plugin testing.
- [ ] Implement LMDB WAL and snapshot recovery logic.
- [ ] Code hardware detection module (CPU flags, GPU VRAM query).
- [ ] Design "Backup & Restore" UI wizard.
