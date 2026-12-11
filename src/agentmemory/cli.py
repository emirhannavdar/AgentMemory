import sqlite3
import typer

from contextlib import closing
from pathlib import Path
from .storage import add_decision, initialize_storage
from .storage import (
    add_decision,
    get_decision,
    initialize_storage,
    update_decision,
    list_decision_revisions,
    archive_decision,
)

app = typer.Typer()


@app.callback()
def main() -> None:
    """Manage local project memory."""


@app.command()
def add(
    db: Path = typer.Option(..., "--db", help="SQLite database path."),
    project: str = typer.Option(..., "--project", help="Project ID."),
    title: str = typer.Option(..., "--title", help="Decision title."),
    body: str = typer.Option(..., "--body", help="Decision text."),
) -> None:
    with closing(sqlite3.connect(db)) as connection:
        initialize_storage(connection)
        decision_id = add_decision(
            connection,
            project_id=project,
            title=title,
            body=body,
        )
        connection.commit()

    typer.echo(f"Saved decision {decision_id}")

@app.command()
def get(
    db: Path = typer.Option(..., "--db", help="SQLite database path."),
    project: str = typer.Option(..., "--project", help="Project ID."),
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
) -> None:
    db_uri = f"{db.resolve().as_uri()}?mode=ro"

    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            decision = get_decision(connection, project, decision_id)
    except sqlite3.Error:
        typer.echo("Could not read the memory database.", err=True)
        raise typer.Exit(code=1)

    if decision is None:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)

    typer.echo(decision["title"])
    typer.echo(decision["body"])

@app.command()
def update(
    db: Path = typer.Option(..., "--db", help="SQLite database path."),
    project: str = typer.Option(..., "--project", help="Project ID."),
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
    title: str = typer.Option(..., "--title", help="New decision title."),
    body: str = typer.Option(..., "--body", help="New decision text."),
) -> None:
    """Update a project decision and preserve its previous revision."""
    db_uri = f"{db.resolve().as_uri()}?mode=rw"

    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            initialize_storage(connection)
            update_decision(
                connection,
                project_id=project,
                decision_id=decision_id,
                title=title,
                body=body,
            )
    except LookupError:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)
    except sqlite3.Error:
        typer.echo("Could not update the memory database.", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"Updated decision {decision_id}")

@app.command()
def history(
    db: Path = typer.Option(..., "--db", help="SQLite database path."),
    project: str = typer.Option(..., "--project", help="Project ID."),
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
) -> None:
    """List the previous revisions of a project decision."""
    db_uri = f"{db.resolve().as_uri()}?mode=ro"

    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            revisions = list_decision_revisions(connection, project, decision_id)
    except sqlite3.Error:
        typer.echo("Could not read decision history.", err=True)
        raise typer.Exit(code=1)

    if revisions is None:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)

    if not revisions:
        typer.echo("No previous revisions.")
        return

    for revision in revisions:
        typer.echo(f"Revision {revision['revision_number']}: {revision['title']}")
        typer.echo(revision["body"])

@app.command()
def archive(
    db: Path = typer.Option(..., "--db", help="SQLite database path."),
    project: str = typer.Option(..., "--project", help="Project ID."),
    decision_id: int = typer.Option(..., "--id", min=1, help="Decision ID."),
) -> None:
    """Archive a decision and preserve its revision history."""
    db_uri = f"{db.resolve().as_uri()}?mode=rw"

    try:
        with closing(sqlite3.connect(db_uri, uri=True)) as connection:
            initialize_storage(connection)
            archive_decision(
                connection,
                project_id=project,
                decision_id=decision_id,
            )
    except LookupError:
        typer.echo("Decision not found.", err=True)
        raise typer.Exit(code=1)
    except sqlite3.Error:
        typer.echo("Could not archive the decision.", err=True)
        raise typer.Exit(code=1)

    typer.echo(f"Archived decision {decision_id}")