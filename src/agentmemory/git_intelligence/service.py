"""One worktree-scoped query and review boundary for CLI, MCP and dashboard."""

import json
from pathlib import Path

from .._mcp.database import _read_database, _write_database
from .._mcp.review import _decision_result
from ..database.store import find_git_project_id
from ..error_memory import save_error
from ..evidence import DecisionEvidence, capture_evidence
from ..storage import (
    add_decision,
    get_conflict_peers,
    get_decision,
    get_decision_evidence,
)
from . import cache, lineage, snapshots
from .reader import ScanError, allowed
from .scan import context, snapshot_coverage
from .scan import scan as scan


def _project(db, memory):
    return find_git_project_id(db, memory.scope) if db is not None else None


def status(memory):
    if isinstance(memory.scope, str):
        return dict(state="named", message="Open a Git worktree without --project.")
    checkout, slot, branch = context(memory)
    if not checkout:
        return dict(state="empty", message="Create a first commit to discover this project.")
    with _read_database(memory.database) as db:
        project = _project(db, memory)
        last = cache.previous(db, project, slot)
        if not last:
            return dict(
                state="unscanned",
                head=checkout.commit,
                branch=branch,
                message="Run agentmemory git scan from this worktree using the same database.",
            )
        if last.get("format") != snapshots.FORMAT:
            last.update(state="stale", message="Refresh this older scan for the current analysis format.")
        elif last["head"] != checkout.commit:
            last.update(state="stale", message="HEAD changed. Refresh before using the findings.")
        size = sum(
            db.execute(
                f"SELECT coalesce(sum(length({col})),0) FROM {table} WHERE project=?", (project,)
            ).fetchone()[0]
            for table, col in (("git_finding", "item"), ("git_scan", "info"), ("git_batch", "value"),
                               ("git_previous_scan","info"), ("git_previous_finding","item"), ("git_lineage","item"))
            if cache.exists(db, table)
        )
        if "coverage" not in last and isinstance(last.get("metrics"), dict):
            last["coverage"] = snapshot_coverage(last["metrics"])
        return dict(last, branch=branch, checkout=checkout.commit, payload_bytes=size)


def _confirmed(db, project, record, checkout):
    row = get_decision(db, project, record)
    if not row:
        return None
    result = _decision_result(
        row,
        get_decision_evidence(db, project, record),
        checkout,
        peers=get_conflict_peers(db, project, record),
        body_limit=500,
    )
    return result.model_dump(exclude_none=True)


def report(memory, *, file="", kind="", agents=False, package=""):
    if package and package != "." and not allowed(package):
        raise ScanError("Use a relative package directory.")
    if file and not allowed(file):
        raise ScanError("Use a repository-relative file path.")
    info = status(memory)
    result = dict(**info, items=[])
    if info["state"] not in ("current", "partial"):
        return result
    checkout, slot, _ = context(memory)
    with _read_database(memory.database) as db:
        project = _project(db, memory)
        if (
            not checkout
            or checkout.commit != info["head"]
            or cache.previous(db, project, slot).get("signature") != info["signature"]
        ):
            raise ScanError("Project changed. Refresh.")
        rows = db.execute(
            """SELECT f.item,r.state,r.decision,r.error FROM git_finding f
            LEFT JOIN git_review r ON f.project=r.project AND f.key=r.key
            WHERE f.project=? AND f.checkout=? ORDER BY f.rowid""",
            (project, slot),
        )
        if file:
            result.update(lineage.lookup(db, project, slot, file))
        verified = {}
        for raw, state, decision, error in rows:
            item = json.loads(raw)
            if file and file not in (item["path"], item.get("previous"), item.get("other")):
                continue
            if package and item.get("package") != package:
                continue
            if kind and item["kind"] != kind:
                continue
            if agents and state == "dismissed":
                continue
            item.update(review=state or "pending")
            if decision:
                if decision not in verified:
                    verified[decision] = _confirmed(db, project, decision, checkout)
                confirmed = verified[decision]
                if not confirmed or confirmed["status"] == "needs_review":
                    item["freshness"] = "needs_review"
                item.update(decision=decision, confirmed=confirmed, confirmation="Human-reviewed record")
            if error:
                item.update(error=error)
            result["items"].append(item)
        # Previously accepted decisions remain independent when their source blob changes.
        if not kind and not package:
            for key, record in db.execute(
                """SELECT key,decision FROM git_review
                    WHERE project=? AND decision IS NOT NULL AND NOT EXISTS
                    (SELECT 1 FROM git_finding WHERE project=? AND checkout=? AND key=git_review.key)""",
                (project, project, slot),
            ):
                ev = get_decision_evidence(db, project, record)
                if not ev or not ev.files or record in verified:
                    continue
                path = ev.files[0][0]
                if file and file != path:
                    continue
                confirmed = _confirmed(db, project, record, checkout)
                if confirmed and confirmed["status"] == "needs_review":
                    result["items"].append(
                        dict(
                            id=key,
                            title="Review saved evidence",
                            kind="review",
                            basis="confirmed",
                            path=path,
                            commit=ev.commit,
                            freshness="needs_review",
                            review="accepted",
                            decision=record,
                            confirmed=confirmed,
                            rule="evidence/v1",
                        )
                    )
    return result


