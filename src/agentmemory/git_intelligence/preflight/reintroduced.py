"""Deterministic V1 detection of reintroduced dependencies, reverted blobs, and deleted files."""

from __future__ import annotations

LIMITATION = "Revert records what changed, not why; verify linked evidence."


def _linked_ids(path: str, commit: str, decisions: list[dict], errors: list[dict]) -> tuple[list[int], list[int]]:
    decision_ids = sorted(
        {
            int(row["decision_id"])
            for row in decisions
            if path in (row.get("files") or [])
            or (commit and (row.get("git_commit") == commit or commit in (row.get("commits") or [])))
        }
    )
    decision_set = set(decision_ids)
    error_ids = sorted(
        {
            int(row["error_id"])
            for row in errors
            if path in (row.get("files") or []) or decision_set.intersection(row.get("decisions") or [])
        }
    )
    return decision_ids, error_ids


def detect_reintroduced(
    diff_entries: list[dict],
    dep_deltas: list[dict],
    saved_rows: list[dict],
    decisions: list[dict],
    errors: list[dict],
) -> list[dict]:
    """Return deterministic, evidence-backed reintroduction warnings for an incoming diff."""
    warnings: list[dict] = []

    # Index historical removed dependencies, reverted/inversed blob OIDs, and deleted paths.
    removed_deps: dict[str, dict] = {}
    reverted_blobs: dict[str, dict] = {}
    deleted_paths: dict[str, dict] = {}
    change_old_by_commit_path: dict[tuple[str, str], str] = {}

    for row in saved_rows:
        if "action" in row and row.get("commit") and row.get("path"):
            old_oid = str(row.get("old") or "")
            if old_oid.strip("0"):
                change_old_by_commit_path[(row["commit"], row["path"])] = old_oid

    for row in saved_rows:
        kind = row.get("kind")
        if kind == "dependency":
            title = str(row.get("title") or "")
            if title.startswith("Removed "):
                dep = str(row.get("dependency") or title.removeprefix("Removed ")).strip().lower()
                if dep and dep not in removed_deps:
                    removed_deps[dep] = row
        elif kind == "revert":
            old_oid = str(row.get("old") or "")
            if old_oid.strip("0") and old_oid not in reverted_blobs:
                reverted_blobs[old_oid] = row
        elif kind == "inverse":
            old_oid = change_old_by_commit_path.get((row.get("commit", ""), row.get("path", "")), "")
            if old_oid.strip("0") and old_oid not in reverted_blobs:
                reverted_blobs[old_oid] = row
        if row.get("action") == "D" and row.get("path"):
            deleted_paths.setdefault(row["path"], row)

    # Signal 1: Manifest dependency reintroduction.
    seen_dep: set[tuple[str, str]] = set()
    for delta in dep_deltas:
        path = delta["path"]
        for dep in delta.get("added", []):
            key = (path, dep.lower())
            if key in seen_dep:
                continue
            prior = removed_deps.get(dep.lower())
            if prior is None:
                continue
            seen_dep.add(key)
            commit = prior.get("commit", "")
            dec_ids, err_ids = _linked_ids(path, commit, decisions, errors)
            item = {
                "kind": "reintroduced_change",
                "signal": "dependency",
                "basis": "observed",
                "confidence": "observed",
                "path": path,
                "dependency": dep,
                "historical_commit": commit,
                "reason": f"Dependency '{dep}' was previously removed in {commit[:10] or 'history'}.",
                "limitation": LIMITATION,
            }
            if prior.get("path") and prior.get("path") != path:
                item["historical_manifest"] = prior["path"]
            if dec_ids:
                item["decision_ids"] = dec_ids
            if err_ids:
                item["error_ids"] = err_ids
            warnings.append(item)

    # Signal 2 & 3: Exact reverted blob restoration and previously deleted file restoration.
    for entry in diff_entries:
        path = entry["path"]
        action = entry["action"]
        new_oid = str(entry.get("new_oid") or "")

        if action != "D" and new_oid.strip("0") and new_oid in reverted_blobs:
            prior = reverted_blobs[new_oid]
            commit = prior.get("commit", "")
            dec_ids, err_ids = _linked_ids(path, commit, decisions, errors)
            item = {
                "kind": "reintroduced_change",
                "signal": "reverted_blob",
                "basis": "observed",
                "confidence": "observed",
                "path": path,
                "blob_oid": new_oid,
                "historical_commit": commit,
                "reason": f"Exact file content matches a blob previously reverted in {commit[:10] or 'history'}.",
                "limitation": LIMITATION,
            }
            if dec_ids:
                item["decision_ids"] = dec_ids
            if err_ids:
                item["error_ids"] = err_ids
            warnings.append(item)

        if action == "A" and path in deleted_paths:
            prior = deleted_paths[path]
            commit = prior.get("commit", "")
            dec_ids, err_ids = _linked_ids(path, commit, decisions, errors)
            item = {
                "kind": "reintroduced_change",
                "signal": "deleted_file",
                "basis": "observed",
                "confidence": "observed",
                "path": path,
                "historical_commit": commit,
                "reason": f"File path '{path}' was previously deleted in {commit[:10] or 'history'}.",
                "limitation": LIMITATION,
            }
            if dec_ids:
                item["decision_ids"] = dec_ids
            if err_ids:
                item["error_ids"] = err_ids
            warnings.append(item)

    return warnings
