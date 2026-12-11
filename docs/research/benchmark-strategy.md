# Benchmark strategy

Proposed methodology. **No benchmark has run.** Source review date 2026-12-11.

## Objectives and controls

Measure correct project handoff, eligibility, explainability, effort, context size and local execution cost. Use a synthetic two-worktree repo plus an independent clone of the same origin and a non-Git project. Commit fixed fixture versions, relevance labels, query set and task rubric in a future implementation phase. Pin releases or commits, host/model versions, OS, filesystem, Python/SQLite versions, hardware, config, randomization order and prompts. Record failure and skipped cases. No third-party private data.

| Baseline | Role |
| --- | --- |
| No supplemental memory | Fresh sessions, native auto-memory and imports disabled where supported. Same code, prompt and task. |
| AGENTS.md | Same hand-written decision and next action for each system, with the same information and a logged byte budget. Record host differences when native reading is unavailable. |
| Continuity, Totem and deja-vu | Nearest worktree/evidence controls, plus a transcript-based option. Use public defaults first, then a separately labeled matched configuration. |
| AgentMemory lexical MVP | Same structured facts and evidence where supported, followed by an opt-in hybrid comparison if funded by measured need. |

## Fixtures and metrics

Include unchanged evidence, dirty tracked file, file change and revert, rename, missing object, detached HEAD, divergent branch, two different active values under one key, deliberate supersession, export/delete, unrelated project, exact error text, synonyms and Turkish/English cases. Label records per query and worktree before making runs. Test checkpoint recovery with a deterministic CLI/MCP harness first, then live independent hosts. A resumed task must cite correct current decision, honor project boundaries, identify the next action and pass its fixture tests.

- Precision@K is relevant eligible hits divided by K. Missing ranks are nonhits. Recall@K is relevant eligible hits divided by all relevant eligible items. Report queries with zero relevant items separately using abstention accuracy.
- Mean reciprocal rank averages 1 divided by the rank of the first relevant eligible hit, using zero for a miss.
- Stale-memory retrieval rate is ineligible records presented as active divided by active returned records. Also report the percentage of queries with at least one stale hit and distinguish labeled audit items. Cross-project leakage is a separate release gate.
- Handoff continuity records correct current decision, evidence reason and next action in fresh hosts, plus task correctness scored independently. Record successful transfers, time to first successful transfer, configuration steps and user corrections.
- Measure returned context UTF-8 bytes. Record actual host-reported input, output and cached token values where available and compare within one model and harness. Keep different tokenizers separate and report missing telemetry explicitly.
- Report cold startup from launch to successful tool call, warm query P50/P95 including validation, RSS for server/CLI, and main DB plus WAL/SHM bytes. Run 100 or more warm trials per scale and report sample size, OS cache conditions and errors. Include 1k, 10k and 100k synthetic records, and a separate set with attachments and changed evidence.
- Run one writer, two writers and multiple readers. Measure BUSY, timeouts, retry rate, read/write latency and correctness after forced interruption. Assert no lost updates, no duplicate checkpoints after retries and no index mismatch after process restart.

## Reproducibility and release targets

Publish a machine-readable result per run, source commit, fixture version, expected outputs, dependencies and anonymized logs. Repeat cold starts in isolated environments. Separate adaptation effort from result quality, and timing from model behavior. Candidate budgets in [Retrieval design](../architecture/retrieval-design.md) are acceptance hypotheses. The initial gate is zero cross-project leakage and zero seeded invalid decisions silently delivered as current. Compare against the closest tool before making public claims.

## References

Accessed 2026-12-11. [Continuity](https://github.com/cubiix3/continuity) · [Totem](https://github.com/emiliano-go/totem) · [deja-vu](https://github.com/vshulcz/deja-vu) · [FTS5 ranking](https://sqlite.org/fts5.html) · [AGENTS.md](https://agents.md/)
