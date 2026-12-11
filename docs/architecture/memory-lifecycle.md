# Memory lifecycle

**Status: Proposed** · 2026-12-11

## Categories and initial scope

| Category | Decision for MVP | Validation or retention |
| --- | --- | --- |
| Architecture decision | First-class decision, with key, value, rationale and optional evidence. | Project, worktree or commit scope; deliberate revision and source checks. |
| Error and solution | First-class error with symptom and remedy. | Relevant environment tags, optional code/source evidence. |
| Task state and session summary | Structured checkpoint with objective, completed work, remaining action and optional blockers. | Retained per local session, bounded output and recency. Transcript import deferred. |
| Project fact, coding convention, dependency information | Future structured types. | File references, or manifest and lockfile evidence, before marking verified. |
| Security constraint | Deferred dedicated category. | Provenance and human review. No ability to modify governing policy. |
| User preference | Deferred across-project category. | Explicit permission and isolated control when considered. |
| Temporary working memory | Deferred separate TTL feature. | Expiry and purge semantics when needed. |

## Write and review model

An explicit store operation validates fields, scope and bounded user-authored content and rejects recognizable secrets. Store author label, evidence references, observed checkout/ref/commit, and UTC time. A record can be kept as Draft by the CLI or explicitly activated. Active means accepted for consideration, with separate read-time eligibility. Agent assertions remain attributed observations. Evidence matching proves current inputs match captured evidence, with no inference of correctness.

Content updates create ordered immutable snapshots in a lineage, referencing prior revision. Expected revision protects against concurrent overwrites. The previous revision becomes Superseded in the history. An intentional rollback creates another revision with cited prior revision and fresh validation. An exact retry uses its write receipt. A bounded exact fingerprint can identify duplicate content within the same scope. Two agents independently recording the same logical decision with different wording should not cause destructive deduplication. Similarity-based decisions await benchmarks.

## Lifecycle and checkout eligibility

Store the durable states Draft, Active and Archived on the current memory. Superseded is derived for older revisions. Needs Review, Stale and Conflicted are checkout-dependent outcomes. Stale means a previously validated record requires revalidation against changed or missing required evidence. Needs Review covers unavailable data, uncertain observation or manual review. Both exclude active delivery and are surfaced with reason. A changed file does not prove that a recorded claim is wrong.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Active: Explicit activation
    Active --> Superseded: New revision takes the head
    Active --> NeedsReview: Validation uncertain
    Active --> Stale: Required evidence changed
    Active --> Conflicted: Incompatible eligible decisions
    NeedsReview --> Active: Evidence reviewed
    Stale --> Active: Evidence restored or revision verified
    Conflicted --> Active: Explicit resolution
    Draft --> Archived: Archive
    Active --> Archived: Archive
    NeedsReview --> Archived: Archive
    Stale --> Archived: Archive
    Conflicted --> Archived: Archive
    Archived --> Active: Restore and revalidate
    Archived --> [*]: Permanent purge
~~~

Effective states in the diagram are evaluated per checkout. Only archive and activation change the durable lifecycle state. Purge first archives or performs the logical equivalent in one transaction. Older revisions remain inspectable until purge.

| Scope | Eligibility |
| --- | --- |
| Project | Explicit project-wide scope, eligible in bound worktrees if any required evidence matches. Unverified notes are labeled. |
| Worktree | Exact canonical worktree binding. Names alone do not confer eligibility. Dirty changes are checked for relevant evidence. |
| Commit | Recorded commit must be reachable from current HEAD and required file evidence must match the actual checkout. Detached HEAD works with object evidence. A shallow/missing object or Git timeout is uncertain. A known diverged commit is out of scope, even if a branch name is reused. |

Capture records the exact observed state. Never auto-attach a Git verdict to a non-Git project. Required file hash is evaluated against bounded bytes in the receiving worktree, including dirty changes. Renames or changed bytes require review unless the old path and required content are restored. Commit ancestry says history contains an object. Reverts and worktree changes can still invalidate supporting evidence. Git/files can change after the observation. Mark results point-in-time and include scoped identifiers.

## Conflicts, retrieval and failure cases

Use the decision key and normalized structured value. Compare eligible lineages of equal effective scope for one topic. Scope precedence is exact worktree, then applicable commit, then project-wide. Multiple incompatible reachable commit records at the same precedence are a conflict unless an explicit revision or resolution relation settles it. A specific applicable record with uncertain evidence suppresses fallback to a less specific decision for the same key until reviewed. An out-of-scope record does not shadow an unrelated branch. When a conflict is detected, withhold competing values from active context and expose reasons and IDs. Only an explicit human action resolves it. Phase 3 can persist review history across independent lineages.

Retrieval excludes archived and superseded revisions by default. CLI can inspect historical or review records using project scope. Checkpoints link by scoped IDs and can tolerate missing records by returning a reason summary, without substituting another record silently. Duplicate requests and interrupted writes preserve transaction consistency. If Git disappears, required-evidence records become review-only, and intact project-only observations can still be read from an already valid bind under the documented scope policy.

Sources accessed 2026-12-11. [Git merge-base](https://git-scm.com/docs/git-merge-base) · [Git worktree](https://git-scm.com/docs/git-worktree) · [Revision ADR](../decisions/0006-memory-revisioning.md)
