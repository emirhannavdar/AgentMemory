"""Five fixed questions, checked against real local scan output on synthetic data."""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from agentmemory.dashboard.data import Dashboard
from agentmemory.git_intelligence.service import scan
from agentmemory.git_intelligence.summary import summary
from agentmemory.project import resolve_git_project

BUDGETS = (1024, 2048, 4096, 8192)

def run():
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve() / "demo"
        root.mkdir()

        def git(*args):
            return subprocess.check_output(
                [
                    "git",
                    "-c",
                    "user.name=Demo",
                    "-c",
                    "user.email=demo@example.org",
                    "-c",
                    "commit.gpgsign=false",
                    "-c",
                    "core.autocrlf=false",
                    *args,
                ],
                cwd=root,
            )

        git("init", "-q")
        (root / "cache.py").write_text(
            'import sqlite3\ndef main():\n    return sqlite3.connect(":memory:")\n'
        )
        (root / "test_cache.py").write_text("import cache\n\ndef test_open():\n    cache.main().close()\n")
        p = root / "pyproject.toml"
        p.write_text('[project.scripts]\ncache="cache:main"\n')
        git("add", ".")
        git("commit", "-qm", "feat: cache")
        p.write_text(p.read_text() + '[project]\ndependencies=["redis"]\n')
        git("commit", "-qam", "feat: add redis")
        git("revert", "--no-edit", "HEAD")
        
        memory = Dashboard(root, resolve_git_project(root), Path(tmp) / "memory.db")
        scan(memory)
        
        expected = dict(
            store={"sqlite3"},
            entry={"cache:main"},
            removed={"redis"},
            tests={"test_cache.py"},
            reason={"Reason unknown"},
        )
        raw = git("log", "-p", "--format=%H %s%n%b") + b"".join(
            git("show", f"HEAD:{name}") for name in ("pyproject.toml", "cache.py", "test_cache.py")
        )
        
        for budget in BUDGETS:
            answer = summary(memory, budget=budget)
            formatted = json.dumps(answer, ensure_ascii=False, indent=2)
            utf8_bytes = len(formatted.encode("utf-8"))
            assert utf8_bytes <= budget, f"Response ({utf8_bytes}B) exceeded budget ({budget}B)"
            
            rows = answer["items"]
            for r in rows:
                assert r.get("path") or r.get("commit"),f"Observation missing path/commit: {r}" 
            
            actual = {
                "store": {x for r in rows if r["path"] == "cache.py" for x in r.get("imports", [])},
                "entry": {x for r in rows for x in r.get("entries", [])},
                "removed": {
                    r["dependency"]
                    for r in rows
                    if r["kind"] == "dependency"
                    and r["title"].startswith("Removed ")
                    and r["in_head_manifest"] is False
                },
                "tests": {r["path"] for r in rows if r.get("other") == "cache.py" and r["kind"] == "import"},
                "reason": {r["reason"] for r in rows if r["kind"] == "revert" and r["inverse_in_scope"]},
            }
            
            retained = [k for k, v in expected.items() if actual[k] == v]
            omitted_answers = [k for k in expected if not actual[k]]
            explicit_unknown = "Reason unknown" in actual["reason"]
            if budget == 8192:
                assert expected == actual, actual
                
            print(
                dict(
                    budget=budget,
                    raw=len(raw),
                    utf8_bytes=utf8_bytes,
                    omitted_records=answer["omitted"],
                    omitted_answers=len(omitted_answers),
                    explicit_unknown=int(explicit_unknown),
                    retained=retained,
                )
            )


if __name__ == "__main__":
    run()
