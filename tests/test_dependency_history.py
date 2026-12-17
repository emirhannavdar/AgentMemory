"""Targeted tests for #88: git dependency-history CLI and git_dependency_history MCP timeline."""

import asyncio
import json

import pytest
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.dashboard.data import Dashboard
from agentmemory.git_intelligence.dependency_history import (
    analyze_dependency_history,
    classify_constraint_change,
)
from agentmemory.git_intelligence.scan import scan
from agentmemory.git_intelligence.service import review
from agentmemory.mcp_server import build_server
from agentmemory.project import resolve_git_project
from test_git_discovery import commit, git


def _put(root, rel, text):
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    return Dashboard(root, resolve_git_project(root), tmp_path / "dep.sqlite3")


def test_constraint_change_classification_python_and_js():
    assert classify_constraint_change("==4.5.0", "==5.0.0", "python") == "upgraded"
    assert classify_constraint_change(">=4.0", ">=5.0", "python") == "upgraded"
    assert classify_constraint_change("==5.0.0", "==4.5.0", "python") == "downgraded"
    assert classify_constraint_change(">=5.0", ">=4.0", "python") == "downgraded"
    assert classify_constraint_change(">=1.0,<2.0", "~=1.5", "python") == "constraint_changed"
    assert classify_constraint_change(">=4.0", "==5.0", "python") == "constraint_changed"
    assert classify_constraint_change("not-valid!!!", "==1.0", "python") == "unknown"

    assert classify_constraint_change("^1.2.0", "^2.0.0", "javascript") == "upgraded"
    assert classify_constraint_change("2.0.0", "1.5.0", "javascript") == "downgraded"
    assert classify_constraint_change("^1.0.0", ">=1.0.0", "javascript") == "constraint_changed"
    assert classify_constraint_change("latest", "next", "javascript") == "unknown"


def test_python_and_npm_dependency_timeline_events_decisions_and_budget(project, monkeypatch):
    root = project.directory
    # 1. Seed pyproject.toml and package.json without redis/lodash
    _put(root, "pyproject.toml", '[project]\nname = "demo"\nversion = "0.1.0"\ndependencies = []\n')
    _put(root, "package.json", '{"name":"demo","dependencies":{},"devDependencies":{}}\n')
    commit(root, "chore: init manifests")

    # 2. Add redis>=4.0 (runtime) and lodash ^4.17.0 (runtime)
    _put(root, "pyproject.toml", '[project]\nname = "demo"\nversion = "0.1.0"\ndependencies = ["redis>=4.0"]\n')
    _put(root, "package.json", '{"name":"demo","dependencies":{"lodash":"^4.17.0"},"devDependencies":{}}\n')
    commit(root, "feat: add redis and lodash")

    # 3. Upgrade redis>=5.0, move lodash to devDependencies
    _put(root, "pyproject.toml", '[project]\nname = "demo"\nversion = "0.1.0"\ndependencies = ["redis>=5.0"]\n')
    _put(root, "package.json", '{"name":"demo","dependencies":{},"devDependencies":{"lodash":"^4.17.0"}}\n')
    commit(root, "chore: upgrade redis and move lodash to dev")

    # 4. Downgrade redis>=4.5
    _put(root, "pyproject.toml", '[project]\nname = "demo"\nversion = "0.1.0"\ndependencies = ["redis>=4.5"]\n')
    commit(root, "fix: downgrade redis")

    # 5. Ambiguous constraint change >=4.5 -> >=4.5,<6.0
    _put(root, "pyproject.toml", '[project]\nname = "demo"\nversion = "0.1.0"\ndependencies = ["redis>=4.5,<6.0"]\n')
    commit(root, "chore: bound redis upper constraint")

    # 6. Remove redis
    _put(root, "pyproject.toml", '[project]\nname = "demo"\nversion = "0.1.0"\ndependencies = []\n')
    commit(root, "refactor: remove redis")

    # 7. Reintroduce redis==5.2.0
    _put(root, "pyproject.toml", '[project]\nname = "demo"\nversion = "0.1.0"\ndependencies = ["redis==5.2.0"]\n')
    commit(root, "feat: reintroduce redis")

    scan(project)

    # Link a confirmed decision to the removal finding so timeline attaches it.
    from agentmemory.git_intelligence.service import report

    dep_rows = report(project, kind="dependency")["items"]
    removed_row = next(r for r in dep_rows if r.get("dependency") == "redis" and r.get("action") == "removed")
    review(
        project,
        removed_row["id"],
        "decision",
        title="Keep cache local",
        body="Prefer SQLite over Redis for offline workers.",
    )

    py_timeline = analyze_dependency_history(project, "Redis")
    assert py_timeline["state"] == "current"
    assert py_timeline["constraint_scope"] == "manifest_declared"
    events = [item["event"] for item in py_timeline["items"]]
    assert events == ["added", "upgraded", "downgraded", "constraint_changed", "removed", "reintroduced"]
    assert py_timeline["summary"]["reintroduced"] == 1
    assert any(item.get("decisions") for item in py_timeline["items"])
    assert all(item["constraint_scope"] == "manifest_declared" for item in py_timeline["items"])

    js_timeline = analyze_dependency_history(project, "lodash")
    assert [item["event"] for item in js_timeline["items"]] == ["added", "group_changed"]
    moved = js_timeline["items"][1]
    assert moved["old_group"] == "runtime" and moved["new_group"] == "dev"

    # Unknown dependency returns empty timeline with coverage metadata and does not mutate DB.
    before_db = project.database.read_bytes()
    absent = analyze_dependency_history(project, "nonexistent-pkg")
    assert absent["state"] == "current"
    assert absent["items"] == []
    assert absent["summary"]["events"] == 0
    assert project.database.read_bytes() == before_db

    # CLI test
    monkeypatch.chdir(root)
    cli_res = CliRunner().invoke(app, ["git", "dependency-history", "redis", "--db", str(project.database), "--json"])
    assert cli_res.exit_code == 0, cli_res.output
    cli_payload = json.loads(cli_res.stdout)
    assert [i["event"] for i in cli_payload["items"]] == events

    # MCP tool test at tight 1,024-byte budget
    server = build_server(root, project.database, diagnostic=True)

    async def call_mcp():
        return await server.call_tool("git_dependency_history", {"dependency": "redis", "byte_budget": 1024})

    mcp_res = asyncio.run(call_mcp())
    assert not mcp_res.is_error
    wire_text = "".join(b.text for b in mcp_res.content if b.type == "text")
    assert len(wire_text.encode("utf-8")) <= 1024
    parsed = json.loads(wire_text)
    assert parsed["omitted"] > 0
    assert len(parsed["items"]) + parsed["omitted"] == len(events)
