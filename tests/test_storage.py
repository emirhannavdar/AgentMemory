import sqlite3
from contextlib import closing

import pytest

from agentmemory.storage import (
    add_decision,
    get_decision,
    initialize_storage,
    list_decision_revisions,
    archive_decision,
)

from agentmemory.storage import (
    add_decision,
    get_decision,
    initialize_storage,
    update_decision,
)

def test_decision_persists_after_reopening_database(tmp_path):
    db_path = tmp_path / "memory.sqlite3"
    project_id = "project-a"
    title = "Use SQLite"
    body = "Keep project memory local."


    with closing(sqlite3.connect(db_path)) as write_connection:
        initialize_storage(write_connection)
        decision_id = add_decision(
            write_connection,
            project_id=project_id,
            title=title,
            body=body,
        )
        write_connection.commit()

    with closing(sqlite3.connect(db_path)) as read_connection:
        decision = get_decision(read_connection, project_id, decision_id)

        assert decision is not None
        assert decision["id"] == decision_id
        assert decision["project_id"] == project_id
        assert decision["title"] == title
        assert decision["body"] == body

def test_get_decision_returns_none_for_another_project(tmp_path):
    db_path = tmp_path / "memory.sqlite3"

    with closing(sqlite3.connect(db_path)) as connection:
        initialize_storage(connection)
        decision_id = add_decision(
            connection,
            project_id="project-a",
            title="Use SQLite",
            body="Keep project memory local.",
        )
        connection.commit()

        assert get_decision(connection, "project-a", decision_id) is not None
        assert get_decision(connection, "project-b", decision_id) is None

def test_first_update_preserves_original_decision_as_revision_one(tmp_path):
    db_path = tmp_path / "memory.sqlite3"
    project_id = "project-a"
    original_title = "Use SQLite"
    original_body = "Keep project memory local."
    new_title = "Use SQLite with FTS5"
    new_body = "Index project decisions for full-text search."

    with closing(sqlite3.connect(db_path)) as connection:
        initialize_storage(connection)
        decision_id = add_decision(
            connection,
            project_id=project_id,
            title=original_title,
            body=original_body,
        )
        connection.commit()

        update_decision(
            connection,
            project_id=project_id,
            decision_id=decision_id,
            title=new_title,
            body=new_body,
        )

        current = get_decision(connection, project_id, decision_id)
        assert current is not None
        assert current["title"] == new_title
        assert current["body"] == new_body

        revisions = list_decision_revisions(connection, project_id, decision_id)

        assert revisions == [
            {
                "revision_number": 1,
                "title": original_title,
                "body": original_body,
            }
        ]
        assert list_decision_revisions(connection, "project-b", decision_id) is None

def test_archived_decision_is_hidden_from_get_but_keeps_history(tmp_path):
    db_path = tmp_path / "memory.sqlite3"
    project_id = "project-a"
    original_title = "Use SQLite"
    original_body = "Keep project memory local."

    with closing(sqlite3.connect(db_path)) as connection:
        initialize_storage(connection)
        decision_id = add_decision(
            connection,
            project_id=project_id,
            title=original_title,
            body=original_body,
        )
        connection.commit()

        update_decision(
            connection,
            project_id=project_id,
            decision_id=decision_id,
            title="Use SQLite with FTS5",
            body="Index project decisions.",
        )
        assert get_decision(connection, project_id, decision_id) is not None

        archive_decision(
            connection,
            project_id=project_id,
            decision_id=decision_id,
        )
        connection.commit()

    with closing(sqlite3.connect(db_path)) as connection:
        assert get_decision(connection, project_id, decision_id) is None

        with pytest.raises(LookupError):
            update_decision(
                connection,
                project_id=project_id,
                decision_id=decision_id,
                title="Unexpected edit",
                body="An archived decision should stay unchanged.",
            )

        assert list_decision_revisions(connection, project_id, decision_id) == [
            {
                "revision_number": 1,
                "title": original_title,
                "body": original_body,
            }
        ]