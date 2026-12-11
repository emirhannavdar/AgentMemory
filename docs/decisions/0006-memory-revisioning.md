# Immutable revisions with a current head

**Status: Proposed**  
**Date: 2026-12-11**

## Context

Concurrent agents can change an architectural decision and reviewers need its prior evidence.

## Decision drivers

Auditability, optimistic concurrency, recoverability and deletion.

## Considered alternatives

- Mutable rows simplify CRUD and minimize disk cost but lose history.
- Immutable snapshots with a current head make history and CAS straightforward, with storage growth.
- Full event sourcing permits temporal reconstruction, with event evolution and projection operational complexity.

## Proposed decision

Create immutable revisions, change the head using CAS, and record explicit revisions for rollback. Intentional purge can remove the lineage.

## Positive consequences

Inspectable decisions and no lost overwrites in one lineage.

## Negative consequences

Revision retention uses space and needs deletion policy.

## Risks

Orphaned references, ambiguous operations after retries and conflicting independent lineages.

## Validation criteria

Test concurrent head updates, interrupted writes, explicit rollback history, purge and retry semantics.

## References

Accessed or reviewed 2026-12-11. [Lifecycle](../architecture/memory-lifecycle.md) · [Database design](../architecture/database-design.md)
