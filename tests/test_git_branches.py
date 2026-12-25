import json
import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.dashboard.data import Dashboard
from agentmemory.git_intelligence.branches import pack_branches, preview_branches
from agentmemory.git_intelligence.reader import ScanError
from agentmemory.git_intelligence.service import report as saved_report
from agentmemory.git_intelligence.service import scan as run_scan
from agentmemory.project import resolve_git_project


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _init_repo(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "test@example.com")


def test_branch_preview_dedup_exclusions_and_read_only_invariants(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    _init_repo(repo)
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "initial")
    main_branch = _git(repo, "symbolic-ref", "--short", "HEAD")

    # Merged branch: points to HEAD ancestor (0 commits outside HEAD).
    _git(repo, "checkout", "-b", "merged-feature")
    (repo / "merged.py").write_text("m = 1\n", encoding="utf-8")
    _git(repo, "add", "merged.py")
    _git(repo, "commit", "-m", "merged work")
    _git(repo, "checkout", main_branch)
    _git(repo, "merge", "--ff-only", "merged-feature")

    # Shared unmerged commit across two local branches, plus a branch-specific commit and unusual branch name.
    _git(repo, "checkout", "-b", "exp/alpha")
    (repo / "shared.py").write_text("shared = True\n", encoding="utf-8")
    (repo / ".env").write_text("SECRET=should-never-appear\n", encoding="utf-8")
    _git(repo, "add", "shared.py", ".env")
    _git(repo, "commit", "-m", "shared experiment")
    shared_sha = _git(repo, "rev-parse", "HEAD")

    _git(repo, "checkout", "-b", "exp/beta+extra")
    (repo / "beta.py").write_text("beta = True\n", encoding="utf-8")
    _git(repo, "add", "beta.py")
    _git(repo, "commit", "-m", "beta only commit")
    beta_sha = _git(repo, "rev-parse", "HEAD")

    # Tag-only commit and fake remote-tracking ref must be excluded.
    _git(repo, "checkout", "--detach", main_branch)
    (repo / "tagged.py").write_text("tag = 1\n", encoding="utf-8")
    _git(repo, "add", "tagged.py")
    _git(repo, "commit", "-m", "tag only commit")
    tag_sha = _git(repo, "rev-parse", "HEAD")
    _git(repo, "tag", "v0-detached-experiment", tag_sha)
    _git(repo, "update-ref", "refs/remotes/origin/remote-only", tag_sha)

    # Return to main, create a saved scan, and add an unstaged working edit to verify nothing changes.
    _git(repo, "checkout", main_branch)
    head_before = _git(repo, "rev-parse", "HEAD")
    db_path = tmp_path / "memory.db"
    dash = Dashboard(repo, resolve_git_project(repo), db_path)
    run_scan(dash)
    scan_before = saved_report(dash)
    db_bytes_before = db_path.read_bytes()

    (repo / "app.py").write_text("x = 2\n", encoding="utf-8")
    work_before = (repo / "app.py").read_text(encoding="utf-8")

    # The default CLI prints an indented report. --json uses compact JSON.
    monkeypatch.chdir(repo)
    args = ["git", "branches", "--db", str(db_path)]
    runner = CliRunner()
    res = runner.invoke(app, [*args, "--json"])
    assert res.exit_code == 0, res.output
    data = json.loads(res.output)
    plain = runner.invoke(app, args)
    assert plain.exit_code == 0, plain.output
    assert json.loads(plain.output) == data

    assert data["mode"] == "preview"
    assert data["scope"] == "outside_head"
    assert data["read_only"] is True
    assert data["persisted"] is False
    assert data["exact_count"] is True
    assert data["truncated"] is False
    assert data["shallow"] is False
    assert data["current_branch"] == main_branch
    # Unique commits: shared_sha + beta_sha = 2 (deduplicated across exp/alpha & exp/beta+extra; tag/remote excluded).
    assert data["unique_commits_outside_head"] == 2
    assert data["branches_with_unique_commits"] == 2

    branch_map = {b["branch"]: b for b in data["branches"]}
    assert main_branch not in branch_map
    assert branch_map["merged-feature"]["commits_outside_head"] == 0
    assert branch_map["exp/alpha"]["commits_outside_head"] == 1
    assert branch_map["exp/beta+extra"]["commits_outside_head"] == 2

    # Filtering changes only the displayed rows, including when a gap is reported.
    expected = [row for row in data["branches"] if row["branch"] != "merged-feature"]
    for options in ([], ["--json"]):
        filtered = runner.invoke(app, [*args, "--only-diverged", *options])
        assert filtered.exit_code == 0, filtered.output
        assert json.loads(filtered.output) == {**data, "branches": expected}

    examples_by_sha = {e["commit"]: e for e in data["examples"]}
    assert set(examples_by_sha) == {shared_sha, beta_sha}
    assert tag_sha not in examples_by_sha
    assert examples_by_sha[shared_sha]["branches"] == ["exp/alpha", "exp/beta+extra"]
    assert examples_by_sha[shared_sha]["scope"] == "outside_head"
    assert examples_by_sha[shared_sha]["files"] == ["shared.py"]
    assert examples_by_sha[shared_sha]["excluded_paths"] == 1
    assert ".env" not in res.output
    assert "SECRET" not in res.output
    assert "Excluded changes" in data["gaps"]

    # Strict read-only invariants: HEAD, working tree, saved scan, and SQLite bytes unchanged.
    assert _git(repo, "rev-parse", "HEAD") == head_before
    assert _git(repo, "symbolic-ref", "--short", "HEAD") == main_branch
    assert (repo / "app.py").read_text(encoding="utf-8") == work_before
    assert saved_report(dash) == scan_before
    assert db_path.read_bytes() == db_bytes_before


