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
    query = """
        SELECT d.id, d.project_id, d.title, d.body
        FROM decisions AS d
        WHERE d.project_id = ? AND d.id = ?
    """

    archive_table = connection.execute(
        """
        SELECT 1 FROM sqlite_schema
        WHERE type = 'table' AND name = 'decision_archives'
        """
    ).fetchone()

    if archive_table is not None:
        query += """
            AND NOT EXISTS (
                SELECT 1
                FROM decision_archives AS a
                WHERE a.project_id = d.project_id AND a.decision_id = d.id
            )
        """

    row = connection.execute(query, (project_id, decision_id)).fetchone()

    if row is None:
        return None

    record_id, record_project_id, title, body = row
    return {
        "id": record_id,
        "project_id": record_project_id,
        "title": title,
        "body": body,
    }

def update_decision(
    connection: sqlite3.Connection,
    *,
    project_id: str,
    decision_id: int,
    title: str,
    body: str,
) -> None:
    with connection:
        snapshot = connection.execute(
            """
            INSERT INTO decision_revisions (
                project_id, decision_id, revision_number, title, body
            )
            SELECT
                d.project_id,
                d.id,
                COALESCE(
                    (
                        SELECT MAX(r.revision_number)
                        FROM decision_revisions AS r
                        WHERE r.project_id = d.project_id
                          AND r.decision_id = d.id
                    ),
                    0
                ) + 1,
                d.title,
                d.body
            FROM decisions AS d
            WHERE d.project_id = ? AND d.id = ?
              AND NOT EXISTS (
                  SELECT 1
                  FROM decision_archives AS a
                  WHERE a.project_id = d.project_id AND a.decision_id = d.id
              )
            """,
            (project_id, decision_id),
        )

        if snapshot.rowcount == 0:
            raise LookupError("Decision not found.")

        connection.execute(
            """
            UPDATE decisions
            SET title = ?, body = ?
            WHERE project_id = ? AND id = ?
            """,
            (title, body, project_id, decision_id),
        )

def list_decision_revisions(
    connection: sqlite3.Connection,
    project_id: str,
    decision_id: int,
) -> list[dict[str, int | str]] | None:
    rows = connection.execute(
        """
        SELECT r.revision_number, r.title, r.body
        FROM decisions AS d
        LEFT JOIN decision_revisions AS r
            ON r.project_id = d.project_id AND r.decision_id = d.id
        WHERE d.project_id = ? AND d.id = ?
        ORDER BY r.revision_number
        """,
        (project_id, decision_id),
    ).fetchall()

    if not rows:
        return None

    return [
        {"revision_number": number, "title": title, "body": body}
        for number, title, body in rows
        if number is not None
    ]

def archive_decision(
    connection: sqlite3.Connection,
    *,
    project_id: str,
    decision_id: int,
) -> None:
    with connection:
        cursor = connection.execute(
            """
            INSERT INTO decision_archives (project_id, decision_id)
            SELECT project_id, id
            FROM decisions
            WHERE project_id = ? AND id = ?
            ON CONFLICT (project_id, decision_id) DO NOTHING
            """,
            (project_id, decision_id),
        )

        if cursor.rowcount == 0:
            existing_archive = connection.execute(
                """
                SELECT 1
                FROM decision_archives
                WHERE project_id = ? AND decision_id = ?
                """,
                (project_id, decision_id),
            ).fetchone()

            if existing_archive is None:
                raise LookupError("Decision not found.")