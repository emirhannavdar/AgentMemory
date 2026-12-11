import sqlite3
from http.client import HTTPException


def initialize_storage(connection: sqlite3.Connection) -> None:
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