# Deterministic Git and file evidence checks

**Status: Proposed**  
**Date: 2026-12-11**

## Context

A remembered fact may cease to fit a target worktree after divergence, revert or local changes.

## Decision drivers

Explainable checks, durable scopes, bounded latency, conservative failure.

## Considered alternatives

- Commit ancestry alone is cheap but misses reverts and dirty changes.
- Current file hash alone directly checks bytes but cannot disambiguate branch scope or commit-only claims.
- Combine scope, commit ancestry and bounded required file evidence. More checks and possible false review events.
- Semantic verification could infer meaning across changes, with model cost and nondeterministic outcomes.

## Proposed decision

Use project, worktree and commit scope with bounded live evidence. Use review states for changed or unavailable required evidence. Avoid inferring truth from a matching hash.

## Positive consequences

Explainable eligibility and branch-aware handoff without a model.

## Negative consequences

A harmless file edit can trigger review. Reads are point-in-time.

## Risks

TOCTOU, shallow history, rebase, huge files and filesystem edge cases.

## Validation criteria

Run divergent worktrees, detached HEAD, dirty tracked content, revert, missing object and unknown Git fixture tests.

## References

Accessed or reviewed 2026-12-11. [Git merge-base](https://git-scm.com/docs/git-merge-base) · [Lifecycle](../architecture/memory-lifecycle.md)
