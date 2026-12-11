# Local-first runtime

**Status: Proposed**  
**Date: 2026-12-11**

## Context

Project memory may contain proprietary code context. The developer switches agents on one machine with a zero mandatory infrastructure budget.

## Decision drivers

User custody, offline core, no hosting cost, recovery.

## Considered alternatives

- Local-only provides low operational burden and limits automatic disclosure, with manual backups and limited sharing.
- Cloud-first simplifies multi-device access and team administration, with network dependence and tenancy requirements.
- Local-first with optional sync can add portability later, with nontrivial merge, key and deletion semantics.

## Proposed decision

Use an offline-capable local core with explicit local storage. Defer sync and cloud.

## Positive consequences

Low setup and no mandatory paid component for AgentMemory.

## Negative consequences

One machine is the scope of persistence and users own backup and restore.

## Risks

Local processes and backups can expose data. A host can forward tool output to a provider.

## Validation criteria

Perform CRUD, FTS and stdio with outbound network disabled. Verify recovery on a separate local store.

## References

Accessed or reviewed 2026-12-11. [System design](../architecture/system-design.md) · [Security model](../architecture/security-model.md)
