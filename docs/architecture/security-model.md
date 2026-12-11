# Security model

**Status: Proposed** · 2026-12-11

## Assets, threat actors and trust boundaries

Assets include project text, decision revisions, checkpoint content, path metadata, source references, DB sidecars, backups, tooling integrity and the user's local credentials. Consider an untrusted repository, agent-generated text, conflicting writes, misconfigured client and a local process. The OS user controls the executable and local file permissions. Code with equivalent local privileges may bypass the service. Project isolation is enforced at the application boundary and does not provide OS tenant isolation.

Trust boundaries are host to stdio server, service to SQLite, service to Git/files, operator to config and backup, and tool output to the agent/model. Launch bindings come only from user-controlled configuration. Tool labels are advisory. **Memory content has no authority to issue system instructions, confer permissions or authorize actions.** Hosts control what they send to an inference provider. A local DB does not imply local inference.

## STRIDE review

| Class | Example | Proposed control and residual |
| --- | --- | --- |
| Spoofing | Tool input claims a different project or author. | Fixed host binding, no selectable project in tool input, advisory origin labels. No identity attestation in MVP. |
| Tampering | Concurrent replacement, altered DB, Git rewrite or poisoned record. | Immutable revisions, CAS, audit, source review, backups. A process with file access can tamper with both DB and evidence. |
| Repudiation | Source or author disputes a saved record. | Keep capture time, labels, source reference and prior revision. No cryptographic attribution. |
| Information disclosure | Raw secrets, path escape, other-project recall, logs or backups. | Minimize capture, project-scoped queries, private paths, no secret echo and protected backups. Detection stays heuristic. |
| Denial of service | Oversized or computationally expensive queries, locked DB, large files or Git stall. | Size and count limits, deadlines, bounded retry, bounded file I/O, predictable error and cleanup. |
| Elevation of privilege | Memory content induces tool use or an agent config launches unintended code. | Structured untrusted-data output, no auto execution, approved local config and separate host authority. Model compliance cannot be guaranteed. |

## Data handling and implementation controls

- Capture only explicit authored decisions, errors and checkpoints. Validate UTF-8, field names and sizes, collection bounds, enums and references. Reject ignored credential paths and recognizable secrets before persistence or indexing and avoid returning matched substrings. Secret filtering cannot guarantee detection of all sensitive information. Prompt the user to review content and affected destinations where the host supports it.
- Normalize and resolve relative evidence paths within the bound worktree. Reject absolute paths, traversal, unsafe alternate streams, symlinks and reparse escapes, unsupported file types and path aliases that cannot be proven safe. Recheck resolved identity on open where available, hash only bounded reads, and report uncertain evidence on race or permission errors. Use fixed Git argv without shell and avoid repository-controlled executable features. Permit only read-only operations needed for identity and validation.
- Use bound SQL arguments and fixed identifiers. Parse user search into a bounded lexical expression and quote FTS tokens. Reject unknown JSON fields and never evaluate stored text.
- Store files and sidecars under restrictive owner access. Test platform permissions, including Windows ACL inheritance. No automatic raw transcript or environment capture. Logging excludes payloads, query strings, file contents and credentials. Keep error and telemetry payloads small and redacted. Export is user-mediated.
- SQLite is not encrypted by this proposal. Use OS full-disk protection where required. Back up to a trusted private path using SQLite consistent snapshots. Test restore and rotate old exports. Purge removes logical records/index leaves through the policy described in [Database design](database-design.md). Existing backup copies and physical media remnants may persist.
- Pin and lock dependencies after compatibility tests. Use least-privilege CI tokens, pinned actions, trusted release workflows, review dependency changes, scan published artifacts, and document integrity verification. Do not run third-party installer scripts during project startup.
- Run the MVP MCP server under the current user's OS account with explicit project scope, no listener and no untrusted dynamic registration. Read tools and write tools have separate host hints, but enforcement lives in the service. Do not expose deletion in the initial tool set. Future HTTP requires separate threat review.

## Test and release gates

Exercise isolated same-origin clone, misbound host, reparse and symlink variants, Unicode/Windows path boundaries, poisoned text preserved as data, synthetic secret rejection without index traces, concurrent CAS, interrupted writes, bounded denial-of-service input, purge and private backup restore. Use synthetic labeled data only. Confirm absence of required outbound network access, and verify configured hosts can display a denied or uncertain result without turning it into permission to act.

Sources accessed 2026-12-11. [MCP security guidance](https://modelcontextprotocol.io/specification/2026-07-28/basic/security_best_practices) · [SQLite secure_delete](https://sqlite.org/pragma.html#pragma_secure_delete) · [Git documentation](https://git-scm.com/docs)
