import asyncio
import json
import os
import subprocess
import sys

from mcp import Client, StdioServerParameters
import pytest
from test_git_discovery import commit, git
from test_git_discovery import project as project
from typer.testing import CliRunner

from agentmemory._mcp.launch import server_args
from agentmemory.cli import app
from agentmemory.dashboard.data import Dashboard
from agentmemory.git_intelligence import scan as scan_module, snapshots
from agentmemory.git_intelligence.architecture.graph import MAX_CYCLE_VISITS, _latest_commits, find_cycles
from agentmemory.git_intelligence.architecture.service import analyze
from agentmemory.git_intelligence.impact_analysis.graph import impact
from agentmemory.git_intelligence.preflight.service import analyze as analyze_preflight
from agentmemory.git_intelligence.reader import ScanError
from agentmemory.git_intelligence.service import report as raw_report, scan
from agentmemory.git_intelligence.source import python_source
from agentmemory.project import resolve_git_project


def put(root, path, text):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def commit_at(root, message, timestamp):
    env = os.environ.copy()
    env["GIT_AUTHOR_DATE"] = f"@{timestamp} +0000"
    env["GIT_COMMITTER_DATE"] = f"@{timestamp} +0000"
    subprocess.check_output(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Example",
            "-c",
            "user.email=user@example.org",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.autocrlf=false",
            "add",
            "-A",
        ],
        env=env,
    )
    subprocess.check_output(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Example",
            "-c",
            "user.email=user@example.org",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.autocrlf=false",
            "commit",
            "-qm",
            message,
        ],
        env=env,
    )
    return git(root, "rev-parse", "HEAD")


def by_kind(report, kind):
    return [row for row in report["items"] if row["kind"] == kind]


def test_single_package_layers_entry_points_isolated_and_cli(project, monkeypatch):
    root = project.directory
    put(
        root,
        "pyproject.toml",
        '[project]\nname="demo"\ndependencies=["redis"]\n[project.scripts]\ndemo="cli:main"\n',
    )
    put(root, "cli.py", "import service\nimport json\nimport redis\n")
    put(root, "service.py", "import store\n")
    put(root, "store.py", "VALUE = 1\n")
    # Directory name intentionally resembles an architecture layer to verify names are never trusted.
    put(root, "services/orphan.py", "x = 42\n")
    put(root, "tests/test_service.py", "import service\n")
    oid = commit(root, "feat: add layered demo")
    scan(project)

    report = analyze(project)
    assert report["state"] == "current"
    assert report["summary"]["level"] == "module"
    assert report["summary"]["packages"] == 1
    assert report["summary"]["modules"] == 4
    assert report["summary"]["isolated_modules"] == 1
    assert report["summary"]["has_cycles"] is False
    assert report["summary"]["cycles"] == 0
    assert report["summary"]["cycles_incomplete"] is False

    modules = {m["path"]: m for m in by_kind(report, "module")}
    assert set(modules) == {"cli.py", "service.py", "store.py", "services/orphan.py"}
    assert modules["cli.py"]["layer"] == "entry"
    assert modules["service.py"]["layer"] == "intermediate"
    assert modules["store.py"]["layer"] == "foundation"
    assert modules["services/orphan.py"]["isolated"] is True
    assert modules["services/orphan.py"]["layer"] == "unclassified"
    assert all(m["layer_basis"] == "inferred" and m["commit"] == oid for m in modules.values())

    edges = {(e["source"], e["target"]) for e in by_kind(report, "module_edge")}
    assert edges == {("cli.py", "service.py"), ("service.py", "store.py")}

    entries = by_kind(report, "entry_point")
    assert any(
        e["path"] == "cli.py" and e["via"] == "manifest" and e["basis"] == "observed" and e["target"] == "cli:main"
        for e in entries
    )
    assert not by_kind(report, "unresolved")

    monkeypatch.chdir(root)
    cli = CliRunner().invoke(app, ["git", "architecture", "--db", str(project.database), "--json"])
    assert cli.exit_code == 0, cli.output
    assert json.loads(cli.stdout) == report

def test_relative_imports_use_importing_package(project):
    root = project.directory
    put(root, "pkg/__init__.py", "from . import a\n")
    put(root, "pkg/a.py", "from . import b as sibling\n")
    put(root, "pkg/b.py", "from . import a\n")
    put(root, "pkg/nested/main.py", "from ..shared import VALUE as v\nfrom .. import ambiguous, component\n")
    put(root, "pkg/component/__init__.py", "")
    put(root, "pkg/shared.py", "VALUE = 1\n")
    put(root, "pkg/VALUE.py", "")
    put(root, "pkg/ambiguous.py", "")
    put(root, "pkg/ambiguous/__init__.py", "")
    put(root, "pkg/invalid.py", "from .. import outside\nfrom . import absent\n")
    put(root, "outside.py", "")
    put(root, "other/b.py", "")
    put(root, "other/shared.py", "")
    put(root, "other/absent.py", "")
    put(root, "apps/sample/pyproject.toml", '[project]\nname="sample"\n')
    put(root, "apps/sample/src/sample/nested/mod.py", "from .. import local\nfrom ... import alien\n")
    put(root, "apps/sample/src/sample/local.py", "")
    put(root, "apps/sample/src/alien.py", "")
    commit(root, "Add independent packages and a relative import cycle")
    scan(project)

    report = analyze(project)
    edges = {(edge["source"], edge["target"]) for edge in by_kind(report, "module_edge")}
    assert edges == {
        ("pkg/__init__.py", "pkg/a.py"),
        ("pkg/a.py", "pkg/b.py"),
        ("pkg/b.py", "pkg/a.py"),
        ("pkg/nested/main.py", "pkg/shared.py"),
        ("pkg/nested/main.py", "pkg/component/__init__.py"),
        ("apps/sample/src/sample/nested/mod.py", "apps/sample/src/sample/local.py"),
    }
    saved = {(row["path"], row["other"]) for row in by_kind(raw_report(project), "import")}
    assert saved == edges
    cycles = [cycle["nodes"] for cycle in by_kind(report, "cycle") if cycle["scope"] == "module"]
    assert cycles == [["pkg/a.py", "pkg/b.py", "pkg/a.py"]]
    unresolved = {(item["path"], item["target"]) for item in by_kind(report, "unresolved")}
    assert unresolved == {
        ("pkg/nested/main.py", "..ambiguous"),
        ("pkg/invalid.py", "..outside"),
        ("pkg/invalid.py", ".absent"),
        ("apps/sample/src/sample/nested/mod.py", "...alien"),
    }


def test_relative_imports_are_saved_for_impact_and_architecture(project):
    root = project.directory
    put(root, "pkg/__init__.py", "")
    put(root, "pkg/shared.py", "X = 1\n")
    put(root, "other/__init__.py", "")
    put(root, "other/shared.py", "X = 2\n")
    commit(root, "Add packages with independent shared modules")
    put(root, "pkg/client.py", "from .shared import X\n")
    commit(root, "Add a source importer")
    put(root, "pkg/test_api.py", "from .shared import X\n")
    commit(root, "Add an independently committed test importer")
    put(root, "other/client.py", "from .shared import X\n")
    commit(root, "Add an importer in the unrelated package")
    scan(project)

    rows = raw_report(project)["items"]
    for results in (
        impact(rows, {"pkg/shared.py"}, 1),
        analyze_preflight(project, "preflight", files=["pkg/shared.py"], depth=1)["items"],
    ):
        assert {(row["path"], row["via"]) for row in results if row["kind"] == "dependent"} == {
            ("pkg/client.py", "import"),
            ("pkg/test_api.py", "import"),
        }
        assert [(row["path"], row["via"]) for row in results if row["kind"] == "related_test"] == [
            ("pkg/test_api.py", "import"),
        ]
    assert {(row["source"], row["target"], row["via"]) for row in by_kind(analyze(project), "module_edge")} == {
        ("pkg/client.py", "pkg/shared.py", "relative_import"),
        ("other/client.py", "other/shared.py", "relative_import"),
    }


