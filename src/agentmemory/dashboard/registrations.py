"""Inspect a bounded local configuration without following client-provided paths."""

import json
import os
import stat
import sys
import tomllib
from pathlib import Path

from .._mcp.launch import server_args, uvx_executable, uvx_server_args
from ..client_config import CONFIG_PATHS, SERVER_NAME, SetupError, _unique_object
from ..project import default_database_path

MAX_CONFIG = 256 * 1024


def _checked(path: Path, *, directory=False):
    info = path.lstat()
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if not expected(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError
    if not directory and (info.st_nlink != 1 or info.st_size > MAX_CONFIG):
        raise ValueError
    return info


def _read_local(root: Path, relative: str) -> str:
    path = root / relative
    # Never consult per-user client settings, even in a Git-managed home.
    home = Path.home().resolve()
    if root in (home, home / ".codex", home / ".cursor", home / ".vscode"):
        raise ValueError
    if os.environ.get("CODEX_HOME") and path.parent == Path(os.environ["CODEX_HOME"]).absolute():
        raise ValueError
    parent = _checked(path.parent, directory=True)
    if path.parent.resolve(strict=True) != path.parent:
        raise ValueError
    expected = _checked(path)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_NONBLOCK", 0)
    if os.open in os.supports_dir_fd:
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            if not os.path.samestat(parent, os.fstat(directory)):
                raise ValueError
            fd = os.open(path.name, flags, dir_fd=directory)
        finally:
            os.close(directory)
    else:
        fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as stream:
        if not os.path.samestat(expected, os.fstat(fd)) or not os.path.samestat(expected, _checked(path)):
            raise ValueError
        data = stream.read(MAX_CONFIG + 1)
        if len(data) > MAX_CONFIG:
            raise ValueError
    return data.decode("utf-8")


def _tail_binding(tail: list[str], root: Path, database: Path, *, legacy: bool = False) -> str:
    if len(tail) not in (1, 3) or (len(tail) == 3 and tail[1] != "--db"):
        return "custom"
    # Compare paths lexically. Even resolving an untrusted UNC path can trigger I/O.
    if not Path(tail[0]).is_absolute() or (len(tail) == 3 and not Path(tail[2]).is_absolute()):
        return "custom"
    if Path(tail[0]) != root:
        return "worktree"
    target = Path(tail[2]) if len(tail) == 3 else default_database_path().resolve()
    if target != database:
        return "database"
    return "legacy" if legacy else "matched"


def _binding(entry: dict, root: Path, database: Path) -> str:
    if entry.get("enabled") is False or entry.get("disabled") is True:
        return "disabled"
    if (entry.keys() - {"command", "args", "enabled", "disabled", "type"}
            or entry.get("enabled", True) is not True or entry.get("disabled", False) is not False
            or entry.get("type", "stdio") != "stdio"):
        return "custom"
    command = entry.get("command")
    args = entry.get("args")
    if not isinstance(command, str) or not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
        return "custom"
    if command == sys.executable:
        legacy = args[:1] == ["-m"]
        normalized = ["-I", *args] if legacy else args
        if normalized[:4] != server_args(root)[:4]:
            return "custom"
        return _tail_binding(normalized[4:], root, database, legacy=legacy)
    uvx_path = uvx_executable()
    uvx_commands = {"uvx"} | ({uvx_path} if uvx_path else set())
    if command in uvx_commands:
        prefix = uvx_server_args(root)[:8]
        if args[:8] != prefix:
            return "custom"
        return _tail_binding(args[8:], root, database)
    return "custom"


def registration(client: str, root: Path, database: Path) -> str:
    try:
        text = _read_local(root, CONFIG_PATHS[client])
        codex = client == "codex"
        data = tomllib.loads(text) if codex else json.loads(text, object_pairs_hook=_unique_object)
        if not isinstance(data, dict):
            return "invalid"
        entries = data.get("mcp_servers" if codex else ("servers" if client == "vscode" else "mcpServers"), {})
        if not isinstance(entries, dict):
            return "invalid"
        if SERVER_NAME not in entries:
            return "missing"
        entry = entries[SERVER_NAME]
        return _binding(entry, root, database) if isinstance(entry, dict) else "invalid"
    except FileNotFoundError:
        return "missing"
    except (OSError, RuntimeError, ValueError, OverflowError, SetupError):
        return "invalid"
