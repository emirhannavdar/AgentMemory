import asyncio
import json
import shutil
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread

import pytest
from mcp import Client, StdioServerParameters

from agentmemory.dashboard import backups, schedule
from agentmemory.dashboard.backups import restore_snapshot, storage_info
from agentmemory.dashboard.data import Dashboard
from agentmemory.dashboard.server import LocalServer
from agentmemory.project import resolve_git_project
from agentmemory.usage import usage_path, usage_report


@pytest.fixture
def memory(tmp_path, monkeypatch):
    monkeypatch.setattr(backups, "default_database_path", lambda: tmp_path / "local.db")
    return Dashboard(tmp_path, "alpha", tmp_path / "shared.db")


def test_schedule_http_boundary_and_damaged_policy(memory):
    memory.write("add", dict(title="Example", body="Local"))
    with LocalServer(memory, 0) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()

        def post(route, fields, headers):
            # Allow headroom for synchronous snapshot creation on slow hosted Windows runners.
            with closing(HTTPConnection(server.host, timeout=15)) as client:
                client.request("POST", "/api/backups" + route, json.dumps(fields), headers)
                response = client.getresponse()
                return response.status, json.loads(response.read())

        try:
            headers = {"Content-Type": "application/json", "X-AgentMemory": server.token}
            assert post("/schedule", {"hours": 24}, headers)[0] == 403
            headers["Origin"] = "http://" + server.host
            assert post("/schedule", {"hours": True}, headers)[0] == 400
            code, info = post("/schedule", {"hours": 24}, headers)
            assert code == 200 and info["schedule"]["state"] == "saved"
            identifier = info["backups"][0]["id"]
            (Path(info["directory"]) / "schedule.db").write_bytes(b"broken")
            code, info = post("", {}, headers)
            assert code == 200 and info["schedule"] is None and len(info["backups"]) == 2
            assert post("/restore", {"id": identifier}, headers)[0] == 200
        finally:
            server.shutdown()
            worker.join()


def test_schedule_scope_recovery_and_concurrent_checks(memory, monkeypatch):
    now = 1700000000
    monkeypatch.setattr(schedule, "time", lambda: now)
    other = Dashboard(memory.directory, "beta", memory.database)
    other.write("add", dict(title="Private", body="Other project"))
    memory.write("add", dict(title="First", body="Local"))
    memory.write("error", dict(error="Busy", solution="Wait"))
    assert not schedule.run_due(memory)
    assert not backups._directory(memory).exists()
    for value in (True, -1, "24", 2, None):
        with pytest.raises(ValueError):
            schedule.configure(memory, value)
    schedule.configure(memory, 24)
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(schedule.run_due, [memory, memory])) == [False, True]
    assert schedule.status(other)["hours"] == 0
    assert schedule.status(memory)["due"] == now + 86400
    snapshot = storage_info(memory)["backups"][0]
    assert snapshot["id"].startswith("auto-")
    memory.write("add", dict(title="Later", body="Updated"))
    restored = Path(restore_snapshot(memory, snapshot["id"])["path"])
    recovered = Dashboard(memory.directory, "alpha", restored).read()
    assert [item["title"] for item in recovered["decisions"]] == ["First"]
    assert recovered["errors"][0]["solution"] == "Wait"
    assert Dashboard(memory.directory, "beta", restored).read()["decisions"] == []
    assert len(memory.read()["decisions"]) == 2
    now += 86399
    assert not schedule.run_due(memory)
    now += 1
    assert schedule.run_due(memory)
    schedule.configure(memory, 0)
    now += 864000
    assert not schedule.run_due(memory)
    assert len(storage_info(memory)["backups"]) == 2


