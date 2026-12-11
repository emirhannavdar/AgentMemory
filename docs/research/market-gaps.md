# Market gaps and product positioning

Accessed **2026-12-11**. Evidence comes from a purposive issue sample and project documentation. Repeated reports establish real failure modes. They do not establish prevalence, payment intent, or an unmet market for a specific solution.

## Observed developer problems

| Problem | Public evidence | Inference and test |
| --- | --- | --- |
| Installed does not mean usable on Windows | A closed report describes a healthy worker whose context hook hung. December reports separately describe initialization failures and an installer failure with a junction. An older Agent Memory report describes Windows setup friction in Codex Desktop; current upstream documentation describes a native configuration path. [Historical Agent Memory report](https://github.com/rohitg00/agentmemory/issues/1104) · [Current Agent Memory instructions](https://github.com/rohitg00/agentmemory/blob/main/docs/plugins/codex-local.md). [#958](https://github.com/thedotmack/claude-mem/issues/958) · [#6908](https://github.com/thedotmack/claude-mem/issues/6908) · [#7034](https://github.com/thedotmack/claude-mem/issues/7034) | Cold-start reliability and visible diagnostics are concrete needs. Record first successful tool call in real host versions and a workspace containing spaces. |
| Automatic context can delay work or inject unwanted content | Reports describe semantic per-prompt injection blocking the worker and model-addressed marketing content entering context. Official settings include bounded startup time and configurable observation depth. [#7019](https://github.com/thedotmack/claude-mem/issues/7019) · [#6517](https://github.com/thedotmack/claude-mem/issues/6517) · [Settings](https://github.com/thedotmack/claude-mem/blob/main/docs/public/configuration.mdx) | Explicit, budgeted recall trades automation for predictable scope. Measure latency, bytes and whether the agent restores the correct next action. |
| Multiple local clients introduce contention and configuration drift | MCP Memory Service documents lock errors and clients selecting different databases. Rohit G00's plugin docs describe duplicate capture, visible daemon failures and potentially committed timeouts. [Multi-client guide](https://github.com/doobidoo/mcp-memory-service/blob/main/docs/integration/multi-client.md) · [Codex plugin](https://github.com/rohitg00/agentmemory/blob/main/docs/plugins/codex-local.md) | Make project scope and DB health inspectable. Test simultaneous writes and idempotent retries. The first source is maintainer troubleshooting evidence. |
| Handoffs can become misleading after code changes | Continuity and Totem explicitly validate evidence state. MemTrace researches memory alignment with repository state. [Continuity](https://github.com/cubiix3/continuity) · [Totem](https://github.com/emiliano-go/totem) · [MemTrace](https://github.com/Homy-Xu/MemTrace) | Existing products recognize and address the problem. The unverified gap is easier, auditable handling of branches, revisions and uncertain evidence in the same user workflow. |
| Native notes and transcripts are fragmented by host | Native Claude and Codex docs describe separate guidance and memory surfaces. Continuity and deja-vu document cross-agent fixtures or handoff flows. [Claude memory](https://code.claude.com/docs/en/memory) · [Codex instructions](https://developers.openai.com/codex/guides/agents-md) · [deja-vu](https://github.com/vshulcz/deja-vu) | Current alternatives already address continuity. Test whether explicit checkpoints improve correctness compared with a short manual handoff note. |

## Opportunity scoring

Scores are design judgment on a 1–5 scale. Higher value, differentiation, adoption and measurability are favorable. Higher engineering effort, upkeep and security exposure are costly.

| Strategy | Value | Differentiation | Effort | Upkeep | Exposure | Adoption | Measurable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Small explicit handoff with Git-aware eligibility and revision reasons | 5 | 3 | 3 | 2 | 2 | 4 | 5 |
| Frictionless universal transcript indexing and automatic recall | 4 | 2 | 5 | 5 | 5 | 4 | 4 |
| Git-versioned portable notes as the primary store | 4 | 2 | 3 | 3 | 4 | 4 | 4 |
| Local semantic/graph memory platform | 3 | 2 | 5 | 5 | 3 | 3 | 3 |

## Recommended position and priorities

**Resume coding across agents with project decisions checked against the destination worktree.** Lead with one public Claude Code-to-Codex demo. Capture decisions and checkpoints explicitly, carry file/commit evidence and immutable revisions, return auditable inclusion or exclusion reasons under a byte budget, and explain how to review uncertain records. Use exact conflict detection for a structured decision key before considering semantic contradiction. Prioritize validation, isolation and onboarding ahead of automated transcript import, embeddings, dashboard, plugins or sync.

## Validation requirements

Use identical synthetic fixtures with manual notes, Continuity, Totem and deja-vu. Log setup effort, unrelated-project exposure, stale active-context rate, first correct record, user review effort and task completion. Conduct trial interviews around the last real cross-agent switch, with permission and without collecting repository data. Record existing workarounds and benchmark setup failures. Comparable competitor behavior or negligible savings would favor contributing to an existing tool or narrowing to auditable decision revisions. See [Benchmark strategy](benchmark-strategy.md).

## References

The linked reports and maintainer guides were accessed 2026-12-11. The sample is subject to self-selection, title and status changes, varying versions and reporting bias. No runtime reproduction or market survey was performed.
