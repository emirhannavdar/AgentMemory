# Git discovery measurements

Run `uv run python benchmarks/git_discovery.py` and `uv run python benchmarks/git_questions.py` from this checkout. Both use temporary local repositories with synthetic data.

## Scan cost

Windows, CPython 3.12.15, Git 2.56.0.windows.1. One observation per condition, with other test activity on the machine. Cold means an empty SQLite cache. The OS cache was not flushed. Warm repeats the same HEAD. Delta adds one commit. Wide requests up to 1,000 commits after the delta. Each fixture updates a single Python file. The inventory has one inspected file and zero skipped files on scans that read the tree. Warm runs skip the tree entirely.

| Total commits | Phase | Window | New commits analyzed | Seconds | Peak MiB | Git calls | Reader bytes | SQLite growth in bytes | Findings | Reply bytes |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | cold | 100 | 100 | 1.327 | 0.26 | 18 | 26655 | 286720 | 102 | 7886 |
| 100 | warm | 100 | 0 | 0.574 | 0.12 | 10 | 9265 | 0 | 102 | 7886 |
| 101 | delta | 101 | 1 | 1.277 | 0.31 | 18 | 9721 | 4096 | 103 | 7886 |
| 101 | wide | 101 | 0 | 0.899 | 0.31 | 15 | 9420 | 0 | 103 | 7886 |
| 1000 | cold | 200 | 200 | 1.419 | 0.41 | 19 | 53197 | 421888 | 202 | 7887 |
| 1000 | warm | 200 | 0 | 0.556 | 0.14 | 10 | 18606 | 0 | 202 | 7887 |
| 1001 | delta | 200 | 1 | 1.15 | 0.53 | 18 | 18970 | 0 | 202 | 7887 |
| 1001 | wide | 1000 | 799 | 2.175 | 1.99 | 23 | 230496 | 1097728 | 1002 | 7888 |
| 10000 | cold | 200 | 200 | 1.411 | 0.41 | 19 | 53198 | 421888 | 202 | 7887 |
| 10000 | warm | 200 | 0 | 0.62 | 0.14 | 10 | 18606 | 0 | 202 | 7887 |
| 10001 | delta | 200 | 1 | 1.127 | 0.53 | 18 | 18971 | 0 | 202 | 7887 |
| 10001 | wide | 1000 | 799 | 2.432 | 1.93 | 23 | 230496 | 1101824 | 1002 | 7888 |

Time covers the scan call. Peak is Python allocation tracing, excluding native Git and SQLite allocations. Git calls include identity checks. Reader bytes count bounded plumbing stdout and exclude auxiliary identity checks. SQLite growth measures file length, so a zero delta can reflect reuse of allocated pages. Reply size measures the formatted JSON summary with an 8,192-byte budget. The script checks identical repeated results, compares incremental results with a fresh database excluding project-specific IDs, and verifies the expanded window count. These figures do not predict performance on a large monorepo.

## Five questions before saving any decisions

| Question | Expected signal | Observed |
|---|---|---|
| Which storage library appears in the cache module? | Python import | `sqlite3` |
| What starts the CLI? | Python script target | `cache:main` |
| Which direct dependency disappeared? | Removal and current manifest | `redis` |
| Which test references the module? | Static import candidate | `test_cache.py` |
| Why was the change reverted? | Explicit reason or unknown | Reason unknown |

At the 8,192-byte budget, all five expected signal sets matched with zero additional or missing values, and the short fixture retained every record. These checks establish an import and possible test relationship, not runtime behavior or test success.

The three-commit fixture used **1,410 bytes** for Git patches, subjects and bodies plus current source, compared with **6,258 bytes** for the structured overview including citations at the 8,192-byte budget. The tiny example costs **4,848 extra bytes**. The structured result omits arbitrary implementation details and full patches. No token savings or general precision claim follows from these examples.

### Budget trade-off on the five-question fixture

Reusing the same three-commit synthetic snapshot (`uv run python benchmarks/git_questions.py`) across smaller byte budgets shows which signals drop first while keeping every returned observation tied to a path or commit:

| Budget | Actual UTF-8 bytes | Omitted records | Omitted answers | Explicit `Reason unknown` | Signals retained |
|---:|---:|---:|---:|---:|---|
| 1024 | 873 | 14 | 4 | 0 | `entry` |
| 2048 | 1992 | 11 | 3 | 0 | `store`, `entry` |
| 4096 | 4058 | 6 | 0 | 1 | `store`, `entry`, `removed`, `tests`, `reason` |
| 8192 | 6258 | 0 | 0 | 1 | `store`, `entry`, `removed`, `tests`, `reason` |

At 1,024 and 2,048 bytes, the revert record is omitted due to budget limits (`omitted_answers` = 4 and 3) rather than returned with an explicit `Reason unknown`. At 4,096 bytes, all five target signals are retained even though 6 lower-priority records are omitted.