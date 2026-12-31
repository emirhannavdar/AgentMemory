# CI and clean installation checks

The CI workflow runs the core test suite and a clean Codex setup on Windows, Linux, and macOS with Python 3.12. It runs on pull requests and pushes to `main`. The workflow uses the committed dependency lockfile and requires no agent accounts or model downloads for the core job.

The clean setup check builds a fresh runtime-only virtual environment from the source checkout. It registers AgentMemory in a temporary Git worktree, repeats setup, and runs `doctor --mcp` as a separate command. It checks all 17 MCP tools in the source checkout, including `git_decisions`, against the live `doctor --mcp` result. It also verifies the worktree and database paths and checks that Git ignores the unchanged project-local configuration. The check uses a temporary database path and asserts setup did not create it.

Run the core CI checks locally from the repository root:

```text
uv sync --locked --python 3.12
uv run --locked --offline --no-sync pytest -q -rs
uv run --locked --offline --no-sync python scripts/check_clean_install.py
```

The clean setup check reuses the uv package cache populated by the first command and installs no development dependencies into its temporary environment. The real-model test is expected to skip in the core suite. The `--offline` flag applies to uv package operations.

### Dashboard browser regressions (Chromium)

CI runs a dedicated Ubuntu Chromium job (`Dashboard browser regressions (Ubuntu Chromium)`) using the test-only `browser` dependency group (`playwright` is kept out of runtime dependencies). Setting `AGENTMEMORY_REQUIRE_BROWSER=1` turns a missing Playwright package or Chromium executable into a failure instead of a skip, and the job verifies that all browser suites ran with zero skips.

Run the browser regression suites locally:

```text
uv sync --locked --python 3.12 --group browser
uv run --locked --offline --no-sync playwright install chromium
AGENTMEMORY_REQUIRE_BROWSER=1 uv run --locked --offline --no-sync pytest -q -rs \
  tests/test_dashboard_browser.py \
  tests/test_architecture_browser.py \
  tests/test_rc3_browser.py \
  tests/test_rc4_browser.py
```

On Windows PowerShell, set `$env:AGENTMEMORY_REQUIRE_BROWSER = "1"` (and optionally `$env:CHROME_PATH` to a local Chrome/Chromium executable) before running `pytest`. Without `AGENTMEMORY_REQUIRE_BROWSER=1`, ordinary local `pytest` runs continue to skip browser tests cleanly when Playwright or Chromium is absent.

To test the real embedding model on Linux, start the CI workflow manually with the `semantic` input enabled. That job installs the optional dependencies, downloads the pinned model once, then runs the semantic and MCP tests. [Running workflows manually](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow) · [Using uv in GitHub Actions](https://docs.astral.sh/uv/guides/integration/github/)
