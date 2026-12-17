"""Read-only local Git diff inspection without persisting hunks or running repo code."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path, PurePosixPath

from ..history import MANIFESTS, changes
from ..reader import MAX_FILE, Reader, ScanError, allowed, decode
from ..source import javascript, python_manifest

MAX_DIFF_FILES = 20
REF_PATTERN = re.compile(r"^[A-Za-z0-9._/~^-]{1,128}$")
DIFF_FLAGS = (
    "--raw",
    "--numstat",
    "-z",
    "--no-abbrev",
    "--no-ext-diff",
    "--no-textconv",
    "--no-notes",
    "--no-color",
    "--find-renames=100%",
)


def _validate_ref(ref: str) -> str:
    if (
        not isinstance(ref, str)
        or not REF_PATTERN.fullmatch(ref)
        or ref.startswith("-")
        or ".." in ref
        or "@{" in ref
        or ref.endswith(".")
        or ref.endswith("/")
        or "//" in ref
    ):
        raise ScanError("Choose a valid local Git revision reference.")
    return ref


def _resolve_commit(reader: Reader, ref: str) -> str:
    cleaned = _validate_ref(ref)
    try:
        raw = reader.git("rev-parse", "--verify", "--end-of-options", f"{cleaned}^{{commit}}")
    except ScanError as error:
        raise ScanError("Local base revision could not be resolved.") from error
    oid = raw.decode("ascii", "ignore").strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", oid):
        raise ScanError("Local base revision could not be resolved.")
    return oid


def _git_blob_oid(raw: bytes) -> str:
    header = f"blob {len(raw)}\0".encode("ascii")
    return hashlib.sha1(header + raw).hexdigest()


def _read_working_file(root: Path, relative: str) -> bytes | None:
    target = root / relative
    if any(p.is_symlink() or p.is_junction() for p in (target, *target.parents)):
        return None
    try:
        info = target.lstat()
        if not target.is_file() or info.st_size > MAX_FILE:
            return None
        return target.read_bytes()
    except OSError:
        return None


def _parse_manifest_deps(path: str, raw: bytes | None) -> set[str] | None:
    if raw is None or b"\0" in raw:
        return None
    text = decode(raw)
    if raw and not text:
        return None
    name = PurePosixPath(path).name
    try:
        parsed = python_manifest(text) if name == "pyproject.toml" else javascript(text)
    except (KeyError, ValueError, TypeError, RecursionError, AttributeError, OverflowError):
        return None
    if parsed.get("dynamic"):
        return None
    return set(parsed.get("dependencies", []))


def read_diff(root: Path, *, target: str, base_ref: str = "") -> dict:
    """Read structured file & manifest-dependency deltas from a local Git diff."""
    if target not in ("staged", "working_tree", "base"):
        raise ScanError("Diff target must be staged, working_tree, or base.")
    if target == "base" and not base_ref:
        raise ScanError("Provide a local base revision when using --base.")
    if target != "base" and base_ref:
        raise ScanError("Base revision is only valid with target='base'.")

    reader = Reader(root)
    base_commit = ""
    if target == "staged":
        args = ("diff", "--cached", *DIFF_FLAGS)
    elif target == "working_tree":
        args = ("diff", *DIFF_FLAGS)
    else:
        base_commit = _resolve_commit(reader, base_ref)
        args = ("diff", *DIFF_FLAGS, f"{base_commit}...HEAD")

    raw = reader.git(*args)
    entries = changes(raw.split(b"\0"), reader, "", "") if raw else []
    gaps = sorted(reader.gaps)

    truncated_files = max(0, len(entries) - MAX_DIFF_FILES)
    selected = entries[:MAX_DIFF_FILES]
    if truncated_files:
        gaps = sorted(set(gaps) | {f"Diff truncated to first {MAX_DIFF_FILES} changed files ({truncated_files} more)"})

    # Collect Git blob OIDs needed for manifest parsing (old and new) in one bounded batch.
    blob_ids: set[str] = set()
    for entry in selected:
        if PurePosixPath(entry["path"]).name in MANIFESTS or PurePosixPath(entry["previous"]).name in MANIFESTS:
            if entry["old"].strip("0"):
                blob_ids.add(entry["old"])
            if entry["new"].strip("0"):
                blob_ids.add(entry["new"])

    blobs = {oid: data for oid, data in reader.blobs(blob_ids)} if blob_ids else {}
    gaps = sorted(set(gaps) | reader.gaps)

    # Enrich working_tree modified/added files with deterministic Git blob hashes without reading untracked files.
    normalized: list[dict] = []
    dep_deltas: list[dict] = []
    for entry in selected:
        path = entry["path"]
        previous = entry["previous"]
        if not allowed(path):
            continue
        new_oid = entry["new"]
        working_bytes: bytes | None = None
        if target == "working_tree" and entry["action"] != "D" and not entry.get("binary"):
            working_bytes = _read_working_file(root, path)
            if working_bytes is not None:
                new_oid = _git_blob_oid(working_bytes)
        normalized.append(
            {
                "path": path,
                "previous_path": previous if previous != path else "",
                "action": entry["action"],
                "old_oid": entry["old"],
                "new_oid": new_oid,
                "added": entry.get("added"),
                "removed": entry.get("removed"),
                "binary": bool(entry.get("binary")),
            }
        )

        # Compute manifest dependency deltas strictly from old/new manifest blobs.
        if PurePosixPath(path).name in MANIFESTS and not entry.get("binary"):
            old_raw = blobs.get(entry["old"]) if entry["old"].strip("0") else b""
            if entry["action"] == "D":
                new_raw: bytes | None = b""
            elif target == "working_tree":
                new_raw = working_bytes
            else:
                new_raw = blobs.get(entry["new"]) if entry["new"].strip("0") else None
            old_deps = set() if not entry["old"].strip("0") else _parse_manifest_deps(path, old_raw)
            new_deps = set() if entry["action"] == "D" else _parse_manifest_deps(path, new_raw)
            if old_deps is not None and new_deps is not None:
                added_deps = sorted(new_deps - old_deps)
                removed_deps = sorted(old_deps - new_deps)
                if added_deps or removed_deps:
                    dep_deltas.append(
                        {
                            "path": path,
                            "added": added_deps,
                            "removed": removed_deps,
                        }
                    )

    return {
        "target": target,
        "base_ref": base_ref if target == "base" else "",
        "base_commit": base_commit,
        "total_changed": len(entries),
        "truncated_files": truncated_files,
        "entries": normalized,
        "dependency_deltas": dep_deltas,
        "gaps": gaps,
    }
