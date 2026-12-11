# Project and worktree identity

**Status: Proposed**  
**Date: 2026-12-11**

## Context

Linked Git worktrees need to share durable records while independent clones must remain separate.

## Decision drivers

Predictable binding, sensitive data isolation, safe path resolution, low config overhead.

## Considered alternatives

- Canonical project root is simple but splits linked worktrees.
- Git common directory plus UUID joins linked worktrees and distinguishes independent clones. Moves and path reuse require handling.
- Origin URL would automatically combine clones, but URLs change and may describe different local trust contexts.
- Explicit project UUID only supports arbitrary groupings, with manual setup and accidental cross-binding risk.
- Per-project DB strengthens file and lock separation, at additional file lifecycle cost.

## Proposed decision

Map canonical Git common directory or explicit non-Git root to local UUID; keep separate worktree binding. Use application-level filters plus project-composite FKs in one user DB.

## Positive consequences

Natural same-repo sharing and scoped cross-agent tools.

## Negative consequences

Moves need explicit rebind and DB remains readable to the OS user.

## Risks

Path spoofing, reuse and concurrency. One store does not promise side-channel separation.

## Validation criteria

Test same remote independent clone, nested repositories, symlink/reparse aliases, worktree and non-Git cases.

## References

Accessed or reviewed 2026-12-11. [Git worktree](https://git-scm.com/docs/git-worktree) · [Database design](../architecture/database-design.md)