def test_python_parser_bounds_relative_evidence_and_keeps_absolute_imports():
    relative = python_source("from . import b as sibling\nfrom ..shared import VALUE\nfrom shared import VALUE\n")
    assert relative == {
        "imports": ["shared"],
        "relative_imports": [
            {"level": 1, "module": "", "name": "b", "alias": "sibling"},
            {"level": 2, "module": "shared", "name": "VALUE"},
        ],
    }
    assert len(python_source("\n".join(f"from . import item{i}" for i in range(80)))["relative_imports"]) == 60


def test_relative_imports_require_explicit_refresh_of_older_scans(project, monkeypatch):
    root = project.directory
    put(root, "pkg/a.py", "from . import b\n")
    put(root, "pkg/b.py", "")
    commit(root, "Add sibling modules")

    # Seed the same checkout with a v3-style fact that dropped relative imports.
    current_analyze = scan_module.analyze

    def old_analyze(path, data):
        fact = current_analyze(path, data)
        fact.pop("relative_imports", None)
        return fact

    with monkeypatch.context() as legacy:
        legacy.setattr(snapshots, "FORMAT", 3)
        legacy.setattr(scan_module, "analyze", old_analyze)
        scan(project)
        assert not by_kind(analyze(project), "module_edge")

    previous_db = project.database.read_bytes()
    stale = analyze(project)
    assert stale["state"] == "stale" and not stale["items"]
    assert "Refresh this older scan" in stale["message"]
    assert project.database.read_bytes() == previous_db
    assert scan(project)["cached"] is False
    edges = by_kind(analyze(project), "module_edge")
    assert [(edge["source"], edge["target"]) for edge in edges] == [("pkg/a.py", "pkg/b.py")]
    assert scan(project)["cached"] is True


def test_multi_package_js_ts_and_python_with_package_drilldown(project, monkeypatch):
    root = project.directory
    put(root, "package.json", '{"name":"web-root","workspaces":["apps/*","libs/*"]}')
    put(
        root,
        "apps/web/package.json",
        '{"name":"web","main":"src/index.ts","dependencies":{"@org/ui":"workspace:*"}}',
    )
    put(root, "apps/web/src/index.ts", "export const app = 1;\n")
    put(root, "libs/ui/package.json", '{"name":"@org/ui","main":"src/button.js"}')
    put(root, "libs/ui/src/button.js", "export const button = 2;\n")
    put(
        root,
        "pyproject.toml",
        '[project]\nname="py-root"\ndependencies=["core-lib"]\n'
        '[tool.uv.workspace]\nmembers=["py/*"]\n'
        '[tool.uv.sources]\ncore-lib={workspace=true}\n',
    )
    put(root, "py/core/pyproject.toml", '[project]\nname="core-lib"\n')
    put(root, "py/core/runner.py", "import helper\n")
    put(root, "py/core/helper.py", "OK = True\n")
    commit(root, "feat: add mixed workspace")
    scan(project)

    full = analyze(project)
    assert full["summary"]["packages"] == 4
    pkg_edges = {(e["source"], e["target"]): e for e in by_kind(full, "package_edge")}
    assert ("apps/web", "libs/ui") in pkg_edges
    assert pkg_edges[("apps/web", "libs/ui")]["basis"] == "observed"
    assert (".", "py/core") in pkg_edges
    assert any("JavaScript/TypeScript" in note for note in full.get("notes", []))

    # Large-graph progressive zoom starts at package level and drills into a package.
    zoomed = analyze(project, module_limit=2)
    assert zoomed["summary"]["level"] == "package"
    assert not by_kind(zoomed, "module")
    assert not by_kind(zoomed, "module_edge")
    assert by_kind(zoomed, "package") and by_kind(zoomed, "package_edge")

    drilled = analyze(project, package="py/core", module_limit=2)
    assert drilled["summary"]["level"] == "module"
    assert drilled["scope"]["package"] == "py/core"
    assert {m["path"] for m in by_kind(drilled, "module")} == {"py/core/runner.py", "py/core/helper.py"}
    assert {(e["source"], e["target"]) for e in by_kind(drilled, "module_edge")} == {
        ("py/core/runner.py", "py/core/helper.py")
    }

    monkeypatch.chdir(root)
    cli = CliRunner().invoke(
        app, ["git", "architecture", "--package", "apps/web", "--db", str(project.database), "--json"]
    )
    assert cli.exit_code == 0, cli.output
    web = json.loads(cli.stdout)
    assert web["scope"]["package"] == "apps/web"
    assert web["summary"]["packages"] == 1
    assert web["summary"]["modules"] == 1
    assert [p["package"] for p in by_kind(web, "package")] == ["apps/web"]
    assert by_kind(web, "package")[0]["selected"] is True
    ctx = by_kind(web, "package_context")
    assert len(ctx) == 1 and ctx[0]["package"] == "libs/ui" and ctx[0]["context"] is True
    assert any(e["source"] == "apps/web" and e["target"] == "libs/ui" for e in by_kind(web, "package_edge"))
    assert any(e["path"] == "apps/web/src/index.ts" and e["via"] == "manifest" for e in by_kind(web, "entry_point"))
    assert by_kind(web, "module")[0]["layer"] == "unclassified"


def test_cycles_same_named_modules_and_missing_imports(project):
    root = project.directory
    put(root, "package.json", '{"name":"ws","workspaces":["pkg/*"]}')
    put(root, "pkg/a/package.json", '{"name":"pkg-a","dependencies":{"pkg-b":"workspace:*"}}')
    put(root, "pkg/b/package.json", '{"name":"pkg-b","dependencies":{"pkg-a":"workspace:*"}}')
    put(root, "a.py", "import b\nimport missing_lib\n")
    put(root, "b.py", "import a\n")
    put(root, "alpha/utils.py", "X = 1\n")
    put(root, "beta/utils.py", "Y = 2\n")
    put(root, "ambiguous.py", "import utils\n")
    put(root, "qualified.py", "import alpha.utils\n")
    commit(root, "feat: add cycle, duplicate stems and missing import")
    scan(project)

    report = analyze(project)
    assert report["summary"]["has_cycles"] is True
    assert report["summary"]["cyclic_components"] == 2
    assert report["summary"]["cyclic_nodes"] == 4
    cycles = by_kind(report, "cycle")
    pkg_cycle = next(c for c in cycles if c["scope"] == "package")
    mod_cycle = next(c for c in cycles if c["scope"] == "module")
    assert pkg_cycle["nodes"] == ["pkg/a", "pkg/b", "pkg/a"]
    assert pkg_cycle["basis"] == "observed"
    assert mod_cycle["nodes"] == ["a.py", "b.py", "a.py"]
    assert mod_cycle["basis"] == "inferred"
    assert len(mod_cycle["edges"]) == 2

    modules = {m["path"]: m for m in by_kind(report, "module")}
    assert modules["a.py"]["in_cycle"] is True and modules["a.py"]["layer"] == "unclassified"
    assert modules["b.py"]["in_cycle"] is True and modules["b.py"]["layer"] == "unclassified"

    mod_edges = {(e["source"], e["target"]): e for e in by_kind(report, "module_edge")}
    assert ("qualified.py", "alpha/utils.py") in mod_edges
    assert mod_edges[("qualified.py", "alpha/utils.py")]["via"] == "qualified_import"
    assert not any(src == "ambiguous.py" for src, _ in mod_edges)

    unresolved = by_kind(report, "unresolved")
    ambiguous = next(u for u in unresolved if u["path"] == "ambiguous.py" and u["target"] == "utils")
    assert ambiguous["candidates"] == ["alpha/utils.py", "beta/utils.py"]
    missing = next(u for u in unresolved if u["path"] == "a.py" and u["target"] == "missing_lib")
    assert missing["scope"] == "module" and missing["basis"] == "inferred"


