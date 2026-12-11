# Project status

Updated **2026-12-11**. Current phase **Phase 0 — Research and Design**.

## Completed

- Inspected the Desktop AgentMemory repository, root README, MIT LICENSE and baseline Git status. At start, main tracked origin/main. Existing untracked .idea/ content was outside the documentation scope.
- Inspected 25 competitor/adjacent repositories including the 16 requested URLs, and researched issue signals, name collisions and current MCP and Agent Skills material.
- Drafted the English design, benchmark protocol, proposed scope, ten ADRs, roadmap and linked documentation index.

## Pending and gates

- **In progress:** maintainer review follows delivery. No Phase 1 work has started.
- **Pending validation:** live competitor fixture, user interviews, exact host compatibility, reproducible performance measurements and release name eligibility.
- **Blockers:** Phase 1 awaits explicit maintainer approval. Public GitHub API rate limits left some contributor, commit and release fields unknown. Neither blocks reviewing the current proposals.

## Decisions

- **Existing or accepted baseline:** repository is currently named AgentMemory and contains an MIT LICENSE. Work is documentation-only for this phase. User-set objectives include local data and zero mandatory infrastructure spend.
- **Proposed:** local modular monolith, Python/SQLite/FTS5, one private store per user with project-bound access, stdio MCP and the five-tool minimum, explicit writes and immutable revisions, and conservative Git/file evidence validation. See the [ADR index](README.md#architecture-decision-records).
- **Accepted ADRs:** none.

## Known risks and open questions

Closest competitors may match usability and quality. Explicit capture may be skipped. Windows path, permission and tool process behavior need live testing. Git evidence shows contextual compatibility and can have false review signals. Current project storage gives no protection against other code running with the same filesystem permissions. Token savings, install speed and cross-agent correctness are unmeasured. Decide whether to prioritize explicit Git-aware handoff, whether to accept the single-store isolation model, trial names and the acceptable first-host release boundary.

## Next recommended actions

Maintainer reviews scope and design. After approval, run the same synthetic comparison with Continuity, Totem and deja-vu, and use it to confirm or revise positioning before committing to Phase 1. Prioritize project identity, immutable revisions and scoped FTS5 in the CLI milestone. Conduct exact name checks before package publishing.
