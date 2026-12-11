# Database design

**Status: Proposed** · 2026-12-11

## Store and identity

SQLite provides atomic local transactions, indexes, local backup and FTS5 through the Python standard library. Use one DB in a private per-user app data directory by default. Proposed location is Local AppData on Windows, Application Support on macOS and XDG_DATA_HOME (with local fallback) on Linux. Use a verified canonical local filesystem path. DB, WAL, SHM, exports and backups share the trust boundary.

| Design | Advantage | Cost |
| --- | --- | --- |
| One local DB per user | One schema, easy backup, project binding across agents and worktrees. | One writer across projects, larger impact from scope bugs and aggregate corpus timing. |
| One DB per project | Separate locking and clearer movement or deletion boundary. | More lifecycle and registration logic, migrations/backups per database and repeated files. |
| Git-tracked canonical notes with derived DB | Human diff and cloning with Git. | Merge semantics, private data exposure and reconciliation between Git and index. |

Use a persisted random project ID mapped to a canonical identity. In Git, derive the registry key from the canonical common Git directory. In a non-Git project, require explicit canonical root. Distinct clones remain separate even with the same remote. Register a worktree root separately. Track old and new path mappings explicitly on a user-mediated move, without deriving trust from an origin URL or path string alone. Treat unexplained path reuse as requiring re-registration. See [Project isolation ADR](../decisions/0005-project-isolation.md).

## Logical schema

~~~mermaid
erDiagram
    PROJECT ||--o{ WORKTREE : owns
    PROJECT ||--o{ MEMORY : scopes
    MEMORY ||--|{ REVISION : versions
    REVISION ||--o{ EVIDENCE : cites
    PROJECT ||--o{ SESSION : scopes
    SESSION ||--o{ CHECKPOINT : records
    REVISION ||--o{ CHECKPOINT : represents
    PROJECT ||--o{ CONFLICT : scopes
    REVISION ||--o{ CONFLICT : participates
~~~

All domain foreign keys include project_id so cross-project associations fail at the DB boundary. Random opaque IDs are used at the API boundary. Times are UTC.

| Table | Keys and fields | Constraints and indexes |
| --- | --- | --- |
| projects | project_id PK, registry kind/key, created time | UNIQUE(kind, canonical_key). |
| worktrees | PK(project_id, worktree_id), root, last observed ref and commit | UNIQUE(project_id, canonical_root); project FK. Store Git object IDs as text without assuming SHA-1 length. |
| memories | PK(project_id, memory_id), scope kind/key, memory kind, optional topic key, head revision number, lifecycle status | Composite FK from head to own revision, initially deferred for creation. CHECK allowed scope/type/status; index(project_id, scope_key, kind, topic_key). |
| revisions | PK(project_id, memory_id, rev_no), prior revision, payload, normalized fingerprint, author label, origin, ref/commit snapshot, created time | Immutable while retained. Prior FK points to same lineage; enforce sequential insert and CAS on head. Index timestamp and fingerprint inside project. No state changes alter the revision payload. |
| evidence | PK(project_id, memory_id, rev_no, evidence_no), type, relative path, digest and algorithm, commit or user attestation, required flag | Composite revision FK, bounded lists, uniqueness within normalized evidence set. Store references and digests, no evidence file body. |
| sessions | PK(project_id, session_id), optional origin ID and host label, created/updated times | Origin IDs are advisory. Attach worktree when observed. |
| checkpoints | PK(project_id, checkpoint_id), session ID, checkpoint revision reference, created time | Composite FKs to session and checkpoint revision. Index(project_id, session_id, created_at). |
| write_receipts | PK(project_id, operation, request_key), request digest, result IDs, created time | Same key plus same input returns original result. Same key with different input is a conflict. Define retention around deletion and supported retry window. |
| conflicts | PK(project_id, conflict_id), decision key, ordered revision-pair refs, disposition and review metadata | UNIQUE on sorted project/revision pair where open. Materialized conflict tracking is a Phase 3 candidate; MVP enforcement at read time keeps scope semantics small. |

Use a derived FTS5 table over eligible-to-index current revisions, with a dedicated integer index key mapped to the scoped revision. Store/project-map SQL columns are not authoritative for ranking if stale. Keep mapping and FTS changes in the same transaction as head changes. Index safe terms for paths, titles and bodies. Scope with an authoritative project join and filter before LIMIT, optionally add an indexed opaque scope token when needed. FTS global BM25 statistics may vary across projects, so a globally shared DB gives no strong side-channel isolation. No snippets from excluded project rows. See [Retrieval design](retrieval-design.md).

## Transactions and integrity

Turn on foreign_keys on every connection. A write reserves SQLite's single writer for a short BEGIN IMMEDIATE transaction. Validate sizes, filters and initial Git evidence outside the lock, record the capture observation, then commit revision, conditional head change, index and receipt together. Serialize changes to the same lineage with expected head checks. Return stable errors on duplicate or stale updates. Run readers with short snapshots. Propose WAL only on a compatible local filesystem and after contention tests. Busy timeout starts at 1 second as a target setting, with bounded caller retry for replay-safe operations and no retry on invalid input. Checkpoint outside write requests and monitor WAL growth. Journal mode should be initialized centrally during store creation/migration.

Use versioned forward migrations with a single migrator, backup before changes, schema-version check and rollback on failure where SQLite allows. Reject incompatible newer DBs. Verify integrity_check and foreign_key_check on copies and compare source/index counts or rebuild the derived index. Prefer SQLite online backup over copying a live DB file. Restore into a separate location, validate it and replace under controlled exclusive access after closing all clients.

Archive preserves revisions. A purge removes compatible dependent evidence, FTS rows, session checkpoints, conflict and receipt references in a transaction. Resolve circular head FK deletion by deferring the FK during the transaction and running consistency checks. Avoid dangling checkpoint links by removing the checkpoint reference or returning a redacted missing status. Rebuild/checkpoint maintenance can reduce retained free pages. Any deletion guarantee excludes old backup copies and filesystem remnants. List and manage backup retention separately.

## Performance and open questions

Benchmark 1k to 100k records. Avoid eager Git reads over the whole corpus. Keep DB snapshots separate from bounded evidence reads, and use a limited recheck of selected revision heads before returning. Compare busy wait levels, cold startup, cache effects and optional DB-per-project isolation. Test FTS5 availability in each supported distribution before locking the dependency strategy.

Sources accessed 2026-12-11. [SQLite FTS5](https://sqlite.org/fts5.html) · [WAL](https://sqlite.org/wal.html) · [Foreign keys](https://sqlite.org/foreignkeys.html) · [Backup API](https://sqlite.org/backup.html) · [Git worktree](https://git-scm.com/docs/git-worktree)
