"""Copy a single project into a clean SQLite database with a fresh search index."""

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from ..checkpoints import initialize_checkpoints
from ..error_memory import initialize_errors
from .backup import DatabaseCopyError, _validate_snapshot
from .embeddings import _initialize_cache
from .store import initialize_git_projects, initialize_storage


PROJECT_TABLES = (
    "git_projects", "decisions", "decision_revisions", "decision_evidence",
    "decision_positions", "decision_archives", "decision_embeddings",
    "session_checkpoints", "error_memory", "decision_activity",
)


def copy_project(source: sqlite3.Connection, project: str, destination: Path) -> None:
    """Read from the caller's consistent snapshot and publish only a verified new file."""
    tables = {row[0] for row in source.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    with TemporaryDirectory(dir=destination.parent, prefix=".snapshot-") as staging:
        path = Path(staging) / "project.sqlite3"
        path.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(path)) as target:
            # Build the unpublished staging file in memory-journal mode, then fsync once before os.link().
            target.execute("PRAGMA journal_mode = MEMORY")
            target.execute("PRAGMA synchronous = OFF")
            initialize_storage(target)
            initialize_git_projects(target)
            initialize_checkpoints(target)
            initialize_errors(target)
            if "decision_embeddings" in tables:
                _initialize_cache(target)
            with target:
                for table in PROJECT_TABLES:
                    if table not in tables:
                        continue
                    columns = [row[1] for row in target.execute(f"PRAGMA table_info({table})")]
                    rows = source.execute(
                        f"SELECT {', '.join(columns)} FROM {table} WHERE project_id = ?", (project,)
                    )
                    placeholders = ", ".join("?" for _ in columns)
                    target.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)
                if "error_id_floor" in tables:
                    target.executemany(
                        "INSERT INTO error_id_floor VALUES (?, ?)",
                        source.execute("SELECT singleton, last_deleted_id FROM error_id_floor"),
                    )
                if "decision_id_floor" in tables:
                    target.executemany(
                        "INSERT INTO decision_id_floor VALUES (?, ?)",
                        source.execute("SELECT singleton, last_purged_id FROM decision_id_floor"),
                    )
            _validate_snapshot(target)
            target.execute("INSERT INTO decision_search(decision_search, rank) VALUES ('integrity-check', 1)")
            target.commit()
            target.execute("PRAGMA journal_mode = DELETE")
        with path.open("r+b") as handle:
            os.fsync(handle.fileno())
        if any(os.path.lexists(f"{destination}{suffix}") for suffix in ("-wal", "-shm", "-journal")):
            raise DatabaseCopyError("Destination has SQLite sidecars.")
        os.link(path, destination)
