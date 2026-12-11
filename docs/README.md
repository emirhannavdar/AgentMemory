# AgentMemory documentation

Phase 0 research and design, as of 2026-12-11. Architectural designs and decision records are **Proposed**.

## Project management

- [Project status](PROJECT_STATUS.md)
- [Roadmap](ROADMAP.md)
- [MVP scope](MVP.md)

## Research

- [Competitive analysis](research/competitive-analysis.md)
- [Market gaps and positioning](research/market-gaps.md)
- [Project name validation](research/project-name-validation.md)
- [Model Context Protocol research](research/mcp-research.md)
- [Agent Skills research](research/agent-skills-research.md)
- [Benchmark strategy](research/benchmark-strategy.md)

## Architecture

- [System design](architecture/system-design.md)
- [Database design](architecture/database-design.md)
- [Security model](architecture/security-model.md)
- [Memory lifecycle](architecture/memory-lifecycle.md)
- [Retrieval design](architecture/retrieval-design.md)
- [Integration design](architecture/integration-design.md)

## Architecture decision records

- [0001 · Local-first runtime](decisions/0001-local-first.md)
- [0002 · SQLite as canonical storage](decisions/0002-sqlite-storage.md)
- [0003 · MCP stdio for agent integration](decisions/0003-mcp-integration.md)
- [0004 · Python for the initial core](decisions/0004-python-core.md)
- [0005 · Project and worktree identity](decisions/0005-project-isolation.md)
- [0006 · Immutable revisions with a current head](decisions/0006-memory-revisioning.md)
- [0007 · Deterministic Git and file evidence checks](decisions/0007-git-aware-validation.md)
- [0008 · FTS5-first scoped retrieval](decisions/0008-search-strategy.md)
- [0009 · Explicit capture and local trust boundaries](decisions/0009-security-and-privacy.md)
- [0010 · Evidence-aware cross-agent handoff MVP](decisions/0010-mvp-scope.md)
