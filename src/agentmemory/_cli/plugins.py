import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import typer

from ..plugins.loader import NAME, parse, read_file
from ..plugins.registry import change, installed
from ..preferences import scope_key
from ..project import default_database_path
from .context import DatabaseOption, ProjectOption, _project_scope

plugin = typer.Typer(help="Manage local data-only TOML plugins.")


def project_key(db, project):
    return scope_key(db or default_database_path(), _project_scope(project))


@contextmanager
def _errors(*, validation_json=False):
    try:
        yield
    except ValueError as error:
        if validation_json:
            typer.echo(json.dumps({"valid": False, "error": str(error)}))
        else:
            typer.echo(str(error), err=True)
        raise typer.Exit(2) from error
    except (OSError, sqlite3.Error) as error:
        if validation_json:
            typer.echo(json.dumps({"valid": False, "error": "Cannot access plugin data."}))
        else:
            typer.echo("Cannot access plugin data.", err=True)
        raise typer.Exit(1) from error


@plugin.command()
def validate(path: Path, as_json: bool = typer.Option(False, "--json", help="Emit machine-readable JSON output.")):
    """Validate a template or rule without installing it."""
    with _errors(validation_json=as_json):
        spec = parse(read_file(path))
        if as_json:
            typer.echo(json.dumps({"valid": True, "name": spec.get("name"),
                                   "type": spec["type"], "version": spec["version"]}))
        else:
            typer.echo(f"Valid {spec['type']} plugin (v{spec['version']})")


def _metadata(item):
    # A corrupt registry entry can lack a version or have an unchecked name.
    name = item["name"]
    description = item["description"]
    if re.search(r"(?<![\w/])(?:[A-Za-z]:[\\/]|\\\\|/|~/)\S", description):
        description = "[redacted]"
    return {
        "name": name if isinstance(name, str) and NAME.fullmatch(name) else None,
        "type": item["type"], "enabled": item["enabled"],
        "description": description, "version": item.get("version"),
    }


@plugin.command("list")
def list_plugins(db: DatabaseOption = None, project: ProjectOption = None,
                 as_json: bool = typer.Option(False, "--json", help="Emit machine-readable JSON output.")):
    with _errors():
        items = installed(project_key(db, project))
        if as_json:
            typer.echo(json.dumps([_metadata(item) for item in items]))
            return
        if not items:
            typer.echo("No project plugins installed.")
        for item in items:
            state = "enabled" if item["enabled"] else "disabled"
            typer.echo(f"{item['name']}  {item['type']}  {state}")


@plugin.command()
def install(path: Path, db: DatabaseOption = None, project: ProjectOption = None):
    with _errors():
        name = change(project_key(db, project), "install", data=read_file(path))
        typer.echo(f"Installed {name} (disabled)")


@plugin.command()
def enable(name: str, db: DatabaseOption = None, project: ProjectOption = None):
    with _errors():
        typer.echo("Enabled " + change(project_key(db, project), "enable", name))


@plugin.command()
def disable(name: str, db: DatabaseOption = None, project: ProjectOption = None):
    with _errors():
        typer.echo("Disabled " + change(project_key(db, project), "disable", name))


@plugin.command()
def remove(name: str, yes: bool = typer.Option(False, "--yes"),
           db: DatabaseOption = None, project: ProjectOption = None):
    with _errors():
        if not yes:
            raise ValueError("Plugin removal requires --yes.")
        typer.echo("Removed " + change(project_key(db, project), "remove", name))
