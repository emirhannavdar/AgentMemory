import json
from pathlib import Path

import typer

from ..diagnostics import Check, installation_checks
from ..project import default_database_path
from .context import DatabaseOption


def doctor(
    db: DatabaseOption = None,
    semantic: bool = typer.Option(False, "--semantic", help="Verify local model inference."),
    mcp: bool = typer.Option(False, "--mcp", help="Verify the local stdio handshake and tool list."),
    as_json: bool = typer.Option(False, "--json", help="Emit machine-readable JSON output."),
) -> None:
    """Check local AgentMemory installation and setup."""
    checks = installation_checks(Path.cwd(), db or default_database_path(), semantic=semantic, mcp=mcp)
    report_checks(checks, as_json=as_json)


# JSON is often stored in CI logs. Keep filesystem paths, subprocess output
# and exception messages local to the interactive report.
_SAFE_DETAILS = {
    ("Database", "INFO"): "No database exists yet.",
    ("Database", "PASS"): "Schema and integrity checks passed.",
    ("Database", "WARN"): "Legacy database without a search index.",
    ("Database", "FAIL"): "Could not verify database readability, schema or integrity.",
    ("Git", "PASS"): "Current worktree could be resolved.",
    ("Git", "WARN"): "Check Git availability and the current worktree.",
    ("Semantic search", "PASS"): "Local CPU inference succeeded.",
    ("Semantic search", "FAIL"): "Check the local model files and dependencies.",
    ("MCP stdio", "PASS"): "Handshake and required tool checks passed.",
    ("MCP stdio", "FAIL"): "Check the worktree, server handshake and required tools.",
}


def _json_check(check: Check) -> dict[str, str]:
    if check.name in {"Python", "SQLite FTS5"}:
        detail = check.detail  # Generated from runtime versions and fixed messages.
    else:
        detail = _SAFE_DETAILS.get((check.name, check.status), "Run doctor locally for details.")
    return {"status": check.status, "name": check.name, "detail": detail}


def report_checks(checks: list[Check], *, as_json: bool = False) -> None:
    ok = not any(check.status == "FAIL" for check in checks)
    if as_json:
        typer.echo(json.dumps({"ok": ok, "checks": [_json_check(check) for check in checks]}))
    else:
        for check in checks:
            typer.echo(f"[{check.status}] {check.name} - {check.detail}")
    if not ok:
        raise typer.Exit(code=1)