def review(memory, key, action, title="", body="", record=None, decision_key=None, decision_value=None):
    checkout, slot, _ = context(memory)
    if not checkout or action not in ("dismiss", "decision", "link", "error"):
        raise ScanError("Choose a valid action.")
    with _write_database(memory.database, create_parent=False) as db:
        project = _project(db, memory)
        if cache.previous(db, project, slot).get("head") != checkout.commit:
            raise ScanError("Refresh the scan before review.")
        row = db.execute(
            "SELECT item FROM git_finding WHERE project=? AND checkout=? AND key=?", (project, slot, key)
        ).fetchone()
        if (
            not row
            or db.execute("SELECT 1 FROM git_review WHERE project=? AND key=?", (project, key)).fetchone()
        ):
            raise ScanError("Finding unavailable or already reviewed.")
        item = json.loads(row[0])
        if action in ("decision", "error"):
            if not all(
                isinstance(s, str) and s.strip() and len(s) <= n for s, n in ((title, 256), (body, 4096))
            ):
                raise ScanError("Enter a title and your reviewed explanation.")
            if action == "decision":
                evidence = DecisionEvidence(item["commit"], ())
                expected = item.get("sha256") or item.get("head_sha256")
                if expected:
                    current = capture_evidence(checkout.root, [Path(item["path"])])
                    if current.files[0][1] != expected:
                        raise ScanError("Working file differs from the scan, including line endings.")
                    # The human decision is made now. Historical blobs stay in the scan.
                    evidence = current
                record = add_decision(
                    db,
                    project_id=project,
                    title=title.strip(),
                    body=body.strip(),
                    evidence=evidence,
                    decision_key=decision_key,
                    decision_value=decision_value,
                )
            else:
                record = save_error(db, project, title, body)
                cache.initialize(db)
        elif action == "link":
            if type(record) is not int or not get_decision(db, project, record):
                raise ScanError("Active decision not found.")
        state = "dismissed" if action == "dismiss" else "accepted"
        db.execute(
            "INSERT INTO git_review VALUES (?,?,?,?,?)",
            (
                project,
                key,
                state,
                record if action in ("decision", "link") else None,
                record if action == "error" else None,
            ),
        )
        if context(memory)[:2] != (checkout, slot):
            raise ScanError("Checkout changed. Review again.")
    return dict(review=state, record=record)


def refresh(memory):
    config = status(memory).get("config")
    if not config:
        raise ScanError("Choose the scan scope first.")
    return scan(memory, **config)


def clear(memory):
    if isinstance(memory.scope, str):
        raise ScanError("Open a Git worktree.")
    memory.check_binding()
    if memory.database.exists():
        with _write_database(memory.database, create_parent=False) as db:
            project = _project(db, memory)
            if cache.exists(db):
                for table in (*snapshots.TABLES, "git_lease", "git_review", "git_batch", "git_finding", "git_scan"):
                    db.execute(f"DELETE FROM {table} WHERE project=?", (project,))
    return dict(
        state="cleared", message="Project scans cleared across worktrees. Saved records and backups remain."
    )