def test_full_dotted_import_validation_prevents_false_edges_and_cycles(project):
    root = project.directory
    put(root, "pyproject.toml", '[project]\nname="app"\ndependencies=["thirdparty"]\n')
    put(root, "local/utils.py", "import app\n")
    put(root, "app.py", "import thirdparty.utils\n")
    put(root, "consumer.py", "import local.utils\n")
    put(root, "missing_user.py", "import unknownpkg.utils\n")
    commit(root, "feat: dotted import validation fixture")
    scan(project)

    # Confirm the saved scan itself still contains source.py's stem-only import candidate.
    raw_imports = raw_report(project, kind="import")["items"]
    assert any(r["path"] == "app.py" and r["other"] == "local/utils.py" and r["module"] == "thirdparty.utils" for r in raw_imports)

    report = analyze(project)
    edges = {(e["source"], e["target"]) for e in by_kind(report, "module_edge")}
    assert ("consumer.py", "local/utils.py") in edges
    assert ("local/utils.py", "app.py") in edges
    assert ("app.py", "local/utils.py") not in edges
    assert ("missing_user.py", "local/utils.py") not in edges
    assert report["summary"]["has_cycles"] is False
    assert not by_kind(report, "cycle")

    unresolved = by_kind(report, "unresolved")
    assert not any(u["path"] == "app.py" and u["target"] == "thirdparty.utils" for u in unresolved)
    assert any(u["path"] == "missing_user.py" and u["target"] == "unknownpkg.utils" for u in unresolved)


def test_cycle_presence_on_13_node_ring_and_13_layer_branching_graph(project):
    # 1. Real 13-node ring exceeding default MAX_CYCLE_LENGTH=12 must still report cycle presence.
    root = project.directory
    for idx in range(13):
        nxt = (idx + 1) % 13
        put(root, f"ring_{idx:02d}.py", f"import ring_{nxt:02d}\n")
    commit(root, "feat: 13-node cycle ring")
    scan(project)

    ring_report = analyze(project)
    summary = ring_report["summary"]
    assert summary["has_cycles"] is True
    assert summary["cyclic_components"] == 1
    assert summary["cyclic_nodes"] == 13
    assert summary["cycle_examples"] == 0
    assert summary["cycles_incomplete"] is True
    assert "length_limit" in summary["cycle_truncation_reasons"]
    assert all(m["in_cycle"] is True and m["layer"] == "unclassified" for m in by_kind(ring_report, "module"))

    # 2. 13-layer branching graph (2^13 paths inside one 26-node SCC) must stay bounded by DFS visit cap.
    nodes = [f"L{layer:02d}_{branch}" for layer in range(13) for branch in (0, 1)]
    edges = []
    for layer in range(13):
        nxt_layer = (layer + 1) % 13
        for b1 in (0, 1):
            for b2 in (0, 1):
                edges.append({"source": f"L{layer:02d}_{b1}", "target": f"L{nxt_layer:02d}_{b2}"})

    first = find_cycles(nodes, edges)
    second = find_cycles(nodes, edges)
    assert first == second
    assert first["has_cycles"] is True
    assert first["cyclic_components"] == 1
    assert len(first["cyclic_nodes"]) == 26
    assert first["incomplete"] is True
    assert first["visits"] <= MAX_CYCLE_VISITS
    assert "visit_limit" in first["reasons"] or "length_limit" in first["reasons"]

    # Also verify visit_limit directly on a 6-layer branching SCC (length 6 < 12) with bounded visits.
    short_nodes = [f"S{layer}_{branch}" for layer in range(6) for branch in (0, 1)]
    short_edges = [
        {"source": f"S{layer}_{b1}", "target": f"S{(layer + 1) % 6}_{b2}"}
        for layer in range(6)
        for b1 in (0, 1)
        for b2 in (0, 1)
    ]
    bounded = find_cycles(short_nodes, short_edges, max_cycles=200, max_length=12, max_visits=60)
    assert bounded["has_cycles"] is True
    assert bounded["cyclic_components"] == 1
    assert len(bounded["cyclic_nodes"]) == 12
    assert bounded["visits"] == 60
    assert bounded["incomplete"] is True
    assert "visit_limit" in bounded["reasons"]


def test_latest_commits_uses_topo_order_for_same_second_and_reversed_clocks(project):
    # Unit check: rowid/topo order wins over larger SHA, later timestamp, and derived events.
    rows = [
        {"freshness": "historical", "kind": "inverse", "path": "a.py", "commit": "a" * 40, "date": 9999},
        {"freshness": "historical", "kind": "dependency", "path": "pyproject.toml", "commit": "d" * 40, "date": 9999},
        {"freshness": "historical", "kind": "change", "action": "M", "path": "a.py", "commit": "0" * 40, "date": 100},
        {"freshness": "historical", "kind": "change", "action": "A", "path": "a.py", "commit": "f" * 40, "date": 999},
    ]
    assert _latest_commits(rows) == {"a.py": "0" * 40}

    # Integration check on a real Git repo with same-second AND reversed-clock commits.
    root = project.directory
    put(root, "pyproject.toml", '[project]\nname="clocktest"\ndependencies=[]\n')
    put(root, "b.py", "VAL = 1\n")
    put(root, "a.py", "VAL = 0\n")
    commit_at(root, "feat: seed", 1700000100)

    # Same second as seed commit.
    put(root, "b.py", "VAL = 2\n")
    put(root, "a.py", "import b\nVAL = 1\n")
    same_second_sha = commit_at(root, "feat: same second edit", 1700000100)

    # Reversed clock (earlier timestamp than both parent commits!).
    put(root, "a.py", "import b\nVAL = 2\n")
    reversed_clock_sha = commit_at(root, "fix: reversed clock edit", 1700000050)

    scan(project)
    report = analyze(project)
    modules = {m["path"]: m for m in by_kind(report, "module")}
    assert modules["a.py"]["commit"] == reversed_clock_sha
    assert modules["b.py"]["commit"] == same_second_sha

    edge = next(e for e in by_kind(report, "module_edge") if e["source"] == "a.py" and e["target"] == "b.py")
    assert edge["commit"] == reversed_clock_sha


def test_stale_missing_invalid_deterministic_and_readonly(project):
    root = project.directory
    # Empty repo before any commit — must not create SQLite database.
    empty = analyze(project)
    assert empty["state"] == "empty" and not empty["items"]
    assert not project.database.exists()

    put(root, "app.py", "import helper\n")
    put(root, "helper.py", "X = 1\n")
    commit(root, "feat: initial")

    # Unscanned repo — must not create SQLite database or run a scan.
    unscanned = analyze(project)
    assert unscanned["state"] == "unscanned" and not unscanned["items"]
    assert not project.database.exists()

    scan(project)

    def snapshot():
        return (
            project.database.read_bytes(),
            git(root, "rev-parse", "HEAD"),
            git(root, "ls-files", "--stage"),
            (root / ".git/config").read_bytes(),
        )

    before = snapshot()
    first = analyze(project)
    second = analyze(project)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    assert snapshot() == before

    with pytest.raises(ScanError):
        analyze(project, package="../escape")
    with pytest.raises(ScanError):
        analyze(project, package="missing-pkg")
    with pytest.raises(ScanError):
        analyze(project, budget=512)

    put(root, "helper.py", "X = 2\n")
    commit(root, "fix: bump helper")
    stale = analyze(project)
    assert stale["state"] == "stale" and not stale["items"]
    assert snapshot()[0] == before[0]


