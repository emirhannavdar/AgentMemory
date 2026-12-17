import asyncio
import json
import sys

from mcp import Client, StdioServerParameters
from test_git_discovery import commit, git, project as project
from typer.testing import CliRunner

from agentmemory._mcp.launch import server_args
from agentmemory.cli import app
from agentmemory.git_intelligence.decision_links.service import change
from agentmemory.git_intelligence.preflight.diff_service import analyze_diff
from agentmemory.git_intelligence.reader import ScanError
from agentmemory.git_intelligence.service import report as saved_report, scan


def _items(report, kind):
    return [row for row in report["items"] if row.get("kind") == kind]


def test_staged_diff_preflight_catches_reintroduced_dependency_with_linked_evidence(
    project, tmp_path, monkeypatch
):
    root = project.directory
    (root / "pyproject.toml").write_text('[project]\nname="demo"\ndependencies=[]\n', encoding="utf-8")
    (root / "cache.py").write_text("import sqlite3\n", encoding="utf-8")
    (root / "test_cache.py").write_text("import cache\n", encoding="utf-8")
    commit(root, "feat: initial SQLite cache")

    (root / "pyproject.toml").write_text('[project]\nname="demo"\ndependencies=["redis>=5"]\n', encoding="utf-8")
    added_sha = commit(root, "feat: add Redis")
    git(root, "revert", "--no-edit", added_sha)
    revert_sha = git(root, "rev-parse", "HEAD")

    scan(project)
    project.write(
        "add",
        dict(
            title="Keep SQLite local cache",
            body="Offline worker failed with Redis.",
            evidence_paths=["pyproject.toml"],
        ),
    )
    project.write("error", dict(error="Offline Redis timeout", solution="Use SQLite"))
    state = project.read()
    dec_id = int(state["decisions"][0]["id"])
    err_id = int(state["errors"][0]["id"])
    change(project, action="add", decision_id=dec_id, commit=revert_sha)
    change(project, action="add", error_id=err_id, file="pyproject.toml")

    # Stage re-adding Redis in pyproject.toml, plus leave an untracked secret file untouched.
    (root / "pyproject.toml").write_text('[project]\nname="demo"\ndependencies=["redis>=6"]\n', encoding="utf-8")
    git(root, "add", "pyproject.toml")
    (root / "untracked.py").write_text('API_KEY = "sk-1234567890abcdef1234567890abcdef"\n', encoding="utf-8")
    # Also edit cache.py in working tree ONLY (unstaged) to prove staged vs working_tree separation.
    (root / "cache.py").write_text("import sqlite3\n# unstaged edit\n", encoding="utf-8")

    db_before = project.database.read_bytes()
    staged = analyze_diff(project, target="staged")
    assert project.database.read_bytes() == db_before  # strictly read-only

    assert staged["diff"]["target"] == "staged"
    assert [r["path"] for r in _items(staged, "diff_change")] == ["pyproject.toml"]
    assert "untracked.py" not in json.dumps(staged)
    assert "sk-1234567890" not in json.dumps(staged)
    assert [r["dependency"] for r in _items(staged, "diff_dependency")] == ["redis"]

    reintro = _items(staged, "reintroduced_change")
    assert len(reintro) == 1
    assert reintro[0]["signal"] == "dependency"
    assert reintro[0]["dependency"] == "redis"
    assert reintro[0]["historical_commit"] == revert_sha
    assert dec_id in reintro[0]["decision_ids"]
    assert err_id in reintro[0]["error_ids"]
    assert "what changed, not why" in reintro[0]["limitation"]

    # Working-tree diff sees ONLY unstaged cache.py, not staged pyproject.toml or untracked.py.
    wt = analyze_diff(project, target="working_tree")
    assert [r["path"] for r in _items(wt, "diff_change")] == ["cache.py"]
    assert not _items(wt, "reintroduced_change")

    # CLI --staged and --working-tree match service output and reject conflicting flags.
    monkeypatch.chdir(root)
    runner = CliRunner()
    cli_staged = runner.invoke(
        app, ["git", "preflight", "--staged", "--db", str(project.database), "--json"]
    )
    assert cli_staged.exit_code == 0, cli_staged.output
    assert json.loads(cli_staged.stdout)["items"] == staged["items"]

    bad_mix = runner.invoke(
        app, ["git", "preflight", "--staged", "--working-tree", "--db", str(project.database)]
    )
    assert bad_mix.exit_code == 2

    # MCP git_diff_preflight respects 1,024 and 8,192 UTF-8 byte budgets and keeps reintroduction at top priority.
    async def call_mcp():
        params = StdioServerParameters(
            command=sys.executable,
            args=server_args(root, project.database),
            cwd=tmp_path,
            env={"AGENTMEMORY_USAGE": "0"},
        )
        async with Client(params, read_timeout_seconds=20) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            assert tools["git_diff_preflight"].annotations.read_only_hint is True
            small = await client.call_tool("git_diff_preflight", {"target": "staged", "byte_budget": 1024})
            normal = await client.call_tool("git_diff_preflight", {"target": "staged", "byte_budget": 8192})
            bad = await client.call_tool("git_diff_preflight", {"target": "base", "base_ref": "--exec=evil"})
            return small, normal, bad

    small, normal, bad = asyncio.run(call_mcp())
    assert not small.is_error and not normal.is_error
    assert bad.is_error
    assert len(small.content[0].text.encode("utf-8")) <= 1024
    assert len(normal.content[0].text.encode("utf-8")) <= 8192
    assert small.structured_content["items"][0]["kind"] == "reintroduced_change"


