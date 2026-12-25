# AgentMemory v0.4.0 — Redis demo, project status and expanded Git dependency discovery

Try `agentmemory demo --dashboard` to see a staged dependency checked against an actual revert in a disposable repository. No agent account or Redis service is needed. The terminal version is `agentmemory demo`.

## What changed

- `agentmemory status --json` reports project counts, memory health, saved Git coverage and local MCP registrations. It does not report sign-in or live connectivity.
- Preview a pinned launch update with `agentmemory setup --client codex --uvx --upgrade --dry-run`. Omit `--dry-run` to apply it. The worktree and database binding stay intact. Disabled and custom entries are no longer reported as verified.
- Git diff preflight detects reintroduced configuration keys in supported manifests. Use `--explain` for search ranking and preflight omissions, and `--fail-on-violation` to return exit code 3 for guardrail violations.
- Dashboard findings can copy relative paths while preserving a review draft. Portable exports batch evidence reads. Use `setup --remove --dry-run` with a client to preview unregistering it.

- Git scans, dependency history, diff preflight and dependency guardrails include direct Go (`go.mod`) and Rust (`Cargo.toml`) dependencies. Go module names keep their case. Unresolved Cargo workspace aliases are reported as a coverage gap; a dependency guardrail with no verified match returns `unknown` rather than `pass`.
- npm dependency history records declaration-group changes, including exact manifest renames. Synthetic preflight benchmarks report latency, response budgets and coverage, including inconclusive cases; they are not production accuracy measurements.
- The MCP setup guide clarifies isolated stdio checks and checkpoint retry semantics.

Thanks to the contributors behind #158, #163, #164, #166, #167, #168, #169, #170, #172 and #178.

## Upgrade after publication

Back up the database first. For a custom store, use the same `--db` for each project command.

```sh
uv tool install --upgrade agentmemory-local==0.4.0
agentmemory status
agentmemory git scan
agentmemory doctor --mcp --json
```

Git snapshot format 13 marks older scans stale. Refresh once per worktree using your previous scan scope. Saved decisions, checkpoints and portable v1 files need no migration. The MCP tool count remains 16. Restart your client after updating its launch configuration.

[First-run and upgrade guide](https://github.com/emirhannavdar/AgentMemory/blob/v0.4.0/docs/first-run.md)