def test_independent_clone_and_mcp_1024_8192_budgets(project, tmp_path):
    root = project.directory
    # 3-node cycle with longer paths so full edges exceed 1024B while compact cycle fits intact.
    put(root, "services/billing/invoice.py", "import services.billing.ledger\nimport missing_dep\n")
    put(root, "services/billing/ledger.py", "import services.billing.audit\n")
    put(root, "services/billing/audit.py", "import services.billing.invoice\n")
    put(root, "entry_app.py", "import services.billing.invoice\n")
    for idx in range(6):
        put(root, f"mod_{idx}.py", f"VAL = {idx}\n")
    oid = commit(root, "feat: 3-node billing cycle fixture")
    scan(project)

    clone = tmp_path / "independent-clone"
    git(tmp_path, "clone", "-q", str(root), str(clone))
    cloned_memory = Dashboard(clone, resolve_git_project(clone), project.database)
    assert analyze(cloned_memory)["state"] == "unscanned"
    assert analyze(project)["state"] == "current"

    db_before = project.database.read_bytes()

    async def exercise():
        params = StdioServerParameters(
            command=sys.executable,
            args=server_args(root, project.database),
            cwd=tmp_path,
            env={"AGENTMEMORY_USAGE": "0"},
        )
        async with Client(params, read_timeout_seconds=20) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            assert "git_architecture" in tools
            assert tools["git_architecture"].annotations.read_only_hint is True

            # 1,024-byte budget: compact cycle must fit at items[0] with nodes, scope, commit and abbreviation flag.
            small = await client.call_tool("git_architecture", {"byte_budget": 1024})
            assert not small.is_error
            small_text = small.content[0].text
            assert len(small_text.encode("utf-8")) <= 1024
            small_payload = json.loads(small_text)
            assert small_payload == small.structured_content
            assert small_payload["items"] and small_payload["omitted"] > 0
            first_cycle = small_payload["items"][0]
            assert first_cycle["kind"] == "cycle"
            assert first_cycle["scope"] == "module"
            assert first_cycle["commit"] == oid
            assert first_cycle["nodes"] == [
                "services/billing/audit.py",
                "services/billing/invoice.py",
                "services/billing/ledger.py",
                "services/billing/audit.py",
            ]
            assert first_cycle["details_abbreviated"] is True
            assert first_cycle["edge_count"] == 3
            assert "edges" not in first_cycle
            assert small_payload.get("cycles_incomplete") or small_payload.get("summary", {}).get("cycles_incomplete")

            # 8,192-byte budget: full cycle with edges precedes unresolved, entry_point, layer, package, module_edge, module.
            full = await client.call_tool("git_architecture", {"byte_budget": 8192})
            assert not full.is_error
            full_text = full.content[0].text
            assert len(full_text.encode("utf-8")) <= 8192
            full_payload = json.loads(full_text)
            assert full_payload == full.structured_content
            kinds = [i["kind"] for i in full_payload["items"]]
            assert kinds[0] == "cycle"
            assert len(full_payload["items"][0]["edges"]) == 3
            assert not full_payload["items"][0].get("details_abbreviated")
            order = ["cycle", "unresolved", "entry_point", "layer", "package", "module_edge", "module"]
            seen_positions = [order.index(k) for k in kinds if k in order]
            assert seen_positions == sorted(seen_positions)
            assert "unresolved" in kinds and "entry_point" in kinds

            invalid = await client.call_tool("git_architecture", {"package": "../bad"})
            assert invalid.is_error

    asyncio.run(exercise())
    assert project.database.read_bytes() == db_before


def test_oversized_cycle_omitted_at_1024_without_false_negative(project, tmp_path):
    root = project.directory
    # 10-node cycle with deep realistic paths (>70 chars each, short segments <40 chars) so even
    # the abbreviated cycle cannot fit in 1,024 bytes.
    prefix = "packages/billing/domain/accounting/ledger/workflows/steps"
    for idx in range(10):
        nxt = (idx + 1) % 10
        put(root, f"{prefix}/stage_{idx:02d}/handler_{idx:02d}.py", f"import handler_{nxt:02d}\n")
    commit(root, "feat: oversized cycle")
    scan(project)
    unbudgeted = analyze(project)
    assert unbudgeted["summary"]["has_cycles"] is True
    assert unbudgeted["summary"]["cycle_examples"] == 1

    async def exercise():
        params = StdioServerParameters(
            command=sys.executable,
            args=server_args(root, project.database),
            cwd=tmp_path,
            env={"AGENTMEMORY_USAGE": "0"},
        )
        async with Client(params, read_timeout_seconds=20) as client:
            small = await client.call_tool("git_architecture", {"byte_budget": 1024})
            assert not small.is_error
            text = small.content[0].text
            assert len(text.encode("utf-8")) <= 1024
            payload = json.loads(text)
            assert not any(i["kind"] == "cycle" for i in payload["items"])
            assert payload["omitted"] > 0
            assert payload.get("has_cycles") is True
            assert payload.get("omitted_cycles", 0) >= 1
            assert payload.get("cycles_incomplete") is True
            assert "byte_budget" in payload.get("cycle_truncation_reasons", [])

    asyncio.run(exercise())


def test_pack_incremental_exactness_and_linear_serialization_at_all_budgets(monkeypatch):
    from agentmemory._mcp.context_budget import BudgetMeasurement, measurement
    from agentmemory.git_intelligence.architecture import report as arch_report

    cycle_item = {
        "kind": "cycle",
        "scope": "module",
        "package": ".",
        "nodes": ["services/billing/audit.py", "services/billing/invoice.py", "services/billing/ledger.py", "services/billing/audit.py"],
        "edges": [
            {"source": "services/billing/audit.py", "target": "services/billing/invoice.py", "module": "services.billing.invoice", "commit": "a" * 40},
            {"source": "services/billing/invoice.py", "target": "services/billing/ledger.py", "module": "services.billing.ledger", "commit": "a" * 40},
            {"source": "services/billing/ledger.py", "target": "services/billing/audit.py", "module": "services.billing.audit", "commit": "a" * 40},
        ],
        "basis": "inferred",
        "commit": "a" * 40,
        "reason": "Directed dependency cycle across 3 modules",
    }
    unresolved_item = {
        "kind": "unresolved",
        "scope": "module",
        "package": ".",
        "path": "services/billing/invoice.py",
        "target": "missing_ö_dep",
        "reason": "Unresolved import",
        "basis": "inferred",
        "commit": "a" * 40,
    }
    items = [cycle_item, unresolved_item]
    for i in range(998):
        items.append(
            {
                "kind": "module",
                "package": ".",
                "path": f"pkg/mod_{i:04d}_ç.py",
                "language": "Python",
                "layer": "unclassified",
                "layer_basis": "inferred",
                "layer_reason": "Isolated",
                "isolated": True,
                "in_cycle": False,
                "in_degree": 0,
                "out_degree": 0,
                "basis": "observed",
                "commit": "b" * 40,
            }
        )
    data = {
        "state": "current",
        "head": "a" * 40,
        "commits": 3,
        "gaps": [],
        "warning": "Untrusted repository data.",
        "scope": {"quick": False, "narrowed": False, "limit": 200, "package": None, "level": "module", "languages": ["Python"]},
        "packages": ["."],
        "summary": {
            "level": "module",
            "packages": 1,
            "modules": 998,
            "package_edges": 0,
            "module_edges": 0,
            "has_cycles": True,
            "cyclic_components": 1,
            "cyclic_nodes": 3,
            "cycles": 1,
            "cycle_examples": 1,
            "total_cycles": 1,
            "omitted_cycles": 0,
            "cycles_incomplete": False,
            "cycle_truncation_reasons": [],
            "entry_points": 0,
            "isolated_modules": 998,
            "unresolved": 1,
            "unclassified": 998,
            "layers": {"entry": 0, "intermediate": 0, "foundation": 0, "unclassified": 998},
        },
        "items": items,
    }
    exact_unbudgeted_bytes = len(json.dumps(dict(data, omitted=0), ensure_ascii=False, indent=2).encode("utf-8"))
    orig_dumps = json.dumps

    for budget in (1024, 8192, 32768):
        item_serializations = 0

        def counting_dumps(obj, *args, **kwargs):
            nonlocal item_serializations
            if isinstance(obj, dict) and "items" in obj:
                item_serializations += len(obj["items"])
            elif isinstance(obj, dict) and "kind" in obj:
                item_serializations += 1
            return orig_dumps(obj, *args, **kwargs)

        sample = BudgetMeasurement()
        token = measurement.set(sample)
        monkeypatch.setattr(arch_report.json, "dumps", counting_dumps)
        try:
            packed = arch_report.pack(data, budget)
        finally:
            monkeypatch.setattr(arch_report.json, "dumps", orig_dumps)
            measurement.reset(token)

        encoded = orig_dumps(packed, ensure_ascii=False, indent=2).encode("utf-8")
        assert len(encoded) <= budget
        assert sample.before_bytes == exact_unbudgeted_bytes
        assert packed["items"][0]["kind"] == "cycle"
        assert packed["omitted"] == len(items) - len(packed["items"])
        # Linear bound: each record is serialized at most once (plus at most a few compact-cycle checks).
        assert item_serializations <= len(items) + 5
        if budget == 1024:
            assert packed["items"][0].get("details_abbreviated") is True
            assert packed["items"][0]["nodes"] == cycle_item["nodes"]
        else:
            assert not packed["items"][0].get("details_abbreviated")
            assert packed["items"][0]["edges"] == cycle_item["edges"]
            assert packed["items"][1]["kind"] == "unresolved"
            assert len(packed["items"]) > 10


