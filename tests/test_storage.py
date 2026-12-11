import sqlite3
from contextlib import closing

from agentmemory.storage import add_decision, get_decision, initialize_storage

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