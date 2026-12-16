# Local TOML plugins

Import a local UTF-8 TOML file up to 16 KiB from **Plugins**. Expand the installed entry to inspect its rule or template and enable it. Choose **Run health check** or **Export decisions**. Removing a plugin requires confirmation and leaves your original TOML file in place.

![Plugin settings with a local evidence rule](assets/plugins.png)

## Try the examples

Run from this checkout after `uv sync --locked`. Use the same project and database for all operations. Project commands accept `--project` and `--db` after the subcommand.

```sh
uv run agentmemory plugin validate examples/plugins/require-evidence.toml
uv run agentmemory plugin install examples/plugins/require-evidence.toml
uv run agentmemory plugin list
uv run agentmemory plugin enable require-evidence
uv run agentmemory health
uv run agentmemory plugin disable require-evidence
uv run agentmemory plugin remove require-evidence --yes
```

The registry stores an imported copy in `plugins.sqlite3` under the local AgentMemory data directory. Its scope combines the database path and project identity. Linked worktrees share it. A new clone or restored database path has a separate scope. Installed plugins start disabled. Remove and reinstall to replace one. Project snapshots exclude the registry. Keep your TOML sources for recovery.

## Version 2

Use a unique lowercase name of up to 64 characters starting with a letter, followed by letters, digits or hyphens. Supply a printable description of 1–256 characters. Unknown keys are rejected.

```toml
version = 2
name = "review-long-notes"
type = "health-rule"
description = "Flag decisions that need a shorter summary."

[rule]
field = "body_length"
operator = "gt"
value = 1000
severity = "info"
message = "Consider shortening the rationale."
```

Each rule has one condition. Severity accepts `info` or `warning`. Messages use the same constraints as descriptions. Matching a decision only adds a finding.

| Field | Operator | Value |
|---|---|---|
| `has_evidence`, `has_key` | `equals` | Boolean |
| `age_days`, `body_length` | `gt` | Nonnegative integer, strictly greater than the threshold |
| `title`, `body` | `contains` | Literal case-insensitive text, 1–256 printable characters |

Age uses whole days since the last tracked write. Unknown ages are skipped. Evidence presence is independent of its current validity.

### TODO review example

[examples/plugins/review-todos.toml](../examples/plugins/review-todos.toml) uses `field = "body"` and `operator = "contains"` to flag unfinished decision bodies with an `info` finding. Matching a decision only adds a health finding; it does not change the decision.

Validate the example with the CLI:

```sh
uv run agentmemory plugin validate examples/plugins/review-todos.toml
```

Because `contains` is case-insensitive and inspects only the configured field, a decision matches only when its body contains `TODO` (or `todo`):

- **Matches (`info` finding):** title `Review cache invalidation`, body `TODO: confirm the cache invalidation strategy.`
- **Does not match:** title `TODO: review cache invalidation`, body `The cache invalidation strategy has been confirmed.`

## Templates

```sh
agentmemory plugin install examples/plugins/decision-summary.toml
agentmemory plugin enable decision-summary
agentmemory export --installed decision-summary --output notes.txt
```

An export uses `type = "export"` and a `template` in place of the rule. Use `$id`, `$title`, `$body` or `$$`. Version 2 allows up to 32 substitutions per record. The dashboard limits custom downloads to 16 MiB. Use the CLI for larger exports. CLI direct file use with `export --plugin path.toml` supports both the original version 1 templates and version 2 exports, without installing them.

The loader accepts data only. It provides no executable code, expression evaluation, remote loading or SQL. Template output is plaintext. Active decisions with unresolved conflicts or stale evidence are skipped. Potential credentials stop export. Always review outputs before sharing.

For a contribution, include a small example, the expected matches or output and tests using synthetic data. See [contribution guidelines](../CONTRIBUTING.md).
