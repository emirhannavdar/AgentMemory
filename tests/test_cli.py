from typer.testing import CliRunner

from agentmemory.cli import app


def test_get_does_not_create_missing_database(tmp_path):
    db_path = tmp_path / "missing.sqlite3"

    result = CliRunner().invoke(
        app,
        ["get", "--db", str(db_path), "--project", "project-a", "--id", "1"],
    )

    assert result.exit_code == 1
    assert not db_path.exists()