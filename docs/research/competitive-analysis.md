# Competitive analysis

Accessed **2026-12-11**. Rolling counts and release information describe a public snapshot.

## Executive summary

A local database, MCP, shared recall, and semantic search are established approaches. Continuity is the closest end-to-end competitor. Totem and MemTrace overlap with evidence freshness and repository-aware retrieval. Deja-vu sets the baseline for broad session import and production adoption. Rohit G00's Agent Memory presents both a discovery problem and a mature alternative. Evaluate a small workflow around explicit decision capture, visible revision history and deterministic handoff eligibility in the destination worktree.

## Method and labels

The 16 supplied GitHub links resolved to public repositories. The Hindsight link redirects to its canonical owner. Added nine adjacent or closer repositories, including MemTrace. Sources include repository metadata, default-branch commit listings, release listings, protocol and setup docs, selected implementation artifacts and issue reports. No competitor code ran for this review.

- **V — Verified:** directly observed registry or API fact, or behavior independently reproduced with the method recorded. Feature behavior below has no V claims.
- **D — Documented:** explicitly described in technical docs, code, or release notes.
- **P — Partial:** adjacent, opt-in, scoped, or narrower than the comparison criterion.
- **N — Not Supported:** upstream explicitly excludes the behavior within the stated scope.
- **U — Unknown:** insufficient evidence. **L — Planned:** explicitly on an upstream roadmap.

## Adoption and maintenance

Open counts from the repository API include issues and potentially pull requests. Contributor totals are API pagination estimates, excluding anonymous entries. Verified commit fields show default-branch commit date and abbreviated SHA. Push date is a separate activity proxy. Release is latest visible via the sampled API or named in docs. API access limits prevented collecting every field. Public demand, install base and maintenance quality cannot be inferred directly from counts.