def test_branch_preview_truncation_empty_and_shallow(tmp_path):
    # 1. Empty repository (no commits yet)
    empty_repo = tmp_path / "empty"
    _init_repo(empty_repo)
    db_empty = tmp_path / "empty.db"
    dash_empty = Dashboard(empty_repo, resolve_git_project(empty_repo), db_empty)
    empty_out = preview_branches(dash_empty)
    assert empty_out["state"] == "empty"
    assert empty_out["unique_commits_outside_head"] == 0
    assert empty_out["exact_count"] is True
    assert preview_branches(dash_empty, only_diverged=True) == empty_out
    assert not db_empty.exists()

    # 2. Small limit truncation must never claim exact_count=True
    repo = tmp_path / "trunc"
    _init_repo(repo)
    (repo / "base.py").write_text("a = 0\n", encoding="utf-8")
    _git(repo, "add", "base.py")
    _git(repo, "commit", "-m", "base")
    main_branch = _git(repo, "symbolic-ref", "--short", "HEAD")

    _git(repo, "checkout", "-b", "feature/many")
    for i in range(3):
        (repo / f"f{i}.py").write_text(f"v = {i}\n", encoding="utf-8")
        _git(repo, "add", f"f{i}.py")
        _git(repo, "commit", "-m", f"step {i}")
    _git(repo, "checkout", main_branch)

    db_trunc = tmp_path / "trunc.db"
    dash_trunc = Dashboard(repo, resolve_git_project(repo), db_trunc)
    limited = preview_branches(dash_trunc, limit=1)
    assert limited["truncated"] is True
    assert limited["commits_truncated"] is True
    assert limited["exact_count"] is False
    assert limited["state"] == "incomplete"
    assert limited["unique_commits_outside_head"] == 1
    assert any("Commit limit reached" in g for g in limited["gaps"])
    assert not db_trunc.exists()

    # 3. Shallow clone exposes shallow=True and exact_count=False
    shallow_repo = tmp_path / "shallow"
    subprocess.run(
        ["git", "clone", "--depth", "1", repo.as_uri(), str(shallow_repo)],
        check=True,
        capture_output=True,
        text=True,
    )
    _git(shallow_repo, "config", "user.name", "Test")
    _git(shallow_repo, "config", "user.email", "test@example.com")
    _git(shallow_repo, "checkout", "-b", "local-exp")
    (shallow_repo / "s.py").write_text("s = 1\n", encoding="utf-8")
    _git(shallow_repo, "add", "s.py")
    _git(shallow_repo, "commit", "-m", "shallow exp")
    _git(shallow_repo, "checkout", "-")

    dash_shallow = Dashboard(shallow_repo, resolve_git_project(shallow_repo), tmp_path / "shallow.db")
    shallow_out = preview_branches(dash_shallow)
    assert shallow_out["shallow"] is True
    assert shallow_out["exact_count"] is False
    assert "Shallow repository" in shallow_out["gaps"]
    assert shallow_out["unique_commits_outside_head"] == 1

    # 4. Invalid bounds rejected cleanly
    with pytest.raises(ScanError):
        preview_branches(dash_trunc, limit=0)
    with pytest.raises(ScanError):
        preview_branches(dash_trunc, max_branches=0)


def test_pack_branches_respects_utf8_byte_budget():
    import json
    result = {
        "mode": "preview", "scope": "outside_head", "read_only": True,
        "persisted": False, "state": "complete", "head": "a" * 40,
        "current_branch": "main", "shallow": False, "complete": True,
        "truncated": False, "exact_count": True, "limits": {},
        "branches": [{"branch": "功能/" + "é" * 80, "commits_outside_head": 1}] * 20,
        "examples": [{"commit": "b" * 40, "subject": "é" * 120, "files": ["x.py"]}] * 20,
        "gaps": [], "message": "Found commits.", "warning": "Untrusted text.",
    }
    for budget in (1024, 4096, 32768):
        packed = pack_branches(result, budget)
        assert len(json.dumps(packed, ensure_ascii=False, indent=2).encode()) <= budget
        assert packed["head"] == result["head"]
        assert packed["scope"] == "outside_head"
    packed = pack_branches(result, 1024)
    assert packed["omitted_examples"] or packed["omitted_branches"]
    assert packed["truncated"] is True
    with pytest.raises(ScanError):
        pack_branches(result, 1023)
