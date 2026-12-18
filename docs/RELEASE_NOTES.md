# AgentMemory v0.3.0

Stable release expanding AgentMemory to **16 stdio MCP tools**, **Decision Guardrails**, **Portable Memory Export & Import**, **Local Branch History Preview**, **VS Code MCP setup (`.vscode/mcp.json`)**, privacy-safe **`agentmemory doctor --json`**, and **`FORMAT = 11`** scan coverage & npm dependency group discovery — all backed by one local SQLite database with no required cloud service, API key, or telemetry.

## Install or upgrade

Use Python 3.12+, Git, and uv. Back up an existing database with `agentmemory backup --output before-upgrade.sqlite3` in a private directory outside the repository. Specify the same custom `--db` if applicable. After the PyPI upload, install or upgrade and run the following in a Git project:

```sh
uv tool install --upgrade agentmemory-local==0.3.0
agentmemory doctor --mcp --json
agentmemory git scan --limit 200
agentmemory git preflight --staged
agentmemory git branches --only-diverged
```

Restart your agent after upgrading. Refresh older Git scan caches once (`agentmemory git scan --limit 200`) to upgrade to snapshot `FORMAT = 11`; saved decisions, revisions, Error Memory, checkpoints, and backups remain intact. Restore a full backup to a new file with `agentmemory restore --from before-upgrade.sqlite3 --db recovered.sqlite3`.

## Highlights since 0.2.0

- **Decision Guardrails (`type = "guardrail"` TOML plugins, #90, #129):** Opt-in, deterministic dependency and static module/package boundary rules evaluated read-only across `agentmemory health`, `git preflight`, `git preflight --staged/--working-tree/--base`, MCP, and Dashboard — reporting explicit `unknown` instead of silently passing when scan or manifest coverage is incomplete. Includes ready-to-validate examples in `examples/plugins/`.
- **VS Code MCP Setup (`agentmemory setup --client vscode`, #131):** Register worktree-scoped `.vscode/mcp.json` (`servers.agentmemory`, `type: "stdio"`) alongside Codex, Claude Code, and Cursor with `--uvx`, `--dry-run`, and Dashboard **Agents** status checks.
- **Portable Memory Export & Import (`export --format portable`, `import --dry-run`, #91):** Versioned `schema_version = 1` bundles containing active review-free decisions and Error Memory with canonical SHA-256 integrity verification (corruption detection, not authorship), secret re-filtering, zero-mutation dry runs, single-transaction SQLite rollback, duplicate skipping, conflict reporting, and cross-project/clone isolation.
- **Local Branch History Preview (`agentmemory git branches [--only-diverged]`, #78, #128):** Bounded, read-only preview of commits unique to other local `refs/heads/*` branches outside `HEAD` with cross-branch deduplication, `outside_head` provenance labels, and zero database or Git state mutations.
- **Architecture & Dependency Evolution (`git_architecture_diff`, `git_dependency_history`, #67, #88, #89, #93, #42, #43, #44):** Two new read-only MCP tools (16 total), static JS/TS relative imports, npm declaration groups (`dependencies`, `devDependencies`, `peerDependencies`, `optionalDependencies`) with multi-group tracking (`old_groups`/`new_groups`), Python CLI script discovery, persistent HEAD vs historical scan coverage breakdowns (`FORMAT = 11`), and interactive Dashboard architecture node focus.
- **Reliability & CLI/UX upgrades (#94, #118, #123, #127, #130, #144, #33, #29):** Cut Windows single-project backup staging latency ~20x with a single `os.fsync()` before atomic `os.link()`, hardened SQLite usage counter write concurrency, added privacy-safe `agentmemory doctor --json`, added read-only `agentmemory cleanup --report [--json]` maintenance summaries, added `plugin list --json` and `plugin validate --json`, added Dashboard Memory health **Copy CLI command** (`agentmemory health --json`) with clipboard fallback, added a 60-result overflow refinement hint in the Dashboard `Ctrl+K` palette, and added a cross-platform disposable named-project walkthrough.

## Community contributors

A warm thank-you to our external contributors whose PRs shipped in `v0.3.0`:

- `@abubokkor-cse` — npm dependency groups & strict constraint allowlist (#119) and cross-platform disposable project walkthrough (#120)
- `@k48561276-a11y` — JSON output for `plugin list` and `plugin validate` (#135), `--only-diverged` filtering for `git branches` (#137), read-only `cleanup --report` maintenance summaries (#140), and privacy-safe `agentmemory doctor --json` (#147)
- `@exitliqllm` — `require-decision-key.toml` and `guardrail-no-momentjs.toml` plugin examples (#138) and Dashboard Memory health **Copy CLI command** button (#142)

Git observations can be incomplete. A revert cannot establish intent by itself. Connected agents may send retrieved data to their configured models. Live Claude Code, Cursor, and VS Code handoff reports are welcome in GitHub Discussions.

[Setup](https://github.com/emirhannavdar/AgentMemory/blob/v0.3.0/docs/agent-setup.md) · [Plugins & Guardrails](https://github.com/emirhannavdar/AgentMemory/blob/v0.3.0/docs/plugins.md) · [Preflight & Risk](https://github.com/emirhannavdar/AgentMemory/blob/v0.3.0/docs/preflight.md) · [MCP Tools](https://github.com/emirhannavdar/AgentMemory/blob/v0.3.0/docs/MCP.md)
