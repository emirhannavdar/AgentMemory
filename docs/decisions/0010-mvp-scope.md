# Evidence-aware cross-agent handoff MVP

**Status: Proposed**  
**Date: 2026-12-11**

## Context

The closest competitors already offer local stores, provenance and handoff. The project needs a concrete, testable workflow.

## Decision drivers

End-to-end usefulness, small scope, fair benchmark and no extra infrastructure cost.

## Considered alternatives

- CLI-only is fastest to build and a valid Phase 1 milestone, with no cross-agent product proof.
- A small Claude Code/Codex handoff covers the main hypothesis with manageable integration cost.
- A dashboard, broad agent coverage, embeddings and automatic capture expand reach, with longer delivery and higher maintenance.

## Proposed decision

Phase 1 ships a CLI core internally. Phase 2 proves a two-host handoff with decisions, errors, checkpoints, SQLite/FTS5, revision CAS, bounded recall and Git evidence reasons.

## Positive consequences

Clear first demo and benchmarkable scope.

## Negative consequences

Manual capture and only two supported hosts initially.

## Risks

Alternatives prove equally good, or users omit manual checkpoints.

## Validation criteria

Run matched baselines, zero fixture leakage and stale-active records, then demonstrate a successful handoff from fresh sessions.

## References

Accessed or reviewed 2026-12-11. [MVP](../MVP.md) · [Market gaps](../research/market-gaps.md) · [Benchmark strategy](../research/benchmark-strategy.md)
