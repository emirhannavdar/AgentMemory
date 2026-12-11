# Minimum viable product

**Status: Proposed** · 2026-12-11

## Product and users

AgentMemory lets an individual developer deliberately save a project decision, a resolved error or a task checkpoint in one local checkout and continue from a fresh Claude Code or Codex session. It checks the receiving worktree's evidence and explains any withheld decision. The first users regularly switch agents on one machine and use Git branches or worktrees.

## Scope

| Priority | Features |
| --- | --- |
| Must | Local SQLite and FTS5, explicit project binding, CLI CRUD and audit, bounded retrieval, immutable revision snapshots with optimistic updates, at least one optional file/commit evidence path, branch/worktree eligibility, structured checkpoint/resume, Claude Code and Codex via stdio MCP, pre-persistence secret checks, user-mediated deletion. |
| Should | Detect incompatible values under the same scope and decision key on the current checkout, explain conflict candidates, offer install diagnostics and a local backup/restore path. The uniqueness/concurrency invariant for the same lineage remains mandatory. |
| Could | Script-free Agent Skill, sanitized JSON export and optional test-run evidence. |
| Deferred | Cursor/Grok Build support claim, dashboard, sync, raw transcript ingestion, cloud, mandatory models, vectors, background hook capture, automatic rollback, semantic conflict detection and plugin API. |

Phase 1 is a usable CLI core. Phase 2 delivers the supported cross-agent MVP. The CLI is the administrative surface. The minimal MCP tools are store, search, get, checkpoint and resume. People retain control of edit, archive, review and purge via the CLI.

## Acceptance criteria

- A fresh second client using the same explicit bind sees a saved decision and checkpoint. A separately cloned project sees neither.
- Changed required evidence is withheld from active context and explained as requiring review. A diverged source commit is likewise withheld with a distinct reason. Historic revisions remain inspectable.
- Simultaneous updates to one lineage admit at most one current head. Retrying a checkpoint with the same key returns its original identifier.
- Capture rejects seeded secret samples before persistence. Search and tools return bounded UTF-8 data. MVP core passes tests with outbound networking disabled.
- Windows, Linux and macOS pass automated core/stdio tests and published install instructions. Named Claude Code and Codex versions pass a live write/read smoke test before support is claimed.

## Release requirements and success metrics

Ship an English installation/diagnostics guide, documented limitations, reproducible Git fixture, working deinstall and data removal guidance, dependency and privacy review, MIT license and signed-off package name. Track time to first handoff, install failures, task completion in paired sessions, stale-active rate, exclusion explanation correctness and repeat use among initial testers. Five minutes to first handoff on a preconfigured host and zero fixture leakage are proposed gates. Publish measured results with sample size and conditions.

[Research and positioning](research/market-gaps.md) · [Scope ADR](decisions/0010-mvp-scope.md) · [Benchmark strategy](research/benchmark-strategy.md)
