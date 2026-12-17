"""Exercise the documented Codex setup in an isolated source installation."""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory


def run(command: list[str], project: Path, env: dict[str, str]) -> str:
    result = subprocess.run(
        command, cwd=project, env=env, stdout=subprocess.PIPE,
        text=True, encoding="utf-8", timeout=90,
    )
    if result.returncode:
        print(result.stdout, end="", file=sys.stderr)
        result.check_returncode()
    return result.stdout


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def check_clean_install() -> None:
    source = Path(__file__).resolve().parents[1]
    uv = shutil.which("uv")
    if uv is None:
        raise RuntimeError("uv is required for the clean installation check.")

    with TemporaryDirectory(prefix="agentmemory-install-") as directory:
        sandbox = Path(directory).resolve()
        worktree = sandbox / "target project"
        worktree.mkdir()
        environment = sandbox / "isolated-venv"
        database = sandbox / "memory.sqlite3"
        env = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith("GIT_") and name not in {"VIRTUAL_ENV", "PYTHONHOME", "PYTHONPATH"}
        }
        env.update(
            UV_PROJECT_ENVIRONMENT=str(environment),
            AGENTMEMORY_DB=str(database),
            PYTHONIOENCODING="utf-8",
        )
        run(["git", "init", "--quiet"], worktree, env)
        cli = [
            uv, "run", "--locked", "--offline", "--no-dev", "--python", "3.12",
            "--project", str(source), "agentmemory",
        ]
        setup = [*cli, "setup", "--client", "codex", "--worktree", str(worktree), "--db", str(database)]
        setup_output = run(setup, worktree, env)
        print(setup_output, end="")
        require("[PASS] MCP stdio" in setup_output, "Setup did not verify the local MCP handshake.")

        relative_config = ".codex/config.toml"
        config = worktree / relative_config
        original = config.read_bytes()
        registered = tomllib.loads(original.decode("utf-8"))["mcp_servers"]["agentmemory"]
        interpreter = Path(registered["command"])
        require(
            interpreter.is_relative_to(environment) and interpreter.is_file(),
            "Setup used the wrong Python environment.",
        )
        require(
            registered["args"] == [
                "-I", "-m", "agentmemory.mcp_server", "--worktree", str(worktree), "--db", str(database),
            ],
            "The MCP launch command is not bound to the temporary worktree and database.",
        )

        repeat = run(setup, worktree, env)
        require("Verified existing registration" in repeat, "Repeated setup did not recognize the existing registration.")
        require(config.read_bytes() == original, "Repeated setup changed the configuration.")
        run(["git", "check-ignore", "-q", "--", relative_config], worktree, env)
        require(
            not run(["git", "status", "--porcelain", "--untracked-files=all"], worktree, env),
            "Setup left tracked or visible untracked files in the target project.",
        )

        doctor_output = run([*cli, "doctor", "--mcp", "--db", str(database)], worktree, env)
        print(doctor_output, end="")
        require(
            "[PASS] MCP stdio" in doctor_output and "14 required tools" in doctor_output,
            "Doctor did not verify all fourteen MCP tools.",
        )
        require(not database.exists(), "Setup or doctor created a memory database.")

    print("Clean Codex setup, repeatability, and MCP diagnostics passed.")


if __name__ == "__main__":
    check_clean_install()