| Repository | Stars / forks | Contributors | Open items | License signal | Primary language | Last push UTC | Commit | Release signal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [agentmemory](https://github.com/rohitg00/agentmemory) | 30871 / 2759 | 80 | 386 | Apache-2.0 | TypeScript | 2026-12-10 | d23b2d1a 2026-12-10 | v0.9.35 2026-12-06 |
| [memryzed](https://github.com/hamzaarja/memryzed) | 0 / 0 | 1 | 0 | Apache-2.0 (README) | Rust | 2026-06-19 | 8ad98ddb 2026-06-19 | v0.7.1 2026-06-13 |
| [agentmem](https://github.com/virling/agentmem) | 0 / 0 | U | 1 | U (unclassified) | JavaScript | 2026-12-04 | 52f57635 2026-11-30 | U |
| [agent-memory-mcp](https://github.com/ipiton/agent-memory-mcp) | 46 / 13 | 2 | 0 | MIT | Go | 2026-11-24 | 1794edb1 2026-11-24 | v0.19.1 2026-11-24 |
| [mcp-memory-service](https://github.com/doobidoo/mcp-memory-service) | 2204 / 450 | 190 | 28 | Apache-2.0 | Python | 2026-12-10 | d913de36 2026-12-10 | v13.3.0 2026-12-08 |
| [mem0ry4ai](https://github.com/cremenescu/mem0ry4ai) | 1 / 0 | 1 | 0 | GPL-2.0 | Python | 2026-11-24 | f5b61eae 2026-11-23 | v0.22.0 2026-11-24 |
| [cross-agent-memory-kit](https://github.com/internetyev/cross-agent-memory-kit) | 12 / 2 | U | 0 | MIT | Python | 2026-11-06 | U | U |
| [agent-memory-sqlite](https://github.com/Urthella/agent-memory-sqlite) | 1 / 0 | U | 0 | MIT | TypeScript | 2026-10-30 | f5acf70d 2026-10-30 | U |
| [mem0](https://github.com/mem0ai/mem0) | 70335 / 8411 | U | 1166 | Apache-2.0 | Python | 2026-12-09 | 50d6f443 2026-12-08 | [Node SDK v3.3.1](https://github.com/mem0ai/mem0/releases/tag/ts-v3.3.1) |
| [letta](https://github.com/letta-ai/letta) | 25711 / 2704 | U | 0 | Apache-2.0 | U | 2026-10-18 | 8816d3a8 2026-10-18 | U |
| [graphiti](https://github.com/getzep/graphiti) | 33465 / 3459 | U | 570 | Apache-2.0 | Python | 2026-12-10 | 73499b82 2026-12-08 | U |
| [basic-memory](https://github.com/basicmachines-co/basic-memory) | 4908 / 402 | U | 94 | AGPL-3.0 | Python | 2026-12-11 | U | U |
| [claude-mem](https://github.com/thedotmack/claude-mem) | 122536 / 10711 | U | 91 | Apache-2.0 | TypeScript | 2026-12-11 | U | [v17.3.5](https://github.com/thedotmack/claude-mem/releases/tag/v17.3.5) |
| [cognee](https://github.com/topoteretes/cognee) | 33947 / 3621 | U | 598 | Apache-2.0 | Python | 2026-12-10 | U | v1.6.11 (README history) |
| [serena](https://github.com/oraios/serena) | 32115 / 2212 | U | 184 | U (unclassified) | Python | 2026-12-10 | U | U |
| [hindsight](https://github.com/hindsightai/hindsight) | 69912 / 8506 | U | 205 | MIT | Python | 2026-12-11 | U | U |
| [continuity](https://github.com/cubiix3/continuity) | 0 / 0 | U | 14 | Apache-2.0 | TypeScript | 2026-12-01 | U | v0.2.0 (README) |
| [totem](https://github.com/emiliano-go/totem) | 2 / 0 | U | 0 | MIT | Python | 2026-11-27 | U | [v0.11.0](https://github.com/emiliano-go/totem/releases/tag/v0.11.0) |
| [deja-vu](https://github.com/vshulcz/deja-vu) | 1783 / 232 | U | 21 | MIT | Go | 2026-12-11 | U | [v0.25.5](https://github.com/vshulcz/deja-vu/releases/tag/v0.25.5) |
| [pmb](https://github.com/oleksiijko/pmb) | 298 / 34 | U | 1 | Apache-2.0 | Python | 2026-11-11 | U | U |
| [cairntir](https://github.com/pnmcguire480/cairntir) | 7 / 0 | U | 19 | MIT | Python | 2026-12-07 | U | 1.14.1 (README) |
| [agent-memory](https://github.com/hemang-doshi/agent-memory) | 1 / 0 | U | 6 | MIT | TypeScript | 2026-07-18 | U | U |
| [agent-memory-system](https://github.com/rrrrrredy/agent-memory-system) | 0 / 0 | U | 0 | MIT | Go | 2026-11-04 | U | U |
| [beads](https://github.com/gastownhall/beads) | 29568 / 1992 | U | 1837 | MIT | Go | 2026-12-11 | U | U |
| [MemTrace](https://github.com/Homy-Xu/MemTrace) | 11 / 0 (GitHub page) | U | U | U | Python (manifest) | U | U | DeepSWE reference checkout |

## Direct profiles and trade-offs

| Product | Storage and workflow | Strength and limitation relevant to this project |
| --- | --- | --- |
| rohitg00/agentmemory | TypeScript, persistent local daemon with Claude Code/Codex/Cursor among other integrations, plus standalone stdio mode. | Broad hooks, SDK, skills, UI and installation ecosystem. Codex plugin documentation distinguishes project metadata from a security boundary, and documents configuration combinations that can duplicate capture. [Codex integration](https://github.com/rohitg00/agentmemory/blob/main/docs/plugins/codex-local.md) |
| Memryzed | Rust and a local SQLite file. Three memory scopes, stdio, session checkpoints, CLI review of proposed facts. | Simple local architecture with several clients, including Claude Code, Codex, and Cursor. Background capture adds a policy boundary that explicit capture can avoid. [Repository](https://github.com/hamzaarja/memryzed) |
| virling/agentmem | JavaScript project memory, agent configuration and automatic capture/reinjection. | Broad host positioning and direct overlap. Persistence internals and evidence-validity guarantees require further review. [Repository](https://github.com/virling/agentmem) |
| ipiton/agent-memory-mcp | Go MCP binary and semantic memory search. | Strong distribution comparison for a native cross-platform binary. Evidence-aware handoff remains unverified. [Repository](https://github.com/ipiton/agent-memory-mcp) |
| MCP Memory Service | Python, SQLite with local ONNX option, hosted or hybrid choices, stdio and REST. Agent tags and consolidation. | Broad integration and processing options. Multi-client notes document lock timeouts and configuration drift. [Multi-client guide](https://github.com/doobidoo/mcp-memory-service/blob/main/docs/integration/multi-client.md) |
| mem0ry4ai | Python, Markdown and Git authority, derived SQLite FTS5, optional Ollama. Claude Code hooks and generic MCP. | Audit and rollback via Git, trust-gated capture and lexical-first search. Git-tracked note workflows carry separate publication and merge concerns. [Repository](https://github.com/cremenescu/mem0ry4ai) |
| Cross-Agent Memory Kit | Python hooks and retrieval skill layered on MCP Memory Service. Claude Code, Codex, Cursor and others, with optional Cloudflare sync. | Demonstrates install and adoption workflow. Extra service and per-host lifecycle behavior increase integration surface. [Repository](https://github.com/internetyev/cross-agent-memory-kit) |
| agent-memory-sqlite | TypeScript MCP and SQLite FTS5, documented zero native dependencies. | FTS5 and lightweight MCP are direct overlaps. Branch provenance and drift policy are unverified. [Repository](https://github.com/Urthella/agent-memory-sqlite) |
| Basic Memory | Python, canonical Markdown notes with entities and relations, local and hosted paths, multiple MCP hosts. | Human-editable files and Obsidian considerably improve portability. Cloud sync conflict handling concerns edits and synchronization. Worktree evidence eligibility remains open. [Repository](https://github.com/basicmachines-co/basic-memory) |
| claude-mem | TypeScript, Bun-backed worker, hooks, AI summaries and context injection. Docs describe SQLite/FTS and hybrid search. | Adoption benchmark with multiple agent integrations. Worker startup, hook reliability, and model use bring latency/privacy trade-offs. [Open issues](https://github.com/thedotmack/claude-mem/issues) |
| Continuity | TypeScript, SQLite and FTS5, source hashes, fixed project bindings, isolated worktree sources, handoff and byte-budgeted audit. | Closest direct overlap, including a documented real Claude Code → Codex fixture. Installation uses a release tarball and Node or a source build. Compare rather than assume a usability advantage. [Repository](https://github.com/cubiix3/continuity) |
| Totem | Python, SQLite, FTS/hybrid retrieval, code evidence and verification timestamps, via CLI and MCP. | Evidence drift can retract verification and appear in warnings. Tests must compare the precise worktree eligibility contract and required setup. [Repository](https://github.com/emiliano-go/totem) |
| deja-vu | Go, indexes local agent histories, lexical recall, redacted curated notes, handoff and recovery. | Strongest direct baseline for wide agent coverage and shared history. Uses existing transcript stores and tracks staleness and supersession. Compare explicit recording friction and stale context. [Repository](https://github.com/vshulcz/deja-vu) |
| PMB and Cairntir | Python and local SQLite. PMB emphasizes ambient logging, decisions and session restore. Cairntir uses verbatim memories with budgeted, file-anchored and semantic recall. | Both closely match the proposed stack and workflow. They are retrieval and onboarding comparators. [PMB](https://github.com/oleksiijko/pmb) · [Cairntir](https://github.com/pnmcguire480/cairntir) |
| hemang-doshi/agent-memory | TypeScript, local SQLite, hybrid search, decisions and failure lessons, adapters and review checks. | Existing overlap in trust status and test harness. Precise cross-worktree policy uncertain. [Repository](https://github.com/hemang-doshi/agent-memory) |
| Agent Memory System | Go, evidence ledger and private Git projection, verification, promotion and immutable revisions. | Direct precedent for reviewable evidence and recall of an active revision. Explicit review and private Git bring more operational steps. [Repository](https://github.com/rrrrrredy/agent-memory-system) |
| MemTrace | Python harness for Codex CLI and mini-swe-agent, immutable traces, repository state graphs and validated restoration. | Explicit overlap in state-aware restoration and trace supersession. Public cross-client handoff remains unverified, and the release does not claim completed SWE-Milestone or SWE-EVO reproductions. [Repository](https://github.com/Homy-Xu/MemTrace) · [Package manifest](https://github.com/Homy-Xu/MemTrace/blob/main/pyproject.toml) |

## Indirect profiles

| Product | Architecture and competitive relevance |
| --- | --- |
| Mem0 | General Python/JS application memory and configurable retrieval backends. Can be embedded in other products. Assess model and store requirements by deployment. [Repository](https://github.com/mem0ai/mem0) |
| Letta | Stateful agent platform with model-managed memory and persistent agent state. Alternative if the user can move their agent runtime, a higher switching cost for users who keep multiple coding hosts. [Repository](https://github.com/letta-ai/letta) |
| Graphiti | Python temporal knowledge graph, graph driver such as Neo4j/FalkorDB, model extraction, semantic and hybrid search, reference MCP. Temporal reasoning strong, more infrastructure and ingestion complexity. [Repository](https://github.com/getzep/graphiti) |
| Cognee | Python graph/vector memory SDK with session and dataset scopes, MCP tooling and local-model options. Broad ingestion and search pipeline, with cost and complexity distinct from a file-backed decision ledger. [Repository](https://github.com/topoteretes/cognee) |
| Serena | Python MCP toolkit centered on language-server-backed code navigation, symbols and editing, plus project memories. Excellent complementary source of code facts. [Repository](https://github.com/oraios/serena) |
| Hindsight | General retain/recall/reflect system with PostgreSQL-backed deployment and model configuration, plus MCP integration documentation. Useful architecture and benchmark comparison for long-term recall. [Repository](https://github.com/hindsightai/hindsight) |
| Beads and project Markdown | Beads tracks actionable work and dependency state in Dolt. AGENTS.md and native notes give human-readable, low-setup instructions and handoff. [Beads](https://github.com/gastownhall/beads) · [AGENTS.md](https://agents.md/) |

## Feature comparison

Shared requires a documented multi-agent workflow. Scope indicates filtering or binding, with security-grade isolation evaluated separately. Devir means recovery of task state. Evidence means explicit origin. Git includes integration or code evidence tied to Git. Branch requires documented checkout/worktree semantics. History means inspectable revision or supersession. Budget includes bounded retrieval or explicit compression.

| Product | MCP / shared / scope | Semantic / lexical | Handoff / budget | Git / branch | Evidence / validity | Conflicts / history |
| --- | --- | --- | --- | --- | --- | --- |
| rohitg00 | D/D/P | D/D | D/D | P/U | P/U | U/U |
| Memryzed | D/D/D | P/U | D/U | P/U | P/P | U/U |
| virling | D/D/D | U/U | P/P | U/U | U/U | U/U |
| ipiton | D/P/U | D/U | U/U | U/U | U/U | U/U |
| MCP Memory Service | D/D/P | D/U | P/P | U/U | P/U | U/U |
| mem0ry4ai | D/D/D | P/D | D/D | D/U | P/P | U/D |
| Cross-Agent Memory Kit | D/D/P | D/U | P/D | U/U | P/U | U/U |
| agent-memory-sqlite | D/P/U | U/D | U/U | U/U | U/U | U/U |
| Basic Memory | D/D/D | P/D | U/U | P/U | P/U | P/P |
| claude-mem | D/D/P | D/D | P/D | P/U | P/U | U/U |
| Continuity | D/D/D | P/D | D/D | D/D | D/D | D/P |
| Totem | D/P/D | D/D | P/D | D/P | D/D | D/D |
| deja-vu | D/D/D | P/D | D/D | D/P | D/D | P/D |
| PMB | D/D/D | D/D | D/D | P/U | P/P | U/U |
| Cairntir | D/D/D | D/U | D/D | P/U | D/P | U/U |
| hemang-doshi | D/D/D | D/D | U/U | U/U | D/P | P/P |
| Agent Memory System | D/D/D | U/P | P/P | D/P | D/D | D/D |
| MemTrace | U/U/P | U/U | P/D | D/P | D/D | U/D |
| Mem0 | P/P/D | D/P | U/P | U/U | P/U | U/P |
| Letta | P/P/P | D/U | P/D | U/U | P/U | U/U |
| Graphiti | D/P/D | D/D | U/P | U/U | D/D | P/D |
| Cognee | D/P/D | D/D | P/P | U/U | P/U | U/U |
| Serena | D/P/D | P/U | U/U | P/U | P/U | U/U |
| Hindsight | D/P/D | D/D | U/D | U/U | D/P | P/P |
| Beads | U/P/D | U/U | P/P | D/P | P/U | P/D |

## Selected source observations

Static inspection of public source archives found Continuity's core policy marking corrected and source-replaced records as superseded; its SDK resolves linked worktrees through their shared Git directory. This narrows the proposed product gap further. Versioned CAS and explicit provenance in the receiving worktree remain workflow hypotheses to compare, with no uniqueness claim. MemTrace's contracts retain trace identity with canonical digests and require explicit corrective or superseding events to replace recorded evidence. These are static code observations. Neither application was executed. [Continuity policy](https://github.com/cubiix3/continuity/blob/main/packages/core/src/memory/policy.ts) · [Continuity SDK](https://github.com/cubiix3/continuity/blob/main/packages/sdk/src/index.ts) · [MemTrace contracts](https://github.com/Homy-Xu/MemTrace/blob/main/src/memtrace/contracts.py)

## Benchmark and research boundaries

Upstream publisher experiments measure different tasks. Rohit G00 describes coding benchmarks, Hindsight publishes long-term memory evaluations, and Mem0 describes its own memory evaluation. These provide techniques to examine. They do not determine performance on a shared worktree fixture. No latency, token saving or effectiveness claim has been independently reproduced here. Recent reports are discussed in [Market gaps](market-gaps.md). License results marked U require license-text review. Features without an explicit source remain open even where a project appears inactive.

## References

Accessed 2026-12-11. Repository links above lead to source, releases, issues and docs. Additional primary material includes [Continuity's design and verification links](https://github.com/cubiix3/continuity) · [Continuity package manifest](https://github.com/cubiix3/continuity/blob/main/package.json) · [Continuity release history](https://github.com/cubiix3/continuity/releases) · [claude-mem release history](https://github.com/thedotmack/claude-mem/releases), [deja-vu diagnostics](https://github.com/vshulcz/deja-vu/blob/main/docs/json-output.md), [Graphiti MCP docs](https://github.com/getzep/graphiti/tree/main/mcp_server), [GitHub REST repositories](https://docs.github.com/en/rest/repos/repos) and [GitHub REST releases](https://docs.github.com/en/rest/releases/releases).
