import json
import sqlite3
import subprocess
from contextlib import closing

import pytest
from typer.testing import CliRunner

from agentmemory.checkpoints import save_checkpoint
from agentmemory.cli import app
from agentmemory.dashboard.data import Dashboard
from agentmemory.dashboard.server import LocalServer
from agentmemory.database.project_backup import copy_project
from agentmemory.database.store import register_git_project
from agentmemory.evidence import DecisionEvidence
from agentmemory.project import GitProject, resolve_git_project
from agentmemory.retention import DAY, candidates
from agentmemory.storage import (
    add_decision, archive_decision, initialize_storage, purge_decision, unarchive_decision, update_decision,
)


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr("agentmemory.retention.time", lambda: 200 * DAY)
    with closing(sqlite3.connect(tmp_path / "memory.db")) as connection:
        initialize_storage(connection)
        yield connection


def add(db, title, project="alpha", **fields):
    return add_decision(db, project_id=project, title=title, body="Reason", **fields)


def age_all(db):
    db.execute("UPDATE decision_activity SET touched_at = ?", (110 * DAY,))
    db.commit()


def test_cleanup_report_missing_database_and_incompatible_flags(tmp_path):
    path = tmp_path / "missing" / "memory.db"
    args = ["cleanup", "--db", str(path), "--project", "sample"]
    runner = CliRunner()
    for flags in (["--report", "--apply"], ["--json", "--apply"], ["--json"]):
        assert runner.invoke(app, args + flags).exit_code == 2
    result = runner.invoke(app, args + ["--report", "--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.output)
    assert report["read_only"] and report["active"] == 0
    assert not any(group["count"] for group in report["groups"].values())
    assert not path.parent.exists()


def test_cleanup_report_rejects_damaged_database(tmp_path):
    path = tmp_path / "broken.db"
    path.write_bytes(b"not a database")
    args = ["cleanup", "--db", str(path), "--project", "sample", "--report", "--json"]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 1
    assert not result.stdout and "maintenance report" in result.stderr
    assert path.read_bytes() == b"not a database"


def test_cleanup_report_marks_incomplete_similarity(db, tmp_path, monkeypatch):
    monkeypatch.setattr("agentmemory.health.similarity.MAX_CANDIDATES", 0)
    add(db, "Use the existing cache")
    add(db, "Use the existing cache safely")
    db.commit()
    args = ["cleanup", "--db", str(tmp_path / "memory.db"), "--project", "alpha", "--report"]
    runner = CliRunner()
    result = runner.invoke(app, [*args, "--json"])
    assert json.loads(result.output)["groups"]["similarity"]["complete"] is False
    assert "(partial)" in runner.invoke(app, args).output


def test_cleanup_report_scope_privacy_and_protected_records(db, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    project = register_git_project(db, resolve_git_project(tmp_path))
    path = tmp_path / "memory.db"
    old = add(db, "Private archive candidate", project)
    linked = add(db, "Checkpoint", project)
    save_checkpoint(db, project_id=project, request_key="link", session_id=None, git_commit=None,
                    payload=dict(objective="Work", completed=[], remaining=[], blockers=[], decision_ids=[linked]))
    stale = add(db, "Source", project, evidence=DecisionEvidence("a" * 40, ()))
    pair = [
        add_decision(db, project_id=project, title="Private storage policy", body="Data format " + value,
                     decision_key="sensitive-key", decision_value=value)
        for value in ("red", "green")
    ]
    archived = add(db, "Retired", project)
    archive_decision(db, project_id=project, decision_id=archived)
    add(db, "Other project", project="beta")
    age_all(db)

    runner = CliRunner()
    args = ["cleanup", "--db", str(path), "--report"]
    before = path.read_bytes()
    result = runner.invoke(app, args + ["--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.output)
    assert report["active"] == 5
    groups = report["groups"]
    assert groups["evidence"]["examples"] == [[str(stale)]]
    assert groups["archive"]["examples"] == [[str(old)]]
    assert {row[0] for row in groups["conflicts"]["examples"]} == set(map(str, pair))
    assert groups["similarity"]["count"] == 1 and groups["similarity"]["complete"]
    assert set(groups["similarity"]["examples"][0]) == set(map(str, pair))
    assert report["next_steps"] == [
        "agentmemory conflicts --help",
        f"agentmemory update --id {stale} --help",
        f"agentmemory archive --id {old} --help",
    ]
    for step in report["next_steps"]:
        assert runner.invoke(app, step.split()[1:]).exit_code == 0
    plain = runner.invoke(app, args)
    assert plain.exit_code == 0 and "archive" in plain.output
    for secret in ("Private", "Reason", "sensitive-key", "Other project", "Data format", str(tmp_path)):
        assert secret not in result.output + plain.output
    later = runner.invoke(app, args + ["--days", "91", "--json"])
    assert json.loads(later.output)["groups"]["archive"]["count"] == 0
    assert runner.invoke(app, args + ["--apply"]).exit_code == 2
    assert path.read_bytes() == before


def test_age_boundary_and_protected_decisions(db):
    project = register_git_project(db, GitProject("project/.git", "device", "inode"))
    old = add(db, "Old", project)
    linked = add(db, "Linked", project)
    add(db, "Position", project, decision_key="db", decision_value="sqlite")
    add(db, "Source", project, evidence=DecisionEvidence("a" * 40, (("source.py", "b" * 64),)))
    add(db, "Other")
    for i in range(22):
        save_checkpoint(db, project_id=project, request_key=str(i), session_id=None, git_commit=None,
                        payload=dict(objective="Work", completed=[], remaining=[], blockers=[],
                                     decision_ids=[linked] if i == 0 else []))
    age_all(db)
    assert candidates(db, project, 91) == {}
    assert candidates(db, project, 90) == {old: 90}
    db.execute("UPDATE session_checkpoints SET payload = ?", ('{"decision_ids": ["1"]}',))
    with pytest.raises(ValueError, match="checkpoint"):
        candidates(db, project, 90)


def test_legacy_dates_and_refresh_on_writes(db):
    original = add(db, "Old")
    db.execute("DROP TABLE decision_activity")
    db.commit()
    assert candidates(db, "alpha", 1) == {}
    initialize_storage(db)
    assert candidates(db, "alpha", 1) == {}
    assert add(db, "Old") == original
    age_all(db)
    assert candidates(db, "alpha", 90) == {original: 90}
    assert add(db, "Old") == original
    assert candidates(db, "alpha", 1) == {}
    age_all(db)
    update_decision(db, project_id="alpha", decision_id=original, title="Edited", body="Reason")
    assert candidates(db, "alpha", 1) == {}
    purge_decision(db, project_id="alpha", decision_id=original)
    assert not db.execute("SELECT * FROM decision_activity").fetchall()


def test_preview_apply_restore_and_backup(db, tmp_path):
    path = tmp_path / "memory.db"
    record = add(db, "Review")
    other = add(db, "Private", "beta")
    age_all(db)
    memory = Dashboard(tmp_path, "alpha", path)
    assert memory.read()["decisions"][0]["archiveAge"] == 90
    snapshot = tmp_path / "snapshot.db"
    copy_project(db, "alpha", snapshot)
    with closing(sqlite3.connect(snapshot)) as copy:
        assert candidates(copy, "alpha", 90) == {record: 90}
        assert candidates(copy, "beta", 90) == {}
    args = ["cleanup", "--db", str(path), "--project", "alpha"]
    runner = CliRunner()
    before = path.read_bytes()
    result = runner.invoke(app, args)
    assert result.exit_code == 0 and "Review" in result.output and "Private" not in result.output
    assert runner.invoke(app, args + ["--days", "0", "--apply"]).exit_code == 2
    assert path.read_bytes() == before
    assert "Archived decisions: 1" in runner.invoke(app, args + ["--apply"]).output
    assert "Archived decisions: 0" in runner.invoke(app, args + ["--apply"]).output
    assert memory.read()["decisions"][0]["archived"]
    assert candidates(db, "beta", 90) == {other: 90}
    unarchive_decision(db, project_id="alpha", decision_id=record)
    assert not memory.read()["decisions"][0]["archived"]
    assert candidates(db, "alpha", 1) == {}


def test_auto_archive_only_on_opt_in(db, tmp_path, monkeypatch):
    monkeypatch.setattr(LocalServer, "serve_forever", lambda self: None)
    add(db, "Old")
    age_all(db)
    args = ["dashboard", "--db", str(tmp_path / "memory.db"), "--project", "alpha", "--no-open"]
    runner = CliRunner()
    assert runner.invoke(app, args).exit_code == 0
    assert candidates(db, "alpha", 90)
    assert runner.invoke(app, args + ["--auto-archive-days", "90"]).exit_code == 0
    assert not candidates(db, "alpha", 90)


def test_failed_batch_rolls_back(db, tmp_path):
    add(db, "First")
    add(db, "Second")
    age_all(db)
    db.execute("""CREATE TRIGGER fail_second BEFORE INSERT ON decision_archives
                  WHEN NEW.decision_id = 2 BEGIN SELECT RAISE(ABORT, 'stop'); END""")
    result = CliRunner().invoke(app, ["cleanup", "--db", str(tmp_path / "memory.db"),
                                      "--project", "alpha", "--apply"])
    assert result.exit_code == 1
    assert len(candidates(db, "alpha", 90)) == 2
