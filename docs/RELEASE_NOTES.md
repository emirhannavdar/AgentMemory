# AgentMemory 0.2.0

Give your coding agent read-only **Git Diff Preflight**, **Git Architecture**, and **Historical Risk Analysis** alongside local SQLite project memory and MCP session handoffs. The CLI, **14 stdio MCP tools**, and local dashboard share one local SQLite database with no required cloud service, API key, or telemetry.

## Install or upgrade

Use Python 3.12+, Git, and uv. Back up an existing database with `agentmemory backup --output before-upgrade.sqlite3` in a private directory outside the repository. Specify the same custom `--db` if applicable. After the PyPI upload, install or upgrade and run the following in a Git project:

```sh
uv tool install --upgrade agentmemory-local==0.2.0
agentmemory doctor --mcp
agentmemory git scan --limit 200
agentmemory git preflight --staged
agentmemory git architecture
```

Restart your agent after upgrading. Refresh older Git scan caches once (`agentmemory git refresh` or `agentmemory git scan --limit 200`) to upgrade to snapshot `FORMAT = 7`; saved decisions, revisions, errors, and checkpoints remain intact. Restore a full backup to a new file with `agentmemory restore --from before-upgrade.sqlite3 --db recovered.sqlite3`.

## Highlights since 0.1.0

- **Git Diff Preflight & deterministic V1 reintroduction checks (`git preflight --staged/--working-tree/--base`, `git_diff_preflight`):** Review changed files, ecosystem-scoped manifest dependency deltas, previously removed dependencies, exact reverted blobs (with confidence separation), and previously deleted files without persisting raw diff hunks or reading untracked files.
- **Git Architecture (`git architecture`, `git_architecture`, Dashboard Architecture tab):** Inspect directed Python module and Python/JS/TS workspace package edges, exact Tarjan SCC cycle presence separated from bounded cycle examples, entry points, unresolved imports, and strictly topology-inferred layers inside deterministic UTF-8 byte budgets.
- **Historical Change Risk (`git risk`, `git_preflight(include_risk=true)`, Dashboard Pre-change Review):** Surface repeated fixes, reversals, linked errors, and stale decisions per file while separating file-level coverage from unrelated repository exclusions and keeping genuinely incomplete history explicitly `unknown`.
- **Exact UTF-8 byte budgets & snapshot consistency:** Enforce strict 1,024–32,768 UTF-8 byte budgets across all budgeted MCP tools (including `git_diff_preflight` manifest issues, `git_explain` rename lineage, and coverage `gaps`) and validate a single coherent snapshot identity across live diff, saved findings, and lineage reads.
- **Standards-based dependency & Python import parsing (`FORMAT = 7`):** Parse Python requirements with `packaging.requirements` (handling whitespace, extras, markers, and PEP 503 names), preserve scoped npm and long hyphenated package names, track `filtered_dependencies` and import/identifier truncations explicitly, and distinguish `fully_inspected`, `partially_inspected`, and `skipped` scan metrics.
- **Official MCP Registry launch readiness:** Expose the `agentmemory-local` console entry point for `uvx --no-config agentmemory-local==0.2.0 --worktree <path>`, ship the validated `2025-12-11` `server.json` manifest, and include the PyPI ownership marker for `registry.modelcontextprotocol.io`.

Git observations can be incomplete. A revert cannot establish intent by itself. Connected agents may send retrieved data to their configured models. Live Claude Code and Cursor handoffs remain unverified; community handoff reports are welcome in GitHub Discussions.

[Setup](https://github.com/emirhannavdar/AgentMemory/blob/v0.2.0/docs/agent-setup.md) · [Preflight & Risk](https://github.com/emirhannavdar/AgentMemory/blob/v0.2.0/docs/preflight.md) · [Git Architecture](https://github.com/emirhannavdar/AgentMemory/blob/v0.2.0/docs/git-architecture.md) · [MCP Tools](https://github.com/emirhannavdar/AgentMemory/blob/v0.2.0/docs/MCP.md)
