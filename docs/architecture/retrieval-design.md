# Retrieval design

**Status: Proposed** · 2026-12-11

## Pipeline

1. Bind trusted project and current worktree. Validate query, allowed filters and requested budget. Use metadata-only lookup for empty checkpoint or status requests.
2. Tokenize raw text with a bounded lexical expression, with optional exact identifier and phrase normalization. Quote FTS terms, cap terms and bytes, and use bound SQL parameters. Tests cover English, Turkish characters, paths and punctuation-heavy errors.
3. Retrieve bounded FTS5 candidates with current revision, project, requested types/tags and coarse target scope applied before LIMIT. Use scoped exact topic lookup to establish shadowing or conflicts even when an alternative candidate misses lexical terms. Close the SQLite snapshot promptly and then check file and Git compatibility.
4. Separate eligible results and review metadata. Deduplicate before serialization by logical memory ID or explicit fingerprint. Avoid silently filling with less-specific versions when review blocks the stronger record. Bound candidates and file reads, and report when gates or truncation limit coverage.
5. Apply stable ranking among eligible records. FTS5 BM25 sorts lower scores first. Use BM25 as primary order, with evidence quality and recency as tie-breakers within a small or explicitly defined lexical score band. Show phrase or term-match categories, scope and evidence reasons. Make recent unverified observations distinguishable from verified evidence. Use UTC time and stable IDs for deterministic ties.
6. Pack a bounded summary and review metadata, measured as serialized UTF-8 bytes. Reserve envelope and warning space. Keep record boundaries, offer exact detail via get, and return an omitted-count or incomplete-results flag. Never truncate a reason into an active claim. Host input tokens are measured independently.

## Output and explainability

Each active result has record/revision ID, type, summary, worktree eligibility and a small reason tuple. Reason examples are TERM_MATCH, EXACT_TOPIC, WORKTREE_MATCH, EVIDENCE_MATCH or NO_REQUIRED_EVIDENCE. Review entries include IDs, reason and type, without injecting their old payload into active context. Reasons include EVIDENCE_CHANGED, EVIDENCE_UNAVAILABLE, OUT_OF_SCOPE, CONFLICT, RESULT_LIMIT and SNAPSHOT_CHANGED. Recheck a bounded set of selected heads after file validation, and retry at most once when those records change. Record observed Git state, since no transaction spans Git and SQLite.

## Alternatives and extension

FTS5 makes exact errors, file paths and commands cheap to query. Its tokenizer handles lexical matching, with limited paraphrase and language transfer. Record known query misses in the fixture. A later sqlite-vec/CPU embedding backend may add candidate IDs and scores into an optional hybrid strategy. It must pass the same scope and checkout eligibility policy and expose model name, version and reindex behavior. Delay until repeatable retrieval quality gains justify model, binary and startup cost.

## Proposed targets and evaluation

Start with default output of up to 8 KiB including metadata, a 32 KiB ceiling and 50 lexical candidates. Treat these as tuning parameters. Initial local warm P95 target is 200 ms for 10k short records plus bounded evidence reads. Cold start to listing target is 2 seconds after installation and environment setup. Both are unmeasured on the test fleet. Avoid substituting these for measured results. For benchmark cases, compare Precision@K, Recall@K, MRR, stale-active rate, size, correct next action and abstention. Scope leakage and silent stale inclusion must be zero on seeded fixtures.

Sources accessed 2026-12-11. [SQLite FTS5 and BM25](https://sqlite.org/fts5.html#the_bm25_function) · [Benchmark strategy](../research/benchmark-strategy.md) · [Lifecycle](memory-lifecycle.md)
