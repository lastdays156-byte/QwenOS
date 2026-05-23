# QwenOS Execution Plan

## Project Overview
QwenOS is an AI-centric operating system framework built around Qwen models, featuring autonomous task execution, multi-layer memory management, tool orchestration, and workflow automation.

---

## 1. Memory Management System

### 1.1 Architecture Overview
**Multi-Layer Database Structure:**
- **Base Layer (SQLite):** Raw chat history, tool usage logs, action histories with full fidelity
- **Hourly Layer (SQLite):** Summaries of agent activities and messages per hour
- **Daily Layer (SQLite):** Daily aggregated summaries
- **Weekly Layer (SQLite):** Weekly consolidated summaries
- **Monthly Layer (SQLite):** Monthly overview summaries
- **Yearly Layer (SQLite):** Annual strategic summaries

**Chroma DB Integration:**
- Contains only essential semantic embeddings from each layer
- Each entry points to corresponding SQLite record locations
- Enables fast semantic search before drilling into detailed records
- Bidirectional linking: SQLite entries reference Chroma IDs and vice versa

**Cross-Layer Referencing:**
- Each summary entry stores pointers to all lower-layer entries used in its creation
- Enables traceability from yearly summaries down to individual actions
- Supports progressive detail retrieval when information degradation is unacceptable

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
  3. Store summary in SQLite with references to compacted entries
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
| **Performance Overhead** | Asynchronous write queue | Priority-based batching: High (immediate queries), Medium (summarization), Low (archival). Batch sizes: 25 SQLite entries, 20 Chroma embeddings. Writes occur during idle cycles. |
| **Fixed Threshold Limitations** | Adaptive threshold calculation | Formula: `threshold = base_threshold * task_complexity_factor * urgency_multiplier`. Task complexity derived from historical token usage patterns. |
| **Cross-Layer Reference Complexity** | Materialized path indexing | Use hierarchical paths (e.g., `2024/03/12/14`) in both databases. Single query retrieves entire branch. Cache frequently accessed paths in Redis. |
| **Security Risks in Direct Queries** | Query sandbox with intent classification | Classify query intent before execution. Allow only read-only templates. Rate limit per session. Require confirmation for cross-layer queries. |
| **Model Dependency** | Tokenizer registry with fallback chain | Singleton pattern supporting all Qwen variants. Fallback: exact model → same Qwen family → default Qwen tokenizer. YAML config for model-to-tokenizer mapping. |
| **Summary Quality Variance** | Iterative refinement loop | Generate summary → validate against source → identify missing critical info → regenerate with focused prompt. Max 3 iterations before accepting. |

**Implementation Priorities:**
1. Core SQLite schema with cross-layer referencing (Week 1)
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
- **Separation:** Physical filesystem storage distinct from SQLite/Chroma conversational memory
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
- **Metadata Index (SQLite):** Lightweight table storing path, title, tags, created/modified dates, word count, hash, validity_status, expiration_date, source_url
- **Semantic Index (Chroma DB - Optional):** Document-level embeddings (not chunked) for semantic search
- **Full-Text Search (SQLite FTS5):** Keyword search within document contents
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
- **Auto-Deletion Job:** Daily cron job scans for expired documents → Delete file → Log deletion event in SQLite memory layer (timestamp, reason, original_url, content_summary) → Agent can query logs to inform users "That piece of info expired on [date] and is no longer valid"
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
| **Limited Query Power** | Hybrid query engine | Combine SQLite FTS5 (keyword) + Chroma (semantic). Query routing: simple→FTS, complex→semantic. Boolean operators, field searches (title:, tag:). Result caching with TTL. |
| **Scalability** | Partitioning + optimization | Partition by first-level folder. Background metadata compaction. Memory-mapped files for random access. Pagination for 100+ results. |
| **Consistency** | Change detection guards | File watcher for external modifications. Hash-based integrity check on load. Auto re-indexing on change detection. Comprehensive audit log. |
| **Version Control** | Optional Git integration | Auto-init Git in /documents. Auto-commit on save with meaningful messages. Branch support for experimental docs. Diff view for version comparison. |
| **Duplicate Detection** | Content hashing + similarity check | SHA-256 hash for exact duplicates. Embedding similarity for near-duplicates. Prompt user before storing duplicate with merge option. |
| **Validity Classification** | Multi-stage Qwen pipeline | Stage 1: Content type classification. Stage 2: Expiration hint extraction. Stage 3: Confidence scoring. Low-confidence items flagged for human review. |
| **Search Result Caching & Reuse** | Persistent search log with direct referencing | Store query_text, timestamp, urls_found[], selected_urls[], content_summary, and full page content (compressed). AI can query past searches by topic or reference specific results without re-fetching. Search tool checks cache before executing new queries. Eliminates 40-60% redundant operations. |
| **Automated Subject Registry** | Subject-based URL tracking with Bloom filter | Auto-categorize URLs by subject using Qwen classification. Pre-filter search engine results against registry to exclude already-processed URLs. Track status (processed/expired/review). Prevents re-scraping and enables freshness prioritization. |

**Implementation Priorities:**
1. Filesystem structure and basic CRUD operations (Week 1)
2. SQLite metadata index with FTS5 (Week 1)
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

*Note: This document will be updated as implementation progresses. Each section below will follow similar detailed structure without code snippets.*

---

## 2. MCP (Model Context Protocol) Implementation
*[To be defined]*

## 3. Tools System
*[To be defined]*

## 4. Tool Updates & Versioning
*[To be defined]*

## 5. Skills Framework
*[To be defined]*

## 6. Document Management
*[To be defined]*

## 7. System Access Protocols
*[To be defined]*

## 8. Quality Enhancing Scripts
*[To be defined]*

## 9. API Connections
*[To be defined]*

## 10. Workflow Tools Integration
*[To be defined]*

## 11. Self-Managed Workflow Creation
*[To be defined]*

## 12. Security & Credential Management
*[To be defined]*

## 13. Safety & Containment Protocols
*[To be defined]*