def test_reverted_blob_deleted_file_restoration_base_ref_and_binary_handling(project, monkeypatch):
    root = project.directory
    (root / "app.py").write_text("MODE = 'safe'\n", encoding="utf-8")
    (root / "legacy.py").write_text("LEGACY = 1\n", encoding="utf-8")
    commit(root, "feat: baseline")
    base_branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")

    # Introduce a bad blob and revert it; also delete legacy.py.
    (root / "app.py").write_text("MODE = 'broken_v1'\n", encoding="utf-8")
    bad_sha = commit(root, "feat: broken mode")
    git(root, "revert", "--no-edit", bad_sha)
    revert_sha = git(root, "rev-parse", "HEAD")
    (root / "legacy.py").unlink()
    delete_sha = commit(root, "chore: remove legacy module")

    scan(project)

    # Create a feature branch restoring the exact reverted blob, recreating deleted legacy.py,
    # adding an unrelated brand-new file (no false positive), and adding a binary file.
    git(root, "checkout", "-qb", "feature/restore-test")
    (root / "app.py").write_text("MODE = 'broken_v1'\n", encoding="utf-8")
    (root / "legacy.py").write_text("LEGACY = 2\n", encoding="utf-8")
    (root / "fresh_unrelated.py").write_text("OK = True\n", encoding="utf-8")
    (root / "icon.bin").write_bytes(b"\x00\x01\x02\x03binary")
    commit(root, "feat: restore pieces on branch")
    scan(project)

    # Re-check via --base against the pre-feature commit (delete_sha).
    base_report = analyze_diff(project, target="base", base_ref=delete_sha)
    assert base_report["diff"]["target"] == "base"
    assert base_report["diff"]["base_commit"] == delete_sha

    reintro = _items(base_report, "reintroduced_change")
    signals = {(r["signal"], r["path"]): r for r in reintro}
    assert ("reverted_blob", "app.py") in signals
    assert signals[("reverted_blob", "app.py")]["historical_commit"] == revert_sha
    assert ("deleted_file", "legacy.py") in signals
    assert signals[("deleted_file", "legacy.py")]["historical_commit"] == delete_sha
    # Unrelated brand-new file triggers zero reintroduction warnings.
    assert all(r["path"] != "fresh_unrelated.py" for r in reintro)

    binary_change = next(r for r in _items(base_report, "diff_change") if r["path"] == "icon.bin")
    assert binary_change["binary"] is True

    # Invalid base refs are rejected cleanly.
    for invalid_ref in ("-p", "HEAD..main", "bad ref", "HEAD@{0}"):
        try:
            analyze_diff(project, target="base", base_ref=invalid_ref)
            assert False, f"Expected ScanError for {invalid_ref}"
        except ScanError:
            pass

    # Clean empty diff returns structured zero-item report without failing.
    assert not _items(analyze_diff(project, target="staged"), "diff_change")
    assert base_branch  # keep lint clean