def test_cli_git_architecture_budget_option(project, tmp_path, monkeypatch):
    root = project.directory
    put(root, "pkg/a.py", "import pkg.b\n")
    put(root, "pkg/b.py", "import pkg.a\n")
    for idx in range(15):
        put(root, f"pkg/mod_{idx:02d}.py", f"VALUE = {idx}\n")
    commit(root, "feat: add cycle and modules for CLI budget test")
    scan(project)

    monkeypatch.chdir(root)
    runner = CliRunner()

    # Default (no --budget) remains unbudgeted with omitted == 0.
    unbudgeted = runner.invoke(
        app, ["git", "architecture", "--db", str(project.database), "--json"]
    )
    assert unbudgeted.exit_code == 0, unbudgeted.output
    unbudgeted_data = json.loads(unbudgeted.stdout)
    assert unbudgeted_data["omitted"] == 0

    # --budget 1024 produces valid JSON whose pretty-printed UTF-8 size fits within 1024 bytes.
    tight = runner.invoke(
        app, ["git", "architecture", "--budget", "1024", "--db", str(project.database), "--json"]
    )
    assert tight.exit_code == 0, tight.output
    tight_data = json.loads(tight.stdout)
    pretty_tight = json.dumps(tight_data, ensure_ascii=False, indent=2).encode("utf-8")
    assert len(pretty_tight) <= 1024
    assert tight_data["omitted"] > 0
    assert tight_data.get("has_cycles") is True or tight_data.get("summary", {}).get("has_cycles") is True

    # --budget 8192 produces valid JSON whose pretty-printed UTF-8 size fits within 8192 bytes.
    medium = runner.invoke(
        app, ["git", "architecture", "--budget", "8192", "--db", str(project.database), "--json"]
    )
    assert medium.exit_code == 0, medium.output
    medium_data = json.loads(medium.stdout)
    pretty_medium = json.dumps(medium_data, ensure_ascii=False, indent=2).encode("utf-8")
    assert len(pretty_medium) <= 8192
    assert len(medium_data["items"]) >= len(tight_data["items"])

    # Out-of-range budgets exit non-zero with a clear message and never create or touch SQLite files.
    untouched_db = tmp_path / "never_created.sqlite3"
    existing_bytes = project.database.read_bytes()
    for bad_budget in ("512", "65536"):
        bad = runner.invoke(
            app, ["git", "architecture", "--budget", bad_budget, "--db", str(untouched_db), "--json"]
        )
        assert bad.exit_code != 0
        assert "1024" in bad.output or "budget" in bad.output.lower()
        assert not untouched_db.exists()

        bad_existing = runner.invoke(
            app,
            ["git", "architecture", "--budget", bad_budget, "--db", str(project.database), "--json"],
        )
        assert bad_existing.exit_code != 0
        assert project.database.read_bytes() == existing_bytes


def test_python_source_reports_import_truncation_and_byte_limits():
    from agentmemory.git_intelligence.source import MAX_FACT_BYTES, analyze as analyze_source

    # 59 and 60 absolute imports: no truncation, no limitation.
    for count in (59, 60):
        src = "\n".join(f"import mod_{i:03d}" for i in range(count)) + "\n"
        facts = python_source(src)
        assert len(facts["imports"]) == count
        assert "truncated_imports" not in facts
        assert "limitation" not in facts

    # 61 and 100 absolute imports: capped at 60 with exact truncation count and limitation.
    for count in (61, 100):
        src = "\n".join(f"import mod_{i:03d}" for i in range(count)) + "\n"
        facts = python_source(src)
        assert len(facts["imports"]) == 60
        assert facts["truncated_imports"] == count - 60
        assert "truncated_relative_imports" not in facts
        assert f"{count - 60} absolute" in facts["limitation"]

    # 59, 60, 61, 100 relative imports: exact separation from absolute count.
    for count in (59, 60):
        src = "\n".join(f"from . import rel_{i:03d}" for i in range(count)) + "\n"
        facts = python_source(src)
        assert len(facts["relative_imports"]) == count
        assert "truncated_relative_imports" not in facts
        assert "limitation" not in facts

    for count in (61, 100):
        src = "\n".join(f"from . import rel_{i:03d}" for i in range(count)) + "\n"
        facts = python_source(src)
        assert len(facts["relative_imports"]) == 60
        assert facts["truncated_relative_imports"] == count - 60
        assert "truncated_imports" not in facts
        assert f"{count - 60} relative" in facts["limitation"]

    # Unicode dotted import names exceeding MAX_FACT_BYTES stay bounded and report truncation instead of failing.
    unicode_imports = (
        "\n".join(f"import öçş.ğüı.m{i:02d}." + ".".join(["öçşğüı"] * 9) for i in range(60)) + "\n"
    )
    raw = unicode_imports.encode("utf-8")
    analyzed = analyze_source("pkg/unicode_heavy.py", raw)
    assert analyzed.get("limitation", "").startswith("Import limit reached:")
    assert analyzed["truncated_imports"] > 0
    assert len(analyzed["imports"]) + analyzed["truncated_imports"] == 60
    assert len(json.dumps(analyzed)) <= MAX_FACT_BYTES + 128

    # Combined absolute + relative truncation reports both counts distinctly.
    both_src = (
        "\n".join(f"import abs_{i:03d}" for i in range(63))
        + "\n"
        + "\n".join(f"from . import rel_{i:03d}" for i in range(62))
        + "\n"
    )
    both = python_source(both_src)
    assert both["truncated_imports"] == 3
    assert both["truncated_relative_imports"] == 2
    assert "3 absolute and 2 relative" in both["limitation"]


def test_truncated_imports_surface_gaps_and_prevent_false_clean_cycle_claim(project, monkeypatch):
    root = project.directory
    # 60 padding imports sorted before pkg.zzz_cycle push the 61st cycle-closing import past the parser cap.
    padding = "\n".join(f"import ext_{i:03d}" for i in range(60))
    put(root, "pkg/__init__.py", "")
    put(root, "pkg/hub.py", padding + "\nimport pkg.zzz_cycle\n")
    put(root, "pkg/zzz_cycle.py", "import pkg.hub\n")
    commit(root, "Add module exceeding 60-import bound with hidden cycle")
    scan(project)

    report = analyze(project)
    assert report["summary"]["truncated_import_modules"] == 1
    assert report["summary"]["truncated_imports"] == 1
    assert report["summary"]["truncated_relative_imports"] == 0
    assert report["summary"]["cycles_incomplete"] is True
    assert "import_limit" in report["summary"]["cycle_truncation_reasons"]
    assert any("Import parser limit" in gap for gap in report.get("gaps", []))
    assert any("import_limit" in note for note in report.get("notes", []))

    hub = next(item for item in by_kind(report, "module") if item["path"] == "pkg/hub.py")
    assert hub["truncated_imports"] == 1
    assert "1 absolute" in hub["limitation"]
    # zzz_cycle -> hub is observed so both are connected, while __init__.py cannot be verified isolated.
    assert hub["isolated"] is False
    assert hub["isolation_status"] == "connected"
    assert hub["layer"] == "unclassified"
    zzz = next(item for item in by_kind(report, "module") if item["path"] == "pkg/zzz_cycle.py")
    assert zzz["isolated"] is False
    assert zzz["isolation_status"] == "connected"
    assert zzz["layer"] == "unclassified"
    init_mod = next(item for item in by_kind(report, "module") if item["path"] == "pkg/__init__.py")
    assert init_mod["isolated"] is False
    assert init_mod["isolation_status"] == "unknown"
    assert init_mod["observed_isolated"] is True
    assert report["summary"]["isolated_modules"] == 0
    assert report["summary"]["isolation_unknown_modules"] == 1

    # Older FORMAT = 4 snapshots are flagged stale without rewriting the database on read.
    with monkeypatch.context() as legacy:
        legacy.setattr(snapshots, "FORMAT", 4)
        scan(project)
    before = project.database.read_bytes()
    stale = analyze(project)
    assert stale["state"] == "stale"
    assert project.database.read_bytes() == before


