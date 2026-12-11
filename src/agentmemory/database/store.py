import sqlite3
from http.client import HTTPException


def initialize_storage(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY,
            project_id TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL
        )
        """
    )

    connection.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS decisions_project_id_id_unique
        ON decisions (project_id, id)
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decision_revisions (
            project_id TEXT NOT NULL,
            decision_id INTEGER NOT NULL,
            revision_number INTEGER NOT NULL CHECK (revision_number >= 1),
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            PRIMARY KEY (project_id, decision_id, revision_number),
            FOREIGN KEY (project_id, decision_id)
                REFERENCES decisions (project_id, id)
        )
        """
    )

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS decision_archives (
            project_id TEXT NOT NULL,
            decision_id INTEGER NOT NULL,
            archived_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (project_id, decision_id),
            FOREIGN KEY (project_id, decision_id)
                REFERENCES decisions (project_id, id)
        )
        """
    )

def createDecision(
    connection: sqlite3.Connection,
    *,
    project_id: str,
    title: str,
    body: str,
):
    cursor = connection.execute(
        """
        INSERT INTO decisions (project_id, title, body)
        VALUES (?, ?, ?)
        """,
        (project_id, title, body),
    )

    return cursor.lastrowid