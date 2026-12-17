from importlib.metadata import PackageNotFoundError, version as package_version
from pathlib import Path
import shutil

PACKAGE_NAME = "agentmemory-local"


def installed_package_version() -> str:
    """Return the installed agentmemory-local distribution version."""
    try:
        return package_version(PACKAGE_NAME)
    except PackageNotFoundError:
        return "0.2.0"


def server_args(worktree: Path, database: Path | None = None) -> list[str]:
    """Keep project files and PYTHONPATH out of the server's import path."""
    args = ["-I", "-m", "agentmemory.mcp_server", "--worktree", str(worktree)]
    if database is not None:
        args.extend(["--db", str(database)])
    return args


def uvx_executable() -> str | None:
    """Locate uvx on PATH and return its resolved executable path if available."""
    found = shutil.which("uvx")
    if not found:
        return None
    return str(Path(found).resolve())


def uvx_server_args(
    worktree: Path,
    database: Path | None = None,
    *,
    version: str | None = None,
) -> list[str]:
    """Build isolated uvx arguments that ignore repo uv config and ambient PYTHONPATH."""
    pinned = version or installed_package_version()
    return [
        "--no-config",
        "--from",
        f"{PACKAGE_NAME}=={pinned}",
        "python",
        *server_args(worktree, database),
    ]