def test_truncated_package_does_not_taint_unrelated_complete_package_and_scan_metrics(project, monkeypatch):
    root = project.directory
    # Package A: has a 61-import module (truncated) + connected/unconnected siblings.
    put(root, "apps/trunc/pyproject.toml", '[project]\nname="trunc"\n')
    padding = "\n".join(f"import ext_{i:03d}" for i in range(60))
    put(root, "apps/trunc/src/trunc/__init__.py", "")
    put(root, "apps/trunc/src/trunc/hub.py", padding + "\nimport trunc.hidden\n")
    put(root, "apps/trunc/src/trunc/hidden.py", "")
    put(root, "apps/trunc/src/trunc/a.py", "import trunc.b\n")
    put(root, "apps/trunc/src/trunc/b.py", "")

    # Package B: completely parsed, unrelated to Package A's truncation.
    put(root, "apps/clean/pyproject.toml", '[project]\nname="clean"\n')
    put(root, "apps/clean/src/clean/entry.py", "import clean.mid\n")
    put(root, "apps/clean/src/clean/mid.py", "import clean.base\n")
    put(root, "apps/clean/src/clean/base.py", "")
    put(root, "apps/clean/src/clean/solo.py", "")

    # Also add a binary file and a malformed Python file in an isolated third package to exercise scan metrics.
    put(root, "apps/broken/pyproject.toml", '[project]\nname="broken"\n')
    (root / "apps/broken/data.bin").write_bytes(b"\x00\x01\x02binary")
    put(root, "apps/broken/broken.py", "def broken(:\n")

    commit(root, "Add truncated package, clean package, binary, and malformed source")
    first_scan = scan(project)
    m1 = first_scan["metrics"]
    assert m1["partially_inspected"] == 1
    assert m1["fully_inspected"] == 11
    assert m1["inspected"] == 12
    assert m1["skipped"] == 2
    assert m1["partial_breakdown"] == {"import_limit": 1}
    assert m1["skip_breakdown"] == {"binary": 1, "malformed": 1}
    assert m1["fully_inspected"] + m1["partially_inspected"] == m1["inspected"]

    # Cache hit on blob facts after an unrelated commit must keep identical metrics.
    put(root, "apps/clean/README.md", "# Clean\n")
    commit(root, "Add README to trigger cached blob reuse")
    second_scan = scan(project)
    m2 = second_scan["metrics"]
    assert m2["partially_inspected"] == 1
    assert m2["fully_inspected"] == 12
    assert m2["inspected"] == 13
    assert m2["skipped"] == 2
    assert m2["partial_breakdown"] == {"import_limit": 1}
    assert m2["skip_breakdown"] == {"binary": 1, "malformed": 1}

    # Package A: truncated imports withhold layers, entry points, and verified isolation.
    trunc_report = analyze(project, package="apps/trunc")
    trunc_mods = {item["path"]: item for item in by_kind(trunc_report, "module")}
    assert trunc_mods["apps/trunc/src/trunc/hub.py"]["isolation_status"] == "unknown"
    assert trunc_mods["apps/trunc/src/trunc/hidden.py"]["isolation_status"] == "unknown"
    assert trunc_mods["apps/trunc/src/trunc/a.py"]["isolation_status"] == "connected"
    assert trunc_mods["apps/trunc/src/trunc/a.py"]["layer"] == "unclassified"
    assert trunc_mods["apps/trunc/src/trunc/b.py"]["layer"] == "unclassified"
    assert trunc_report["summary"]["isolated_modules"] == 0
    assert trunc_report["summary"]["isolation_unknown_modules"] == 3
    assert not [e for e in by_kind(trunc_report, "entry_point") if e["via"] == "graph"]

    # Package B: complete coverage preserves verified isolation, entry/mid/foundation layers, and graph entry point.
    clean_report = analyze(project, package="apps/clean")
    clean_mods = {item["path"]: item for item in by_kind(clean_report, "module")}
    assert clean_mods["apps/clean/src/clean/entry.py"]["layer"] == "entry"
    assert clean_mods["apps/clean/src/clean/mid.py"]["layer"] == "intermediate"
    assert clean_mods["apps/clean/src/clean/base.py"]["layer"] == "foundation"
    assert clean_mods["apps/clean/src/clean/solo.py"]["isolated"] is True
    assert clean_mods["apps/clean/src/clean/solo.py"]["isolation_status"] == "isolated"
    assert clean_report["summary"]["isolated_modules"] == 1
    assert clean_report["summary"]["isolation_unknown_modules"] == 0
    assert clean_report["summary"]["cycles_incomplete"] is False
    assert any(
        e["path"] == "apps/clean/src/clean/entry.py" and e["via"] == "graph"
        for e in by_kind(clean_report, "entry_point")
    )

    # CLI JSON matches shared service report for both packages.
    monkeypatch.chdir(root)
    cli_trunc = CliRunner().invoke(
        app, ["git", "architecture", "--package", "apps/trunc", "--db", str(project.database), "--json"]
    )
    assert cli_trunc.exit_code == 0, cli_trunc.output
    assert json.loads(cli_trunc.stdout) == trunc_report


def test_python_source_accepts_long_dotted_imports_and_tracks_rejected_imports():
    # 95, 96, 97, and 113-character dotted absolute imports are accepted via per-component validation.
    mod_95 = "pkg." + ".".join(f"comp{i:02d}" for i in range(13))  # 94 chars -> pad cleanly
    mod_95 = "pkg.aaaa." + ".".join(f"comp{i:02d}" for i in range(12)) + ".ab"
    assert len(mod_95) == 95
    mod_96 = mod_95 + "c"
    assert len(mod_96) == 96
    mod_97 = mod_95 + "cd"
    assert len(mod_97) == 97
    mod_113 = "pkg." + ".".join(f"component{i}" for i in range(10))
    assert len(mod_113) == 113
    unicode_long = "öçş.ğüı." + ".".join(f"modül{i:02d}" for i in range(14))
    assert len(unicode_long) > 96

    src = "\n".join(
        [
            f"import {mod_95}",
            f"import {mod_96}",
            f"import {mod_97}",
            f"import {mod_113}",
            f"import {unicode_long}",
            f"from .{mod_113} import helper",
            f"from .{unicode_long} import yardımcı",
        ]
    )
    facts = python_source(src)
    assert facts["imports"] == sorted([mod_95, mod_96, mod_97, mod_113, unicode_long])
    assert {r["module"] for r in facts["relative_imports"]} == {mod_113, unicode_long}
    assert "rejected_imports" not in facts
    assert "rejected_relative_imports" not in facts
    assert "limitation" not in facts

    # Sensitive and over-bound identifiers are rejected without ever storing or revealing their names.
    # 34-char ghp_ token is < 40 chars so it specifically verifies reject_secrets() runs per component.
    secret_tok = "ghp_1234567890abcdef1234567890abcdef"
    long_pat = "github_pat_" + "a" * 42
    too_deep = ".".join(f"p{i}" for i in range(35))
    too_long_part = "a" * 45
    rejected_src = "\n".join(
        [
            "import pkg.safe_mod",
            f"import pkg.{secret_tok}",
            f"import pkg.{long_pat}",
            f"import {too_deep}",
            f"from . import {too_long_part}",
            f"from .{secret_tok} import item",
        ]
    )
    rej = python_source(rejected_src)
    assert rej["imports"] == ["pkg.safe_mod"]
    assert "relative_imports" not in rej
    assert rej["rejected_imports"] == 3
    assert rej["rejected_relative_imports"] == 2
    assert "3 absolute and 2 relative" in rej["limitation"]
    serialized = json.dumps(rej)
    for forbidden in (secret_tok, long_pat, too_deep, too_long_part):
        assert forbidden not in serialized

    # Mixed accepted, truncated, and rejected imports report both counts distinctly without leaking names.
    mixed_src = (
        "\n".join(f"import ext_{i:03d}" for i in range(62))
        + f"\nimport pkg.{secret_tok}\n"
        + f"from . import {too_long_part}\n"
    )
    mixed = python_source(mixed_src)
    assert len(mixed["imports"]) == 60
    assert mixed["truncated_imports"] == 2
    assert mixed["rejected_imports"] == 1
    assert mixed["rejected_relative_imports"] == 1
    assert "limit" in mixed["limitation"] and "unsupported or rejected" in mixed["limitation"]
    assert secret_tok not in json.dumps(mixed)
    assert too_long_part not in json.dumps(mixed)


