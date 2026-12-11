import sqlite3
from .database.store import createDecision, initialize_storage

def add_decision(
    connection: sqlite3.Connection,
    *,
    project_id: str,
    title: str,
    body: str,
) -> int:
    decision_id = createDecision(
        connection,
        project_id=project_id,
        title=title,
        body=body,
    )

    if decision_id is None:
        raise RuntimeError("SQLite did not return a decision ID.")

    return decision_id

def get_decision(
    connection: sqlite3.Connection,
    project_id: str,
    decision_id: int,
) -> dict[str, int | str] | None:
    row = connection.execute(
        """
        SELECT id, project_id, title, body
        FROM decisions
        WHERE project_id = ? AND id = ?
        """,
        (project_id, decision_id),
    ).fetchone()

    if row is None:
        return None

    record_id, record_project_id, title, body = row
    return {
        "id": record_id,
        "project_id": record_project_id,
        "title": title,
        "body": body,
    }