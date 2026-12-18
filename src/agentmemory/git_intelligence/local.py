"""Ephemeral comparison of tracked regular files with the committed tree."""

import hashlib
import os
import stat
from collections import defaultdict, deque

from .reader import MAX_FILE, MAX_FILES, MAX_TOTAL, Reader, ScanError, allowed, decode, in_scope
from .scan import context
from .source import analyze


def preview(path, data):
    facts = analyze(path, data)
    facts.pop("_workspace", None)
    return facts


def staged_additions(reader, head, config, slots, remaining):
    """Read only new index blobs. A later working copy edit must not replace staged evidence."""
    raw = reader.git(
        "diff-index",
        "--cached",
        "--no-renames",
        "--ita-invisible-in-index",
        "--diff-filter=A",
        "--raw",
        "--no-abbrev",
        "-z",
        head,
        "--",
    )
    entries = iter(raw.split(b"\0"))
    paths = defaultdict(deque)
    ids = []
    for meta, name in zip(entries, entries):
        reader.check()
        _, mode, _, oid, _ = meta.split()
        path = decode(name)
        if mode not in {b"100644", b"100755"} or not allowed(path):
            reader.gaps.add("Excluded or unsafe paths")
            continue
        if not in_scope(path, config["prefix"], config["quick"]):
            continue
        if config["exclude"] and path.startswith(config["exclude"] + "/"):
            continue
        if len(ids) >= slots:
            reader.gaps.add("File count limit")
            break
        key = oid.decode("ascii")
        paths[key].append(path)
        ids.append(key)

    # Identical blobs can have different filenames and therefore different parsers.
    for key, data in reader.blobs(ids, remaining=remaining):
        path = paths[key].popleft()
        yield dict(path=path, change="Staged addition", **preview(path, data))


def local_changes(memory, config):
    checkout, _, _ = context(memory)
    if not checkout:
        raise ScanError("No commit to compare.")
    reader = Reader(checkout.root)
    tracked = {decode(p) for p in reader.git("ls-files", "-z", "--cached").split(b"\0")}
    tree = reader.tree(checkout.commit, config["prefix"], config["quick"], config["exclude"])
    changed = []
    remaining = MAX_TOTAL
    for path, oid in tree.items():
        reader.check()
        if path not in tracked:
            changed.append(dict(path=path, change="Removed from index"))
            continue
        target = checkout.root / path
        try:
            if target.resolve(strict=True) != target or not target.is_relative_to(checkout.root):
                raise ValueError
            before = target.lstat()
            if (
                not stat.S_ISREG(before.st_mode)
                or before.st_nlink != 1
                or before.st_size > min(remaining, MAX_FILE)
            ):
                raise ValueError
            flags = (
                os.O_RDONLY
                | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_NONBLOCK", 0)
                | getattr(os, "O_BINARY", 0)
            )
            with os.fdopen(os.open(target, flags), "rb") as stream:
                if not os.path.samestat(os.fstat(stream.fileno()), before):
                    raise ValueError
                data = stream.read(before.st_size + 1)
                if len(data) != before.st_size or target.resolve(strict=True) != target:
                    raise ValueError
            remaining -= len(data)
            actual = hashlib.new(
                "sha1" if len(oid) == 40 else "sha256", f"blob {len(data)}\0".encode() + data
            ).hexdigest()
            if actual != oid:
                changed.append(dict(path=path, change="Uncommitted", **preview(path, data)))
        except FileNotFoundError:
            changed.append(dict(path=path, change="Missing"))
        except (OSError, RuntimeError, ValueError):
            reader.gaps.add("Unsafe or oversized local path")
    changed.extend(staged_additions(reader, checkout.commit, config, MAX_FILES - len(tree), remaining))
    if context(memory)[0] != checkout:
        raise ScanError("Worktree changed.")
    return dict(state="Uncommitted", head=checkout.commit, items=changed, gaps=sorted(reader.gaps))
