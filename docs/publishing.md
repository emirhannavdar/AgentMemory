# AgentMemory release runbook

The maintainers control all repository changes, workflow dispatches, reviews and releases. The local build under `dist/v0.1.0rc4` is a rehearsal. **Only use the validated-pair artifact from the final main commit for publication.** Keep main at that revision through both index verifications. Do not upload local benchmark logs.

This procedure selects the rc channel throughout. For a final version use the [stable checklist](stable-release-checklist.md).

## 1. Prepare access once

1. In [GitHub environments](https://github.com/emirhannavdar/AgentMemory/settings/environments), create `testpypi` and `pypi`. Restrict deployments to the selected branch `main`. Use a required reviewer if an independent maintainer is available.
2. Sign in to the two separate index accounts. Configure the following GitHub Trusted Publishers for project `agentmemory-local`, owner `emirhannavdar`, repository `AgentMemory`. For a new project use a pending publisher. If the name is already owned, verify ownership before continuing. Never put passwords or tokens in source or issues.

| Index | Workflow filename | GitHub environment |
|---|---|---|
| [TestPyPI](https://test.pypi.org/manage/account/publishing/) | publish-testpypi.yml | testpypi |
| [PyPI](https://pypi.org/manage/account/publishing/) | publish-pypi.yml | pypi |

See [Trusted Publishing setup](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/). A pending configuration does not reserve a name.

## 2. Review and merge

Review the staged diff. Exclude databases, local client configuration, credentials, models and dist. Push the release branch and open a pull request into main. Wait for the three core jobs. Resolve failures before merging. Once merged, use the exact main commit SHA in all remaining steps.

## 3. Validate one pair

From [Actions](https://github.com/emirhannavdar/AgentMemory/actions), run **Release validation** on main. The Ubuntu build checks the lock, audits dependencies, checks metadata and creates the wheel and sdist once. Windows, Linux and macOS each verify the hashes, run core tests and clean setup, then install both files separately. The macOS-only workflow is optional for independent rebuilds. Its output is outside the publishing path.

PowerShell equivalents follow. Replace the example variables with actual numeric run IDs from the Actions URLs. Stop on any failed command.

```powershell
gh workflow run release-validation.yml --ref main -f channel=rc
gh run list --workflow release-validation.yml --limit 3
$validation = Read-Host "Successful validation run ID"
gh run watch $validation --exit-status
$sha = gh run view $validation --json headSha --jq .headSha
$folder = "dist/validated-$validation"
gh run download $validation --name validated-pair --dir $folder
if ((Get-Content "$folder/COMMIT" -Raw).Trim() -ne $sha) { throw "Wrong commit" }
uv run --no-project --python 3.12 python scripts/release_gate.py $folder
```

Use a synced checkout of that commit. Run a live handoff from a fresh Git worktree with the [repository installation prompt](agent-setup.md). Check the installed source revision, record a synthetic decision with evidence, an error and a checkpoint. Pass its ID to a fresh session. Confirm the next step and solution, then verify changed evidence and clone isolation. Keep hosted results, live model calls and direct MCP probes separate. Missing Claude Code or Cursor credentials do not block the Codex RC.

## 4. Rehearse on TestPyPI

Run **Publish TestPyPI** on main with the validation run ID. Wait for every job, including verification. The job compares the published metadata and downloaded bytes with the approved pair, then installs those files directly. Dependencies resolve from the standard package index. This avoids mixing test and production indexes.

```powershell
gh workflow run publish-testpypi.yml --ref main -f channel=rc -f validation_run=$validation
gh run list --workflow publish-testpypi.yml --limit 3
$testRun = Read-Host "TestPyPI run ID"
gh run watch $testRun --exit-status
```

## 5. Publish a GitHub pre-release

After the TestPyPI check and live Codex review pass, use the approved SHA and downloaded files. Keep the release marked as a pre-release. Review the release notes before submitting.

```powershell
gh release create v0.1.0rc4 --target $sha --prerelease --title "AgentMemory v0.1.0rc4 — Review project evidence before editing" --notes-file "$folder/RELEASE_NOTES.md" "$folder/agentmemory_local-0.1.0rc4-py3-none-any.whl" "$folder/agentmemory_local-0.1.0rc4.tar.gz" "$folder/SHA256SUMS"
```

## 6. Publish the identical pair to PyPI

Only the manual **Publish PyPI** workflow requests production publishing permission. It verifies both successful run IDs, checks that the public pre-release tag resolves to the same commit, compares all three GitHub assets, and repeats the TestPyPI checks before the OIDC upload. Verification then downloads and checks the production files.

```powershell
gh workflow run publish-pypi.yml --ref main -f channel=rc -f validation_run=$validation -f test_run=$testRun
gh run list --workflow publish-pypi.yml --limit 3
```

Wait for the final verification job. Record both index URLs, the tag, commit, workflow URLs, platform results and checksums. Confirm installation in a fresh environment with `python -m pip install agentmemory-local==0.1.0rc4` and `agentmemory doctor --mcp` in a Git project.

## 7. Publish to the official MCP Registry (`registry.modelcontextprotocol.io`)

> **Current status (`0.2.0` live):** `agentmemory-local==0.2.0` (14 MCP tools, `agentmemory-local` console script, and the `<!-- mcp-name: io.github.emirhannavdar/agentmemory -->` PyPI README marker) is live on PyPI and published to the Official MCP Registry (`io.github.emirhannavdar/agentmemory` `0.2.0` via [Publish MCP Registry #50047526127](https://github.com/emirhannavdar/AgentMemory/actions/runs/50047526127)). Automated client prompts for required `packageArguments` (`--worktree`) still depend on individual Registry client support; clients that do not prompt require a manual `--worktree` entry.

### Generated launch command and client worktree binding

Standard MCP Registry clients targeting `registryType: "pypi"` with `runtimeHint: "uvx"` assemble the launch command from `server.json` as:

```sh
uvx --no-config agentmemory-local==<version> --worktree /absolute/path/to/your/git-worktree
```

- **Executable selection:** `pyproject.toml` exposes `agentmemory-local = "agentmemory.mcp_server:main"` alongside `agentmemory` (CLI) and `agentmemory-mcp` (MCP stdio) so `uvx agentmemory-local==<version>` invokes the MCP server directly.
- **Mandatory `--worktree` binding:** `agentmemory.mcp_server` requires `--worktree <path>` (exiting with code `2` if omitted) and never guesses the repository from the client's working directory. `server.json` declares `--worktree` (`isRequired: true`, `format: "filepath"`) and optional `--db` under `packageArguments`. Clients that do not prompt for `packageArguments` require a manual configuration entry supplying `--worktree`.
- **Startup isolation:** `--no-config` prevents `uvx` from reading repository `uv.toml` or `pyproject.toml` files in the current working directory. Note that `uvx` does not pass Python `-I`, so environments with an untrusted `PYTHONPATH` should clear `PYTHONPATH` or prefer `agentmemory setup --client <codex|claude|cursor>` (which launches `python -I -m agentmemory.mcp_server --worktree <path>`).

### Five-step publishing sequence (for `0.2.0` and later)

After the matching PyPI release is live, publish the root [`server.json`](../server.json) manifest to the official [MCP Registry](https://registry.modelcontextprotocol.io) in this exact order:

1. **Prepare and validate `server.json`.** Bump `pyproject.toml` and `server.json` (`version` and `packages[0].version`) together, confirm `name` (`io.github.emirhannavdar/agentmemory`), `packages[0].registryType` (`pypi`), `packages[0].identifier` (`agentmemory-local`), `runtimeHint` (`uvx`), `runtimeArguments` (`--no-config`), `packageArguments` (required `--worktree`, optional `--db`), and `transport.type` (`stdio`) validate against the official `2025-12-11` schema, and run `uv run --locked --offline --no-sync pytest tests/test_release_docs.py -q`.
2. **Confirm the PyPI ownership marker in `docs/PYPI.md`.** Because `pyproject.toml` sets `readme = "docs/PYPI.md"`, verify `docs/PYPI.md` includes the package description and the exact HTML comment:
   ```markdown
   <!-- mcp-name: io.github.emirhannavdar/agentmemory -->
   ```
3. **Publish the matching PyPI release** (for example `0.2.0`) containing both that `docs/PYPI.md` and the `agentmemory-local` console script via steps 3–6 above.
4. **Verify live PyPI package metadata** exposes `<!-- mcp-name: io.github.emirhannavdar/agentmemory -->` in the published description on `https://pypi.org/pypi/agentmemory-local/json` (independently from the local `docs/PYPI.md` file).
5. **Publish `server.json` to `registry.modelcontextprotocol.io`** either by dispatching `.github/workflows/publish-mcp-registry.yml` on `main` (uses GitHub OIDC via `mcp-publisher login github-oidc` after verifying the live PyPI marker and binary SHA-256) or locally with the official `mcp-publisher` CLI, then verify Registry-generated installation in a disposable Git worktree.

## Failure recovery

If a check fails, stop promotion. For a verification failure after upload, inspect the published files and rerun only failed verification jobs where possible. Never overwrite an existing version, move a published tag or substitute rebuilt files. If published contents must change, prepare a new RC number and repeat all checks. Changing main also requires a new validation run.
