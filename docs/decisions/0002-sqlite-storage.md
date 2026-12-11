# SQLite as canonical storage

**Status: Proposed**  
**Date: 2026-12-11**

## Context

Multiple desktop host processes share structured records and revisions.

## Decision drivers

Atomicity, FTS, deployment cost, recovery and portability.

## Considered alternatives

- SQLite embeds transactions and FTS with low setup, with one writer per DB.
- PostgreSQL provides concurrent writes and remote administration, with managed or self-hosted service overhead.
- JSON is portable and inspectable, with whole-file writes and bespoke advisory locking, indexing and migration.
- Markdown is human-editable and Git-friendly, with text merge/deletion complexity and a derived index.
- Embedded KV stores can provide fast local persistence, with bespoke relational and text-index logic.

## Proposed decision

Use standard-library SQLite and FTS5 in a private per-user DB. Verify WAL suitability on local disks.

## Positive consequences

Strong integrity and easy local distribution.

## Negative consequences

Single-writer serialization, derived index and versioned migrations.

## Risks

Lock starvation, non-local filesystems and faulty migration or backup.

## Validation criteria

Measure parallel clients, run crash/restore tests, require all supported Python builds to pass FTS5 capability probe.

## References

Accessed or reviewed 2026-12-11. [Database design](../architecture/database-design.md) · [SQLite WAL](https://sqlite.org/wal.html)
