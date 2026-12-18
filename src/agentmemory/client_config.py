import json
import os
import stat
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from .project import ProjectResolutionError, run_git


ClientName = Literal["codex", "claude", "cursor", "vscode"]
CONFIG_PATHS = {
    "codex": ".codex/config.toml",
    "claude": ".mcp.json",
    "cursor": ".cursor/mcp.json",
    "vscode": ".vscode/mcp.json",
}
SERVER_NAME = "agentmemory"


class SetupError(Exception):
    """Setup could not safely configure the selected local client."""


def worktree_root(directory: Path) -> Path:
    try:
        directory = directory.resolve(strict=True)
        result = run_git(directory, "rev-parse", "--show-toplevel")
        if result.returncode == 0:
            root = Path(os.fsdecode(result.stdout.rstrip(b"\r\n")))
            if root.is_absolute() and root.is_dir():
                return root.resolve(strict=True)
    except (OSError, RuntimeError, ValueError, ProjectResolutionError) as error:
        raise SetupError("Could not resolve the target Git worktree.") from error
    raise SetupError("Open the target project in a local Git worktree before running setup.")


def _read_config(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise SetupError("Duplicate JSON settings prevent a safe configuration update.")
    return result


def _server_config(
    client: ClientName, original: bytes | None, command: str, args: list[str],
) -> bytes | None:
    text = (original or b"").decode("utf-8")
    key = "mcp_servers" if client == "codex" else ("servers" if client == "vscode" else "mcpServers")
    if client == "codex":
        config = tomllib.loads(text)
    else:
        config = json.loads(text or "{}", object_pairs_hook=_unique_object)
    if not isinstance(config, dict) or not isinstance(config.get(key, {}), dict):
        raise SetupError("The client configuration does not contain an MCP server table.")
    servers = config.setdefault(key, {})
    if SERVER_NAME in servers:
        entry = servers[SERVER_NAME]
        if (
            isinstance(entry, dict) and entry.get("command") == command
            and entry.get("enabled", True) is True and entry.get("type", "stdio") == "stdio"
            and "url" not in entry
        ):
            if entry.get("args") == args:
                return None
            if args[:3] == ["-I", "-m", "agentmemory.mcp_server"] and entry.get("args") == args[1:]:
                entry["args"] = args
                if client != "codex":
                    return (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
                old = f"args = {json.dumps(args[1:], ensure_ascii=False)}"
                new = f"args = {json.dumps(args, ensure_ascii=False)}"
                if text.count(old) == 1:
                    updated = text.replace(old, new)
                    if tomllib.loads(updated) == config:
                        return updated.encode("utf-8")
        raise SetupError("An AgentMemory registration already exists with different settings.")

    if client != "codex":
        servers[SERVER_NAME] = {"command": command, "args": args}
        if client in ("claude", "vscode"):
            servers[SERVER_NAME]["type"] = "stdio"
        return (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

    entry = (
        f"[mcp_servers.{SERVER_NAME}]\n"
        f"command = {json.dumps(command, ensure_ascii=False)}\n"
        f"args = {json.dumps(args, ensure_ascii=False)}\n"
    )
    merged = text + ("\n\n" if text else "") + entry
    # An inline TOML table cannot be extended with a new section.
    tomllib.loads(merged)
    return merged.encode("utf-8")


def _git_status(worktree: Path, *args: str) -> int:
    result = run_git(worktree, *args)
    if result.returncode not in (0, 1):
        raise SetupError("Git could not check whether the client configuration is tracked or ignored.")
    return result.returncode


def _exclude_local_config(worktree: Path, relative: str) -> None:
    if _git_status(worktree, "check-ignore", "-q", "--", relative) == 0:
        return
    result = run_git(worktree, "rev-parse", "--path-format=absolute", "--git-path", "info/exclude")
    exclude_file = Path(os.fsdecode(result.stdout.rstrip(b"\r\n")))
    if result.returncode or not exclude_file.is_absolute():
        raise SetupError("Git could not locate its local exclude file.")
    exclude_file.parent.mkdir(parents=True, exist_ok=True)
    with exclude_file.open("ab") as handle:
        handle.write(f"\n/{relative}\n".encode("utf-8"))
    if _git_status(worktree, "check-ignore", "-q", "--", relative) != 0:
        raise SetupError(f"Git ignore rules still expose {relative}. The configuration was left alone.")


def _save_config(path: Path, original: bytes | None, updated: bytes) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if original is None:
        with path.open("xb") as handle:
            handle.write(updated)
        return
    with TemporaryDirectory(dir=path.parent, prefix=".agentmemory-") as staging:
        draft = Path(staging) / path.name
        draft.write_bytes(updated)
        draft.chmod(stat.S_IMODE(path.stat().st_mode))
        if _read_config(path) != original:
            raise SetupError("The client configuration changed during setup. Retry using the current file.")
        draft.replace(path)


def preview_client_registration(
    client: ClientName, worktree: Path, command: str, args: list[str],
) -> tuple[Path, bool]:
    """Validate and preview a client registration without writing any files."""
    relative = CONFIG_PATHS[client]
    path = worktree / relative
    try:
        if path.is_symlink() or path.parent.resolve() != path.parent:
            raise SetupError(f"The client configuration path is redirected. Check {relative} before setup.")
        original = _read_config(path)
        updated = _server_config(client, original, command, args)
        if updated is None:
            return path, False
        if _git_status(worktree, "ls-files", "--error-unmatch", "--", relative) == 0:
            raise SetupError(f"{relative} is tracked by Git. Setup keeps machine-specific paths out of tracked files.")
    except PermissionError as error:
        raise SetupError(
            f"Read access to the local {relative} registration was denied. "
            "Check file permissions, then retry."
        ) from error
    except (OSError, RuntimeError, ValueError, ProjectResolutionError) as error:
        raise SetupError(f"Could not safely inspect {relative}. Check its format and permissions.") from error
    return path, True


def register_client(
    client: ClientName, worktree: Path, command: str, args: list[str],
) -> tuple[Path, bool]:
    """Register AgentMemory for this worktree and preserve other client settings."""
    relative = CONFIG_PATHS[client]
    path = worktree / relative
    try:
        if path.is_symlink() or path.parent.resolve() != path.parent:
            raise SetupError(f"The client configuration path is redirected. Check {relative} before setup.")
        original = _read_config(path)
        updated = _server_config(client, original, command, args)
        if updated is None:
            return path, False
        if _git_status(worktree, "ls-files", "--error-unmatch", "--", relative) == 0:
            raise SetupError(f"{relative} is tracked by Git. Setup keeps machine-specific paths out of tracked files.")
        _exclude_local_config(worktree, relative)
        _save_config(path, original, updated)
        if _server_config(client, _read_config(path), command, args) is not None:
            raise SetupError("The client configuration could not be verified after writing.")
    except PermissionError as error:
        raise SetupError(
            f"Write access to the local {relative} registration or Git exclude file was denied. "
            "Use the coding client's approval flow for the setup command, then retry."
        ) from error
    except (OSError, RuntimeError, ValueError, ProjectResolutionError) as error:
        raise SetupError(f"Could not safely configure {relative}. Check its format and permissions.") from error
    return path, True
