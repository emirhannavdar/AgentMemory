# System design

**Status: Proposed** · 2026-12-11

## Overview and requirements

A modular monolith keeps data ownership and policy in one Python package. Typer CLI and MCP stdio are independent entry points into the same use cases. Each MCP host can start its own process. SQLite coordinates across processes. CLI provides administrative operations, including review, revision inspection, backup and deletion. Agents can store, search, inspect and checkpoint through typed tools.

Functional requirements include isolated CRUD, immutable revision history, project-bound retrieval, checkout eligibility, evidence reasons and structured task handoff. Operational requirements include Windows/Linux/macOS, bounded output and timeouts, diagnostics, recoverable writes and backups, no required inferencing, networking or infrastructure cost, and an English public interface. Client inference may use the client's provider independently of AgentMemory.

## System context

~~~mermaid
flowchart LR
    Dev["Developer"] --> CLI["Local CLI"]
    Claude["Claude Code"] --> MCP["Local MCP subprocess"]
    Codex["Codex"] --> MCP
    CLI --> Core["AgentMemory core"]
    MCP --> Core
    Core --> DB[("Private SQLite")]
    Core --> WT["Bound checkout and Git metadata"]
~~~

## Components and dependencies

~~~mermaid
flowchart TD
    Adapters["CLI and MCP adapters"] --> UseCases["Application use cases"]
    UseCases --> Scope["Project resolver and scope policy"]
    UseCases --> Lifecycle["Lifecycle and validation policy"]
    UseCases --> Retrieval["Retrieval and budget policy"]
    Scope --> Git["Read-only Git adapter"]
    Lifecycle --> Git
    UseCases --> SQLite["SQLite adapter"]
    Retrieval --> SQLite
~~~

| Module | Responsibility |
| --- | --- |
| cli, mcp | Explicit configuration, typed input, output or structured errors. MCP fixes scope at startup. |
| application | Orchestrates CRUD, revision CAS, purge, checkpoints, use-case validation and transaction boundaries. |
| domain | Typed record identity, lifecycle, provenance and policy decisions. No host, SQL or SDK dependencies. |
| project, git | Resolve trusted project and worktree roots, detect Git availability, obtain commit and bounded file evidence. |
| storage | Parameterized queries, foreign keys, FTS, schema versions, backup and migration. |
| retrieval | Eligibility-first ranked results, reason codes, explainable metadata, deterministic context budget. |

Proposed package layout - src/agentmemory/{cli,mcp,application,domain,project,git,storage,retrieval}. Keep test fixtures and host configuration examples outside the package. Use Python types and small interfaces at the Git/DB boundaries where test substitution is valuable. Bind the production implementations in entry points. Introduce no plugin registry, distributed queue or separate service. Validate Pydantic DTOs at external boundaries. Start SQLite via the standard library, Typer for CLI, official MCP SDK when integration begins, uv for environment/dependencies, pytest for behavior, and GitHub Actions for multi-OS checks.

## Data and request flow

~~~mermaid
flowchart LR
    Input["Typed request"] --> Bound["Resolve and bind checkout"]
    Bound --> Policy["Apply scope and validation policy"]
    Policy --> Clean["Reject secrets and oversized inputs"]
    Clean --> Write["Atomic revision and index update"]
    Bound --> Read["Bounded scoped FTS candidates"]
    Read --> Evidence["Check worktree and evidence"]
    Evidence --> Budget["Rank and pack eligible records"]
    Budget --> Output["Context and reason codes"]
~~~

~~~mermaid
sequenceDiagram
    participant C as Claude Code
    participant W as MCP server A
    participant S as SQLite
    participant R as MCP server B
    participant X as Codex
    C->>W: session_checkpoint
    W->>S: Commit checkpoint and idempotency key
    S-->>W: Checkpoint ID
    X->>R: session_resume
    R->>S: Read current scoped checkpoint
    R->>R: Verify checkout, evidence and output budget
    R-->>X: Eligible context and review reasons
~~~

## Failure behavior

| Failure | Result |
| --- | --- |
| Invalid root, unavailable Git metadata or unsafe evidence path | Refuse unresolved binding. If a valid binding loses only evidence, return a review reason. |
| Database locked or busy | Bound the wait, return retryable BUSY, and preserve idempotency. |
| Crash during persistence or revision race | Transaction rollback or fully committed write. Return conflict for stale expected revisions. |
| Database corrupt or schema newer than client | Fail closed, preserve original data and surface backup or compatible-version recovery. |
| Lost host reply | Same write key returns existing receipt. Do not re-run a non-idempotent operation implicitly. |
| Output cap exceeded | Omit whole items where possible, preserve machine-readable reason and counts, offer get by id. |

Use stable error codes shared by adapters and sanitized detail. CLI maps them to nonzero exit codes. MCP emits safe error results, keeps stdout protocol-only, and uses private stderr diagnostics. Logs carry local correlation ID, error code and operation timing. Avoid stored text, secrets, queries, absolute paths and full process environments by default. Test path casing and aliases, Unicode, path spaces, symlinks/reparse points, missing Git, file permissions, and separate client processes.

## Trade-offs and open questions

A modular monolith minimizes operation and deployment burden at the expense of independent scaling. Reuse typed boundaries for a second retriever or future authenticated HTTP adapter only after measured need. A single user store is economical but makes application scope and backup safety critical. Review move/rebind behavior, optional proof depth, Windows permission verification and whether real concurrency calls for WAL as proposed. See [Storage](database-design.md), [Security](security-model.md), [Retrieval](retrieval-design.md), [Integration](integration-design.md) and [ADR index](../README.md).