def test_long_dotted_import_cycle_and_rejected_import_incomplete_coverage(project, monkeypatch):
    root = project.directory
    parts = [f"component{i}" for i in range(10)]
    dotted = "pkg." + ".".join(parts)
    assert len(dotted) == 113

    put(root, "pkg/__init__.py", "")
    for depth in range(1, len(parts)):
        put(root, "pkg/" + "/".join(parts[:depth]) + "/__init__.py", "")
    deep_file = "pkg/" + "/".join(parts) + ".py"
    put(root, "pkg/hub.py", f"import {dotted}\n")
    put(root, deep_file, "import pkg.hub\n")
    commit(root, "Add 113-char dotted import cycle")
    scan(project)

    report = analyze(project)
    assert report["summary"]["module_edges"] == 2
    assert report["summary"]["has_cycles"] is True
    assert report["summary"]["cycles_incomplete"] is False
    assert report["summary"]["unresolved"] == 0
    assert report.get("gaps", []) == []

    # Legacy FORMAT = 5 snapshot is flagged stale under FORMAT = 6 without mutating the DB on read.
    with monkeypatch.context() as legacy:
        legacy.setattr(snapshots, "FORMAT", 5)
        scan(project)
    before = project.database.read_bytes()
    stale = analyze(project)
    assert stale["state"] == "stale"
    assert project.database.read_bytes() == before

    # Rejected sensitive import hides an edge and propagates incomplete coverage without leaking the token.
    secret_mod = "ghp_1234567890abcdef1234567890abcdef1234"
    put(root, "pkg/hub.py", f"import pkg.{secret_mod}\n")
    put(root, "pkg/solo.py", "")
    put(root, deep_file, "import pkg.hub\n")
    commit(root, "Replace cycle edge with rejected sensitive identifier")
    scan(project)

    inc = analyze(project)
    assert inc["summary"]["has_cycles"] is False
    assert inc["summary"]["cycles_incomplete"] is True
    assert "rejected_import" in inc["summary"]["cycle_truncation_reasons"]
    assert inc["summary"]["rejected_import_modules"] == 1
    assert inc["summary"]["rejected_imports"] == 1
    assert any("Unsupported or rejected Python imports" in gap for gap in inc.get("gaps", []))
    mods = {item["path"]: item for item in by_kind(inc, "module")}
    assert mods["pkg/hub.py"]["rejected_imports"] == 1
    assert mods["pkg/hub.py"]["layer"] == "unclassified"
    assert mods["pkg/solo.py"]["isolated"] is False
    assert mods["pkg/solo.py"]["isolation_status"] == "unknown"
    assert mods["pkg/solo.py"]["observed_isolated"] is True
    assert secret_mod not in json.dumps(inc)
    # Verify the rejected secret token was never written to SQLite either.
    assert secret_mod.encode("utf-8") not in project.database.read_bytes()


def test_cached_snapshot_coverage_semantics_across_cold_warm_delta_and_legacy(project, monkeypatch):
    import sqlite3
    from agentmemory.git_intelligence import service as git_service

    root = project.directory
    padding = "\n".join(f"import ext_{i:03d}" for i in range(60))
    secret_mod = "ghp_1234567890abcdef1234567890abcdef1234"
    put(root, "pkg/__init__.py", "")
    put(root, "pkg/truncated.py", padding + "\nimport pkg.other\n")
    put(root, "pkg/rejected.py", f"import pkg.{secret_mod}\n")
    put(root, "pkg/other.py", "value = 1\n")
    put(root, "pkg/broken.py", "def bad(:\n")
    (root / "pkg/blob.bin").write_bytes(b"\x00\x01\x02")
    commit(root, "Seed mixed inspection coverage fixture")

    # 1. Cold scan records identical execution metrics and persistent snapshot coverage.
    cold = scan(project)
    assert cold["cached"] is False
    expected_cov = {
        "inspected": 4,
        "fully_inspected": 2,
        "partially_inspected": 2,
        "skipped": 2,
        "skip_breakdown": {"binary": 1, "malformed": 1},
        "partial_breakdown": {"import_limit": 1, "rejected_import": 1},
    }
    assert cold["coverage"] == expected_cov
    assert cold["metrics"]["inspected"] == 4
    assert cold["metrics"]["partially_inspected"] == 2
    assert cold["metrics"]["partial_breakdown"] == {"import_limit": 1, "rejected_import": 1}

    # 2. Identical HEAD warm scan keeps zero newly inspected execution metrics while exposing saved coverage.
    warm = scan(project)
    assert warm["cached"] is True
    assert warm["metrics"]["inspected"] == 0
    assert warm["metrics"]["partially_inspected"] == 0
    assert warm["metrics"]["skipped"] == 0
    assert warm["metrics"]["partial_breakdown"] == {}
    assert warm["metrics"]["new_commits"] == 0
    assert warm["coverage"] == expected_cov

    # 3. service.status() and CLI git status expose the same persistent coverage.
    st = git_service.status(project)
    assert st["coverage"] == expected_cov
    monkeypatch.chdir(root)
    cli_st = CliRunner().invoke(app, ["git", "status", "--db", str(project.database), "--json"])
    assert cli_st.exit_code == 0, cli_st.output
    assert json.loads(cli_st.stdout)["coverage"] == expected_cov

    # 4. Delta scan reusing cached blob facts updates persistent coverage accurately.
    put(root, "pkg/extra.py", "x = 2\n")
    commit(root, "Add extra module for delta scan")
    delta = scan(project)
    assert delta["cached"] is False
    assert delta["coverage"] == {
        **expected_cov,
        "inspected": 5,
        "fully_inspected": 3,
    }
    assert scan(project)["coverage"] == delta["coverage"]

    # 5. Legacy snapshot missing explicit 'coverage' key synthesizes it cleanly from stored 'metrics'.
    with sqlite3.connect(project.database) as db:
        rows = db.execute("SELECT project, checkout, info FROM git_scan").fetchall()
        for proj_id, slot, raw_info in rows:
            info = json.loads(raw_info)
            info.pop("coverage", None)
            db.execute(
                "UPDATE git_scan SET info=? WHERE project=? AND checkout=?",
                (json.dumps(info), proj_id, slot),
            )
        db.commit()

    legacy_status = git_service.status(project)
    assert legacy_status["coverage"] == delta["coverage"]
    legacy_warm = scan(project)
    assert legacy_warm["cached"] is True
    assert legacy_warm["metrics"]["inspected"] == 0
    assert legacy_warm["coverage"] == delta["coverage"]


