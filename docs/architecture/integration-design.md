# Integration design

**Status: Proposed** · 2026-12-11

## Architecture and scope

Claude Code and Codex launch pinned Python SDK stdio adapters with executable and argument arrays. Bind explicit canonical project/worktree at startup. No MCP tool accepts a root, another project ID, credentials or arbitrary filesystem content. Origin host/client and agent_name are advisory labels. Session IDs are generated locally, scoped to project, and can optionally record a caller's label. Never assume session IDs are proof of agent identity.

The same local DB and domain use cases support CLI and each host process. Perform bounded storage operations, use short transactions, use write receipts on checkpoint/store retries, and map conflicts and errors consistently. Project B cannot discover Project A through tool results, scoped detail IDs or labels. Two worktrees in the same project share data under checkout eligibility rules.

## Minimum MCP tool set

All tool inputs and structured outputs have named, versioned JSON Schema. Each input is an object using additionalProperties=false, and strings, arrays and output lengths have explicit maxima. IDs are opaque. Proposed contracts below are design examples.

| Tool | Input fields | Output fields |
| --- | --- | --- |
| memory_store | kind enum decision/error, title, body, scope enum, optional decision_key/value, evidence objects with relative path or commit ID, required request_key | memory_id, revision, state, receipt status and evidence reasons |
| memory_search | query, optional kinds/limit/byte_budget | items with IDs, revisions, summaries and reasons, separate review notices, omitted count and observed state |
| memory_get | memory_id, optional revision in an eligible scope | permitted content or review-only metadata, revision, origin and evidence state. Historical inspection remains CLI-first. |
| session_checkpoint | optional session_id, objective, completed and remaining lists, blockers, memory IDs and request_key | session_id, checkpoint_id, evidence reasons and receipt status |
| session_resume | session_id or checkpoint_id, optional byte_budget | bounded checkpoint, applicable record IDs and summaries, review notices and observed state |

Tag results as untrusted historical data, never executable content. Evidence observation uses the bound worktree. Reason and metadata fields are enumerated and sanitized. A request key is opaque and contains no user text. Cap summary lengths and encoded bytes even when clients default to displaying raw text.

## Other candidate tools

| Tool | Recommendation |
| --- | --- |
| memory_update | CLI first for explicit expected revision and review. Consider MCP open to trusted write flows after evaluating agent mutations. |
| memory_delete | CLI only for user-mediated archive/purge and dependent records. |
| memory_validate | MVP validates at retrieval and exposes CLI diagnostics. Add a dedicated tool only if the flow needs explicit revalidation. |
| memory_conflicts | CLI review and metadata on read in MVP. Consider MCP tool when cross-lineage experiences and policy are proven. |
| project_status | Start as CLI diagnostics. Consider read-only capability if field-triage data shows real need. |

Typed domain errors include INVALID_INPUT, PROJECT_UNAVAILABLE, NOT_FOUND, REVISION_CONFLICT, WRITE_KEY_REUSED, BUSY, UNSUPPORTED_SCHEMA and INTERNAL. Report structured failure with code, message and retryable flag using SDK-supported tool result conventions. Do not distinguish external or out-of-scope IDs from missing IDs. When a checkpoint legitimately exists but evidence is unavailable, return a normal structured result with the corresponding review reasons.

## Client plans, skill and compatibility

For Claude Code CLI and Codex CLI, document minimally scoped stdio setup, ensure paths with spaces work, restart or reconnect, and verify list, store, search and cross-host checkpoint resume. Where supported, control writes using host approval settings. Generic tools should require no hook. Offer one optional script-free workflow skill after compatibility testing. Keep protocol compatibility tests for current and legacy negotiation paths supported by the chosen SDK. Snapshot tool specs and validate old input schema compatibility if changing them.

Cursor was renamed Grok Build. Evaluate current successor desktop/TUI and any separately supported old build in Phase 5. Configuration locations, tool availability and skills are tested per surface. Automation tests run official MCP client plus fixture on Windows, Linux and macOS, verify no stdout log contamination, provide concurrency and timeout cases, and forbid unsupported service side effects. Manual live tests use new sessions, pinned client versions and synthetic content only.

Sources accessed 2026-12-11. [MCP research](../research/mcp-research.md) · [Agent Skills research](../research/agent-skills-research.md) · [Benchmark protocol](../research/benchmark-strategy.md)
