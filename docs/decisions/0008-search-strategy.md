# FTS5-first scoped retrieval

**Status: Proposed**  
**Date: 2026-12-11**

## Context

Early tasks include finding exact file paths, prior decisions and error strings.

## Decision drivers

Low resource use, clear reasons and reproducible results.

## Considered alternatives

- FTS5/BM25 is lightweight and handles exact lexical cues, with weak paraphrase recall.
- Semantic-only improves concept matches but adds models, versioning and weaker match explanations.
- Hybrid search covers lexical and semantic cues, with tuning, multiple indexes and operational costs.

## Proposed decision

Start with bound FTS5 lexical queries, eligibility and deterministic byte budgeting. Add optional semantic candidates only after comparative tests.

## Positive consequences

Low setup, simple benchmark, readable ranking.

## Negative consequences

Limited transfer across languages and terminology.

## Risks

Tokenizer surprises, ranking drift and budget-driven recall loss.

## Validation criteria

Track P@K, R@K, MRR, stale-active, output bytes and P95, with Turkish and English fixtures.

## References

Accessed or reviewed 2026-12-11. [Retrieval design](../architecture/retrieval-design.md) · [SQLite FTS5](https://sqlite.org/fts5.html)
