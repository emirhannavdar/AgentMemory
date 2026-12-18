import json
import sqlite3
from pathlib import Path

import typer

from .._mcp.database import _read_database, _write_database
from ..health.decisions import decisions
from ..health.similarity import similar_pairs
from ..project import GitProject, ProjectResolutionError, default_database_path
from ..retention import DEFAULT_DAYS, archive_candidates, candidates
from .context import DatabaseOption, ProjectOption, _existing_project_id, _project_scope


def _evaluate(path: Path, scope: GitProject | str, days: int, apply: bool) -> int:
    if not path.exists():
        return 0
    database = _write_database(path, create_parent=False) if apply else _read_database(path)
    with database as connection:
        if connection is None:
            return 0
        try:
            project = _existing_project_id(connection, scope)
        except LookupError:
            return 0
        if apply:
            return archive_candidates(connection, project, days)

        matches = candidates(connection, project, days)
        for record, age in matches.items():
            title, = connection.execute(
                "SELECT title FROM decisions WHERE project_id = ? AND id = ?",
                (project, record),
            ).fetchone()
            typer.echo(f"#{record} ({age} days) {title!r}")
        return len(matches)


def run_cleanup(path: Path, scope: GitProject | str, days: int, *, apply: bool) -> None:
    try:
        count = _evaluate(path, scope, days, apply)
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as error:
        typer.echo("Could not safely evaluate the archive policy.", err=True)
        raise typer.Exit(1) from error
    if apply:
        typer.echo(f"Archived decisions: {count}")
    else:
        typer.echo(f"Eligible decisions: {count}. Preview only. Use --apply to archive.")


def _report_inputs(connection, scope, days):
    if connection is None:
        return [], {}
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
    if not tables:
        return [], {}
    if "decisions" not in tables:
        raise ValueError("Missing decisions table.")
    try:
        project = _existing_project_id(connection, scope)
    except LookupError:
        return [], {}  # The worktree has not been registered yet.
    items = decisions(connection, project, tables, Path.cwd())
    return [item for item in items if not item["archived"]], candidates(connection, project, days)


def _report(path: Path, scope: GitProject | str, days: int) -> dict:
    with _read_database(path) as connection:
        active, eligible = _report_inputs(connection, scope, days)

    def group(ids):
        return dict(count=len(ids), examples=[[str(record)] for record in ids[:50]])

    count, pairs, checked, complete = similar_pairs(active)
    groups = {
        "evidence": group([item["id"] for item in active if item["reasons"]]),
        "conflicts": group([item["id"] for item in active if item["conflict"]]),
        "similarity": dict(count=count, examples=pairs, candidates=checked, complete=complete),
        "archive": group(list(eligible)),
    }
    # Keep pasted suggestions non-mutating. Include only IDs from this project.
    steps = []
    if groups["conflicts"]["count"]:
        steps.append("agentmemory conflicts --help")
    review = groups["evidence"]["examples"] or pairs
    if review:
        steps.append(f"agentmemory update --id {review[0][0]} --help")
    if eligible:
        steps.append(f"agentmemory archive --id {next(iter(eligible))} --help")
    return dict(read_only=True, active=len(active), days=days, groups=groups, next_steps=steps)


def _show_report(path: Path, scope: GitProject | str, days: int, as_json: bool) -> None:
    try:
        report = _report(path, scope, days)
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError, ProjectResolutionError) as error:
        typer.echo("Could not safely evaluate the maintenance report.", err=True)
        raise typer.Exit(1) from error
    if as_json:
        typer.echo(json.dumps(report))
        return
    typer.echo(f"Read-only report: {report['active']} active decisions, archive age {days} days")
    for name, group in report["groups"].items():
        examples = ", ".join("/".join(ids) for ids in group["examples"])
        partial = " (partial)" if not group.get("complete", True) else ""
        typer.echo(f"{name}: {group['count']}{partial}" + (f" | IDs: {examples}" if examples else ""))
    for command in report["next_steps"]:
        typer.echo(command)


def cleanup(
    db: DatabaseOption = None,
    project: ProjectOption = None,
    days: int = typer.Option(DEFAULT_DAYS, min=1, max=36500, help="Minimum days since the last write."),
    apply: bool = typer.Option(False, "--apply", help="Archive eligible decisions in this project."),
    report: bool = typer.Option(False, "--report", help="Show a read-only maintenance summary without decision text."),
    as_json: bool = typer.Option(False, "--json", help="Print the maintenance report as JSON."),
) -> None:
    """Preview old decisions without keys, source evidence or checkpoint references."""
    if report and apply:
        raise typer.BadParameter("--report cannot be combined with --apply.")
    if as_json and not report:
        raise typer.BadParameter("--json requires --report.")
    path = (db or default_database_path()).resolve()
    scope = _project_scope(project)
    if report:
        _show_report(path, scope, days, as_json)
    else:
        run_cleanup(path, scope, days, apply=apply)