def test_empty_retry_and_rotation_preserve_manual_and_restored_files(memory, monkeypatch):
    now = 1700000000
    monkeypatch.setattr(schedule, "time", lambda: now)
    schedule.configure(memory, 1)
    assert not schedule.run_due(memory)
    assert not memory.database.exists()
    assert schedule.status(memory)["state"] == "empty"
    memory.write("add", dict(title="Keep", body="Safe"))
    manual = storage_info(memory, create=True)["backups"][0]["id"]
    restored = Path(restore_snapshot(memory, manual)["path"])
    now += schedule.RETRY_SECONDS
    for _ in range(schedule.KEEP):
        assert schedule.run_due(memory)
        now += 3600
    before = storage_info(memory)["backups"]
    assert len(before) == schedule.KEEP + 1
    with monkeypatch.context() as patch:
        def fail(*args):
            raise OSError("Full disk")
        patch.setattr(backups, "copy_project", fail)
        assert not schedule.run_due(memory)
        assert schedule.status(memory)["state"] == "failed"
        assert storage_info(memory)["backups"] == before
    assert not schedule.run_due(memory)
    now += schedule.RETRY_SECONDS
    assert schedule.run_due(memory)
    after = storage_info(memory)["backups"]
    assert len(after) == schedule.KEEP + 1 and after != before
    assert manual in {item["id"] for item in after}
    assert restored.is_file()
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_worker_recovers_from_transient_policy_lock(memory, monkeypatch, caplog):
    memory.write("add", dict(title="Original", body="Local"))
    schedule.configure(memory, 1)
    run_due = schedule.run_due
    retry_started = Event()
    results = []
    attempts = []

    def check(scope):
        attempts.append(scope)
        if len(attempts) == 1:
            raise sqlite3.OperationalError("private database details")
        retry_started.set()
        results.append(run_due(scope))

    monkeypatch.setattr(schedule, "run_due", check)
    with schedule.backup_worker(memory):
        # Bound the retry delay, not SQLite and filesystem latency on hosted runners.
        # Exiting the context joins the worker, so the real snapshot must finish below.
        assert retry_started.wait(10), "Worker did not retry the transient policy lock"
    assert len(attempts) == 2
    assert results == [True], schedule.status(memory)
    assert len(storage_info(memory)["backups"]) == 1
    assert "private database details" not in caplog.text


@pytest.mark.skipif(not shutil.which("git"), reason="Git required")
def test_backup_worker_follows_mcp_lifespan(tmp_path, monkeypatch):
    from agentmemory import mcp_server

    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    events = []

    @contextmanager
    def worker(scope):
        events.append(("start", scope))
        try:
            yield
        finally:
            events.append(("stop", scope))

    monkeypatch.setattr(mcp_server, "backup_worker", worker)
    server = mcp_server.build_server(tmp_path, tmp_path / "test.db")

    async def exercise():
        assert events == []
        async with server.settings.lifespan(server):
            assert events == [("start", server.backup_scope)]
        assert events == [("start", server.backup_scope), ("stop", server.backup_scope)]

    asyncio.run(exercise())


@pytest.fixture
def isolated_home(monkeypatch):
    # Keep SQLite staging and journal paths short even on Windows runners.
    with TemporaryDirectory(prefix="am-") as directory:
        root = Path(directory).resolve()
        env = {key: str(root) for key in ("LOCALAPPDATA", "XDG_DATA_HOME", "HOME")}
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        yield root, env


@pytest.mark.skipif(not shutil.which("git"), reason="Git required")
def test_stdio_startup_recovers_overdue_schedule(isolated_home):
    root, env = isolated_home
    worktree = root / "project"
    subprocess.run(["git", "init", "--quiet", str(worktree)], check=True)
    memory = Dashboard(worktree, resolve_git_project(worktree), root / "shared.db")
    memory.write("add", dict(title="Original", body="Local"))
    schedule.configure(memory, 168)

    async def exercise():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-I", "-m", "agentmemory.mcp_server", "--worktree", str(worktree), "--db", str(memory.database)],
            cwd=worktree,
            env=env,
        )
        async with Client(params, read_timeout_seconds=15) as client:
            await client.list_tools()
            # Allow for slow filesystem operations on hosted runners. A failed
            # snapshot waits five minutes before retrying, so fail immediately.
            loop = asyncio.get_running_loop()
            deadline = loop.time() + 30
            while True:
                policy = schedule.status(memory)
                if policy["state"] == "saved" and policy["last"]:
                    return
                if policy["state"] != "ready" or loop.time() >= deadline:
                    # Probe the running process only on failure. No user data is logged.
                    result = await client.call_tool("memory_search", {"request": {"query": "Original"}})
                    found = bool((result.structured_content or {}).get("decisions"))
                    shared_scope = bool(usage_report(memory.database, memory.scope)["rows"])
                    pytest.fail(
                        f"MCP did not save the due backup: {policy}, decision_visible={found}, "
                        f"usage_db_visible={usage_path().is_file()}, shared_scope={shared_scope}"
                    )
                await asyncio.sleep(0.25)

    asyncio.run(exercise())
    snapshots = storage_info(memory)["backups"]
    assert len(snapshots) == 1
    restored = Path(restore_snapshot(memory, snapshots[0]["id"])["path"])
    with closing(sqlite3.connect(restored)) as db:
        assert db.execute("SELECT title, body FROM decisions").fetchall() == [("Original", "Local")]
