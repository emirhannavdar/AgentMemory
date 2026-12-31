"""Bounded binary Git plumbing. No shell, checkout, pathspecs or revision input from clients."""

import os
import re
import subprocess
from pathlib import PurePosixPath
from tempfile import TemporaryFile
from threading import Event, Thread
from time import monotonic

from ..project import git_environment
from ..secret_filter import reject_credential_path, reject_secrets

MAX_FILE = 512 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_FILES = 2000
EXCLUDE = re.compile(
    r"(?i)(?:^|/)(?:\.env[^/]*|\.git|\.ssh|\.aws|node_modules|\.?venv|vendor|build|target|dist|"
    r"coverage|__pycache__|.*(?:credential|secret|password|private[-_]?key|token).*|"
    r".*\.(?:crt|pem|der|cer|jks|key|lock|map|sqlite3?|db|pyc)|.*\.min\..*|"
    r".*(?:-lock|generated|\.g)\.[^/]+)(?:/|$)"
)
PRIVATE = re.compile(r"(?i)@|://|[<>\\]|(?:^|\s)(?:/|[a-z]:/)|[\x00-\x1f]|\b\d{9,}\b|[A-Za-z0-9_-]{40,}")


class ScanError(ValueError):
    pass


def safe(value, limit=128):
    if (
        not isinstance(value, str)
        or not 0 < len(value) <= limit
        or not value.isprintable()
        or PRIVATE.search(value)
    ):
        return ""
    try:
        reject_secrets(value)
    except ValueError:
        return ""
    return value


def allowed(path):
    if not safe(path, 320) or ":" in path or EXCLUDE.search(path) or ".." in path.split("/"):
        return False
    if any(
        part.endswith((" ", "."))
        or part.split(".")[0].upper()
        in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}
        for part in path.split("/")
    ):
        return False
    try:
        reject_credential_path(PurePosixPath(path))
    except ValueError:
        return False
    return str(PurePosixPath(path)) == path and path != "."


def decode(raw):
    try:
        return raw.decode()
    except UnicodeError:
        return ""


def in_scope(path, prefix, quick):
    if prefix and not path.startswith(prefix + "/"):
        return False
    return not quick or path.split("/")[-1] in {
        "package.json",
        "pyproject.toml",
        "pnpm-workspace.yaml",
        "go.mod",
        "Cargo.toml",
    }


class Reader:
    def __init__(self, root, cancel=None):
        self.root = root
        self.cancel = cancel or Event()
        self.deadline = monotonic() + 60
        self.gaps = set()
        self.blob_skips = {}
        self.metrics = dict(
            processes=0,
            bytes=0,
            skipped=0,
            inspected=0,
            fully_inspected=0,
            partially_inspected=0,
            new_commits=0,
            skip_breakdown={},
            partial_breakdown={},
        )

    def check(self):
        if self.cancel.is_set():
            raise ScanError("Scan cancelled.")
        if monotonic() > self.deadline:
            raise ScanError("Time limit reached. Retry to reuse completed batches or reduce scope.")

    def git(self, *args, stdin=b"", cap=16 << 20):
        self.check()
        command = [
            "git",
            "--no-pager",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "log.showSignature=false",
            "-c",
            "core.hooksPath=" + os.devnull,
            "-c",
            "diff.renameLimit=200",
            *args,
        ]
        self.metrics["processes"] += 1
        with TemporaryFile() as source:
            source.write(stdin)
            source.seek(0)
            with subprocess.Popen(
                command,
                cwd=self.root,
                env=git_environment(),
                stdin=source,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ) as proc:
                data = bytearray()

                def consume():
                    while chunk := proc.stdout.read(65536):
                        data.extend(chunk)
                        if len(data) > cap:
                            proc.kill()
                            break

                worker = Thread(target=consume, daemon=True)
                worker.start()
                try:
                    while worker.is_alive():
                        self.check()
                        worker.join(0.05)
                    if len(data) > cap:
                        raise ScanError("Git output limit reached. Reduce the history window.")
                    if proc.wait(timeout=max(0.1, self.deadline - monotonic())):
                        raise ScanError("Git object missing or inaccessible. Check local history.")
                except subprocess.TimeoutExpired as error:
                    raise ScanError("Git operation timed out.") from error
                finally:
                    if proc.poll() is None:
                        proc.kill()
                    worker.join()
        self.metrics["bytes"] += len(data)
        return bytes(data)

    def tree(self, head, prefix, quick, exclude=""):
        files = {}
        for entry in self.git("ls-tree", "-rz", head).split(b"\0"):
            if not entry:
                continue
            meta, raw = entry.split(b"\t", 1)
            mode, _, oid = meta.split()
            path = decode(raw)
            if not in_scope(path, prefix, quick) or (exclude and path.startswith(exclude + "/")):
                continue
            if not mode.startswith(b"100") or not allowed(path):
                self.metrics["skipped"] += 1
                self.metrics["skip_breakdown"]["excluded_or_unsafe"] = (
                    self.metrics["skip_breakdown"].get("excluded_or_unsafe", 0) + 1
                )
                self.gaps.add("Excluded or unsafe paths")
                continue
            if len(files) >= MAX_FILES:
                self.gaps.add("File count limit")
                self.metrics["skipped"] += 1
                self.metrics["skip_breakdown"]["file_limit"] = (
                    self.metrics["skip_breakdown"].get("file_limit", 0) + 1
                )
                continue
            files[path] = oid.decode()
        return files

    def blobs(self, ids, *, remaining=None):
        if not ids:
            return
        if remaining is None:
            remaining = MAX_TOTAL
        batch = lambda keys: "".join(k + "\n" for k in keys).encode()
        sizes = self.git("cat-file", "--batch-check", stdin=batch(ids))
        wanted = []
        for row in sizes.splitlines():
            fields = row.split()
            if len(fields) != 3 or fields[1] != b"blob" or int(fields[2]) > min(remaining, MAX_FILE):
                reason = "unavailable"
                if len(fields) == 3 and fields[1] == b"blob":
                    reason = "oversized" if int(fields[2]) > MAX_FILE else "byte_limit"
                self.blob_skips[fields[0].decode()] = reason
                self.gaps.add("Missing or oversized blobs")
                continue
            remaining -= int(fields[2])
            wanted.append(fields[0].decode())
        for start in range(0, len(wanted), 128):
            keys = wanted[start : start + 128]
            data = self.git("cat-file", "--batch", stdin=batch(keys), cap=MAX_TOTAL + 65536)
            offset = 0
            for key in keys:
                self.check()
                end = data.index(b"\n", offset)
                name, kind, size = data[offset:end].split()
                if kind != b"blob" or name.decode() != key:
                    raise ScanError("Unexpected Git object.")
                offset = end + 1 + int(size)
                yield key, data[end + 1 : offset]
                offset += 1