def test_js_ts_static_relative_imports_cycles_layers_and_boundaries(project, monkeypatch):
    from agentmemory.git_intelligence import snapshots

    root = project.directory
    put(root, "package.json", '{"name":"root","workspaces":["apps/*"]}')
    put(root, "apps/web/package.json", '{"name":"web","main":"src/app.tsx","dependencies":{"react":"^19.0.0"}}')
    # Entry -> intermediate -> foundation, plus re-export, static require, index.ts, .js->.ts mapping,
    # external bare imports (must NOT match local react.ts!), comments/templates/dynamic calls (ignored),
    # and a missing relative import.
    put(
        root,
        "apps/web/src/app.tsx",
        "\n".join(
            [
                "// import ghost from './react'",
                "/* const x = require('./missing_comment'); */",
                "const tpl = `import fake from './react'`;",
                "import React from 'react';",
                "import { ui } from '@org/ui';",
                "import { renderPage } from './pages';",
                "import type { Config } from './config.js';",
                "import './missing';",
                "const dyn = import(dynamicName);",
                "const dynReq = require(dynamicPath);",
                "const custom = helper.require('./react');",
                "export { renderPage } from './pages';",
            ]
        )
        + "\n",
    )
    put(root, "apps/web/src/pages/index.ts", "export { Button } from '../components/button';\n")
    put(root, "apps/web/src/components/button.jsx", "const fmt = require('../utils/format');\nexport const Button = () => fmt();\n")
    put(root, "apps/web/src/utils/format.js", "export const format = (x) => String(x);\n")
    put(root, "apps/web/src/config.ts", "export type Config = { env: string };\n")
    # Local file named react.ts must NOT be matched by bare external `import React from 'react'`.
    put(root, "apps/web/src/react.ts", "export const localOnly = true;\n")
    commit(root, "Add JS/TS layered modules and relative imports")
    scan(project)

    report = analyze(project)
    edges = {(e["source"], e["target"]): e for e in by_kind(report, "module_edge")}
    assert ("apps/web/src/app.tsx", "apps/web/src/pages/index.ts") in edges
    assert ("apps/web/src/app.tsx", "apps/web/src/config.ts") in edges
    assert ("apps/web/src/pages/index.ts", "apps/web/src/components/button.jsx") in edges
    assert ("apps/web/src/components/button.jsx", "apps/web/src/utils/format.js") in edges
    # Bare external `react` and commented/template/obj.require calls must never create edges to react.ts.
    assert ("apps/web/src/app.tsx", "apps/web/src/react.ts") not in edges
    assert all(e["basis"] == "inferred" for e in edges.values())

    unresolved = [u for u in by_kind(report, "unresolved") if u["scope"] == "module"]
    assert [(u["path"], u["target"]) for u in unresolved] == [("apps/web/src/app.tsx", "./missing")]

    mods = {m["path"]: m for m in by_kind(report, "module")}
    assert mods["apps/web/src/app.tsx"]["layer"] == "entry"
    assert mods["apps/web/src/pages/index.ts"]["layer"] == "intermediate"
    assert mods["apps/web/src/components/button.jsx"]["layer"] == "intermediate"
    assert mods["apps/web/src/utils/format.js"]["layer"] == "foundation"
    assert mods["apps/web/src/config.ts"]["layer"] == "foundation"
    assert mods["apps/web/src/react.ts"]["layer"] == "unclassified"
    assert mods["apps/web/src/react.ts"]["isolated"] is True

    # Module-level JS/TS cycle (a.ts -> b.ts -> a.ts).
    put(root, "apps/web/src/a.ts", "import { b } from './b';\nexport const a = () => b;\n")
    put(root, "apps/web/src/b.ts", "export { a } from './a';\nexport const b = 1;\n")
    commit(root, "Add JS/TS module cycle")
    scan(project)

    cyclic = analyze(project)
    assert cyclic["summary"]["has_cycles"] is True
    mod_cycles = [c for c in by_kind(cyclic, "cycle") if c["scope"] == "module"]
    assert any(set(c["nodes"]) == {"apps/web/src/a.ts", "apps/web/src/b.ts"} for c in mod_cycles)
    cyclic_mods = {m["path"]: m for m in by_kind(cyclic, "module")}
    assert cyclic_mods["apps/web/src/a.ts"]["layer"] == "unclassified"
    assert cyclic_mods["apps/web/src/b.ts"]["layer"] == "unclassified"

    # Legacy FORMAT = 7 snapshot is flagged stale under FORMAT = 8 without mutating the DB.
    with monkeypatch.context() as legacy:
        legacy.setattr(snapshots, "FORMAT", 7)
        scan(project)
    before = project.database.read_bytes()
    assert analyze(project)["state"] == "stale"
    assert project.database.read_bytes() == before

    # Oversized JS/TS file degrades safely with limitation and does not crash scan or architecture.
    put(root, "apps/web/src/huge.ts", "export const x = 1;\n" * 16000)
    commit(root, "Add oversized TS file")
    scan(project)
    oversized = analyze(project)
    assert oversized["state"] == "partial"
    assert oversized["summary"]["cycles_incomplete"] is True or any(
        m["path"] == "apps/web/src/huge.ts" and m["isolation_status"] == "unknown"
        for m in by_kind(oversized, "module")
    )


def test_architecture_compare_diff_and_budget_prioritization(project, monkeypatch):
    import asyncio
    from agentmemory.git_intelligence.architecture.diff import compare_architecture
    from agentmemory.mcp_server import build_server

    root = project.directory
    put(root, "pkg/__init__.py", "")
    put(root, "pkg/a.py", "import pkg.b\n")
    put(root, "pkg/b.py", "value = 1\n")
    commit(root, "Initial acyclic architecture")
    scan(project)

    # Single scan has no previous baseline yet.
    no_base = compare_architecture(project)
    assert no_base["state"] == "no_baseline"
    assert no_base["items"] == []

    # Second commit introduces a cycle (b -> a), a new module c, and an unresolved import.
    put(root, "pkg/b.py", "import pkg.a\nimport pkg.missing_dep\n")
    put(root, "pkg/c.py", "import pkg.a\n")
    commit(root, "Introduce cycle and unresolved import")
    scan(project)

    before_db = project.database.read_bytes()
    diff1 = compare_architecture(project)
    assert project.database.read_bytes() == before_db  # Strictly read-only
    assert diff1["state"] == "available"
    assert diff1["summary"]["previous_has_cycles"] is False
    assert diff1["summary"]["current_has_cycles"] is True
    assert diff1["summary"]["cycles_introduced"] == 1
    assert diff1["summary"]["cycles_resolved"] == 0
    assert diff1["summary"]["unresolved_added"] == 1
    assert diff1["summary"]["modules_added"] == 1
    assert diff1["items"][0]["kind"] == "cycle_introduced"
    assert set(diff1["items"][0]["nodes"]) == {"pkg/a.py", "pkg/b.py"}
    kinds = {item["kind"] for item in diff1["items"]}
    assert {"cycle_introduced", "unresolved_added", "module_edge_added", "layer_changed", "module_added"} <= kinds

    # CLI git architecture --compare --json matches service output.
    monkeypatch.chdir(root)
    cli_res = CliRunner().invoke(app, ["git", "architecture", "--compare", "--db", str(project.database), "--json"])
    assert cli_res.exit_code == 0, cli_res.output
    assert json.loads(cli_res.stdout)["summary"]["cycles_introduced"] == 1

    # Tight 1,024-byte MCP response strictly obeys UTF-8 byte budget and prioritizes cycle_introduced.
    server = build_server(root, project.database, diagnostic=True)

    async def call_diff():
        return await server.call_tool("git_architecture_diff", {"byte_budget": 1024})

    mcp_res = asyncio.run(call_diff())
    assert not mcp_res.is_error
    wire_text = "".join(b.text for b in mcp_res.content if b.type == "text")
    assert len(wire_text.encode("utf-8")) <= 1024
    parsed = json.loads(wire_text)
    assert parsed["summary"]["current_has_cycles"] is True
    if parsed["items"]:
        assert parsed["items"][0]["kind"] == "cycle_introduced"
    else:
        assert parsed.get("cycles_incomplete") is True

    # Third commit resolves the cycle.
    put(root, "pkg/b.py", "value = 2\n")
    commit(root, "Resolve cycle and unresolved import")
    scan(project)

    diff2 = compare_architecture(project)
    assert diff2["summary"]["previous_has_cycles"] is True
    assert diff2["summary"]["current_has_cycles"] is False
    assert diff2["summary"]["cycles_resolved"] == 1
    assert any(item["kind"] == "cycle_resolved" for item in diff2["items"])

    # Scanning with different scope resets baseline instead of guessing.
    scan(project, limit=50)
    assert compare_architecture(project)["state"] == "no_baseline"
