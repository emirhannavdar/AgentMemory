import json

import pytest
from test_git_discovery import commit, project as project
from typer.testing import CliRunner

from agentmemory.cli import app
from agentmemory.git_intelligence.service import report, scan
from agentmemory.git_intelligence.summary import summary
from agentmemory.git_intelligence.workspaces.graph import inventory


def put(root, path, text):
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf8")


def test_mixed_workspace_and_cycles(project, monkeypatch):
    root = project.directory
    put(root, "package.json", '{"name":"web","workspaces":{"packages":["apps/*"]}}')
    put(root, "apps/client/package.json", '{"name":"client","devDependencies":{"@ui/lib":"workspace:*"}}')
    put(root, "apps/lib/package.json", '{"name":"@ui/lib","peerDependencies":{"client":"*"}}')
    put(root, "pyproject.toml", """[project]
name="server"
dependencies=["API_lib>=1"]
[tool.uv.workspace]
members=["libs/**"]
exclude=["libs/ignore"]
[tool.uv.sources]
api-lib={workspace=true}
""")
    put(root, "libs/api/pyproject.toml", '[project]\nname="api.lib"')
    put(root, "libs/ignore/pyproject.toml", '[project]\nname="api-lib"')
    for folder in ("libs/api", "libs/ignore"):
        put(root, folder+"/common.py", "pass")
        put(root, folder+"/test_common.py", "import common")
    commit(root, "Mixed")
    scan(project)
    result = inventory(report(project))
    assert len(result["packages"]) == 6
    assert len(result["dependencies"]) == 3
    assert inventory(report(project), ".")["dependencies"][0]["target"] == "libs/api"
    rows = report(project, package="libs/api", kind="import")["items"]
    assert len(rows) == 1 and rows[0]["other"] == "libs/api/common.py"
    assert summary(project, budget=4096)["workspace_count"] == 2
    monkeypatch.chdir(root)
    for args in (["packages"], ["dependencies","--package","apps/client"], ["findings","--package","apps/client"]):
        response = CliRunner().invoke(app, ["git", *args, "--json","--db",str(project.database)])
        assert response.exit_code == 0, response.output
        assert "apps/client" in response.stdout
    assert "apps/lib" in json.dumps(inventory(report(project), "apps/client")["dependents"])


def test_pnpm_quick_scan_and_unsafe_yaml(project):
    root = project.directory
    put(root, "pnpm-workspace.yaml", 'packages: ["apps/[ab]?", "!apps/ac"]')
    put(root, "package.json", '{"name":"root","optionalDependencies":{"lib":"workspace:*"}}')
    for name in ("ab","ac"):
        put(root, f"apps/{name}/package.json", '{"name":"lib"}')
    commit(root, "pnpm")
    scan(project, quick=True)
    assert inventory(report(project))["dependencies"][0]["target"] == "apps/ab"
    put(root, "pnpm-workspace.yaml", 'packages: ["apps/*"]')
    commit(root, "Ambiguous")
    scan(project)
    data = inventory(report(project))
    assert not data["dependencies"] and data["unresolved"]
    put(root, "pnpm-workspace.yaml", "packages: &a [*a]")
    commit(root, "Unsafe")
    assert scan(project)["state"] == "partial"
    assert not inventory(report(project))["dependencies"]


@pytest.mark.parametrize("count", [0, 1, 9, 10, 100])
def test_summary_baseline_is_exact_full_report(count, monkeypatch):
    import copy

    from agentmemory._mcp.context_budget import BudgetMeasurement, measurement

    rows = [
        {
            "kind": "import",
            "path": f"café_{index}.py",
            "other": "日本語 — ç",
            "sha256": "x" * 64,
            "head_sha256": "y" * 64,
            "id": index,
            "previous": f"old_{index}.py" if index % 3 == 0 else f"café_{index}.py",
            "rule": "r",
            "parents": [],
            "old": 1,
            "new": 2,
        }
        for index in range(count)
    ]
    monkeypatch.setattr(
        "agentmemory.git_intelligence.summary.report",
        lambda *args, **kwargs: {
            "head": "abc",
            "state": "ready",
            "message": "m",
            "commits": 1,
            "gaps": [],
            "config": {},
            "items": copy.deepcopy(rows),
        },
    )
    sample = BudgetMeasurement()
    token = measurement.set(sample)
    try:
        result = summary(object(), budget=10_000_000, kind="import")
    finally:
        measurement.reset(token)

    # Nothing is omitted at this budget, so the baseline must equal the
    # exact serialized report that is sent: stripped records, array
    # indentation and separators, and omitted=0 across digit boundaries.
    assert result["omitted"] == 0 and len(result["items"]) == count
    assert all("sha256" not in item for item in result["items"])
    sent = len(json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8"))
    assert sample.before_bytes == sent


def test_summary_baseline_ignores_budget_and_lineage_truncation(monkeypatch):
    import copy

    from agentmemory._mcp.context_budget import BudgetMeasurement, measurement

    lineage = [
        {"path": f"renamed_{index}.py", "previous": f"old_{index}.py", "commit": "a" * 40}
        for index in range(18)
    ]
    rows = [
        {
            "kind": "import",
            "path": f"café_{index}.py",
            "other": "日本語 — ç",
            "sha256": "x" * 64,
            "previous": f"café_{index}.py",
        }
        for index in range(3)
    ]

    def fake_report(*args, **kwargs):
        return {
            "head": "abc",
            "state": "ready",
            "message": "m",
            "commits": 1,
            "gaps": [],
            "complete": True,
            "lineage": copy.deepcopy(lineage),
            "stop": "root",
            "config": {},
            "items": copy.deepcopy(rows),
        }

    monkeypatch.setattr("agentmemory.git_intelligence.summary.report", fake_report)
    baselines = []
    results = []
    for budget in (1024, 8192):
        sample = BudgetMeasurement()
        token = measurement.set(sample)
        try:
            result = summary(object(), budget=budget, file="renamed_17.py", kind="import")
        finally:
            measurement.reset(token)
        baselines.append(sample.before_bytes)
        results.append(result)

    # Varying only the budget must not move the baseline: it is measured
    # from the original complete lineage before truncation, even though
    # the small-budget response drops hops and flips complete/stop.
    assert baselines[0] == baselines[1]
    small, large = results
    assert small["complete"] is False and small["stop"] == "byte budget"
    assert len(small["lineage"]) < len(lineage)
    assert large["complete"] is True and large["lineage"] == lineage
    assert large["omitted"] == 0
    sent = len(json.dumps(large, ensure_ascii=False, indent=2).encode("utf-8"))
    assert baselines[1] == sent


def test_summary_exact_byte_budget_boundaries_and_digit_transitions(monkeypatch):
    import copy

    def make_rows(count, *, multibyte=False):
        return [
            {
                "kind": "import",
                "path": f"mod_çğışöü_{i:04d}.py" if multibyte else f"mod_{i:04d}.py",
                "other": "日本語 🚀" if multibyte else "target.py",
                "sha256": "x" * 64,
                "previous": f"mod_çğışöü_{i:04d}.py" if multibyte else f"mod_{i:04d}.py",
            }
            for i in range(count)
        ]

    def run_with(rows, budget):
        monkeypatch.setattr(
            "agentmemory.git_intelligence.summary.report",
            lambda *args, **kwargs: {
                "head": "abc",
                "state": "ready",
                "message": "m",
                "commits": 1,
                "gaps": [],
                "config": {},
                "items": copy.deepcopy(rows),
            },
        )
        return summary(object(), budget=budget, kind="import")

    # Exact full-fit, -1 byte, and +1 byte across 9/10, 99/100, and multibyte Unicode payloads.
    for count, multibyte in ((10, False), (10, True), (100, False)):
        rows = make_rows(count, multibyte=multibyte)
        full = run_with(rows, budget=10_000_000)
        assert full["omitted"] == 0 and len(full["items"]) == count
        exact_bytes = len(json.dumps(full, ensure_ascii=False, indent=2).encode("utf-8"))

        exact = run_with(rows, budget=exact_bytes)
        assert exact["omitted"] == 0 and len(exact["items"]) == count
        assert len(json.dumps(exact, ensure_ascii=False, indent=2).encode("utf-8")) == exact_bytes

        one_over = run_with(rows, budget=exact_bytes + 1)
        assert one_over["omitted"] == 0 and len(one_over["items"]) == count

        one_under = run_with(rows, budget=exact_bytes - 1)
        assert one_under["omitted"] == 1 and len(one_under["items"]) == count - 1
        assert len(json.dumps(one_under, ensure_ascii=False, indent=2).encode("utf-8")) <= exact_bytes - 1

    # Small trailing item still fits even when an earlier large item is skipped and remaining < 150 bytes.
    mixed = [
        {"kind": "manifest", "path": "pyproject.toml", "title": "A" * 400, "previous": "pyproject.toml"},
        {"kind": "fix", "path": "a.py", "previous": "a.py"},
    ]
    just_small = run_with([mixed[1]], budget=10_000_000)
    tight_budget = len(json.dumps(just_small, ensure_ascii=False, indent=2).encode("utf-8"))
    packed_mixed = run_with(mixed, budget=tight_budget)
    assert [item["path"] for item in packed_mixed["items"]] == ["a.py"]
    assert packed_mixed["omitted"] == 1
    assert len(json.dumps(packed_mixed, ensure_ascii=False, indent=2).encode("utf-8")) <= tight_budget

    # 1,000-row and 10,000-row determinism & O(N) packing across 999->1000 omitted boundary.
    for count in (1000, 10000):
        rows = make_rows(count, multibyte=True)
        first = run_with(rows, budget=4096)
        second = run_with(rows, budget=4096)
        assert first == second
        encoded = json.dumps(first, ensure_ascii=False, indent=2).encode("utf-8")
        assert len(encoded) <= 4096
        assert first["omitted"] == count - len(first["items"])
        assert len(first["items"]) > 0


def test_summary_lineage_exact_byte_budget_packing(monkeypatch):
    import copy

    from agentmemory._mcp.context_budget import BudgetMeasurement, measurement

    def make_lineage(count, *, unicode_paths=False):
        return [
            {
                "previous_path": f"old_çğış/v{i}.py" if unicode_paths else f"src/old_{i:02d}.py",
                "path": f"new_日本語/v{i + 1}.py" if unicode_paths else f"src/new_{i:02d}.py",
                "commit": f"{i:040x}",
            }
            for i in range(count)
        ]

    def run_case(lineage, rows, budget, *, complete=True, stop="creation"):
        monkeypatch.setattr(
            "agentmemory.git_intelligence.summary.report",
            lambda *args, **kwargs: {
                "head": "a" * 40,
                "state": "current",
                "message": "m",
                "commits": 10,
                "gaps": [],
                "complete": complete,
                "lineage": copy.deepcopy(lineage),
                "stop": stop,
                "config": {"quick": False},
                "items": copy.deepcopy(rows),
            },
        )
        sample = BudgetMeasurement()
        token = measurement.set(sample)
        try:
            res = summary(object(), budget=budget, file="src/new_07.py")
        finally:
            measurement.reset(token)
        return res, sample.before_bytes

    # Case A: 8 lineage entries, 0 findings — exact budget, -1, +1.
    lin8 = make_lineage(8)
    full_a, base_a = run_case(lin8, [], 100_000)
    size_a = len(json.dumps(full_a, ensure_ascii=False, indent=2).encode("utf-8"))
    assert base_a == size_a and full_a["complete"] is True and len(full_a["lineage"]) == 8

    exact_a, base_exact_a = run_case(lin8, [], size_a)
    assert len(exact_a["lineage"]) == 8 and exact_a["complete"] is True and exact_a["stop"] == "creation"
    assert len(json.dumps(exact_a, ensure_ascii=False, indent=2).encode("utf-8")) == size_a
    assert base_exact_a == base_a

    plus1_a, _ = run_case(lin8, [], size_a + 1)
    assert len(plus1_a["lineage"]) == 8 and plus1_a["complete"] is True

    minus1_a, base_minus1_a = run_case(lin8, [], size_a - 1)
    assert len(minus1_a["lineage"]) < 8 and minus1_a["complete"] is False and minus1_a["stop"] == "byte budget"
    assert len(json.dumps(minus1_a, ensure_ascii=False, indent=2).encode("utf-8")) <= size_a - 1
    assert base_minus1_a == base_a

    # Case B: 8 lineage entries + 1 module finding — exact budget, -1, +1.
    mod_row = [{"kind": "module", "path": "src/new_07.py", "title": "new_07.py", "previous": "src/new_07.py"}]
    full_b, base_b = run_case(lin8, mod_row, 100_000)
    size_b = len(json.dumps(full_b, ensure_ascii=False, indent=2).encode("utf-8"))
    assert base_b == size_b and len(full_b["lineage"]) == 8 and len(full_b["items"]) == 1

    exact_b, base_exact_b = run_case(lin8, mod_row, size_b)
    assert len(exact_b["lineage"]) == 8 and len(exact_b["items"]) == 1
    assert exact_b["complete"] is True and exact_b["omitted"] == 0
    assert len(json.dumps(exact_b, ensure_ascii=False, indent=2).encode("utf-8")) == size_b
    assert base_exact_b == base_b

    plus1_b, _ = run_case(lin8, mod_row, size_b + 1)
    assert len(plus1_b["lineage"]) == 8 and len(plus1_b["items"]) == 1 and plus1_b["omitted"] == 0

    minus1_b, base_minus1_b = run_case(lin8, mod_row, size_b - 1)
    assert len(minus1_b["lineage"]) == 8 and minus1_b["complete"] is True and minus1_b["omitted"] == 1
    assert len(json.dumps(minus1_b, ensure_ascii=False, indent=2).encode("utf-8")) <= size_b - 1
    assert base_minus1_b == base_b

    # Unicode rename paths, 100 rename hops, empty lineage, and incomplete original lineage.
    lin_uni = make_lineage(6, unicode_paths=True)
    full_uni, base_uni = run_case(lin_uni, mod_row, 100_000)
    size_uni = len(json.dumps(full_uni, ensure_ascii=False, indent=2).encode("utf-8"))
    exact_uni, _ = run_case(lin_uni, mod_row, size_uni)
    assert exact_uni["lineage"] == lin_uni and exact_uni["omitted"] == 0 and base_uni == size_uni

    lin100 = make_lineage(100)
    packed100, base100 = run_case(lin100, mod_row, 4096)
    assert 0 < len(packed100["lineage"]) < 100
    assert packed100["complete"] is False and packed100["stop"] == "byte budget"
    assert len(json.dumps(packed100, ensure_ascii=False, indent=2).encode("utf-8")) <= 4096
    assert base100 > 4096

    empty_res, empty_base = run_case([], mod_row, 2048)
    assert empty_res["lineage"] == [] and empty_res["complete"] is True and empty_res["omitted"] == 0
    assert empty_base == len(json.dumps(empty_res, ensure_ascii=False, indent=2).encode("utf-8"))

    inc_res, _ = run_case(lin8, [], 100_000, complete=False, stop="history limit")
    assert inc_res["complete"] is False and inc_res["stop"] == "history limit" and len(inc_res["lineage"]) == 8


def test_summary_gaps_preserved_when_full_report_fits_and_compacted_only_when_needed(monkeypatch):
    import copy

    from agentmemory._mcp.context_budget import BudgetMeasurement, measurement

    gaps_13 = [f"Import limit reached: omitted {i + 1} absolute Python imports." for i in range(13)]
    unicode_gaps = [f"Kapsam sınırı {i + 1}: Türkçe öçşğüı 日本語 🚀" for i in range(10)]

    def run_case(gaps, rows, budget, *, file="", lineage=None):
        def fake_report(*args, **kwargs):
            payload = {
                "head": "a" * 40,
                "state": "partial",
                "message": "m",
                "commits": 10,
                "gaps": list(gaps),
                "config": {"quick": False},
                "items": copy.deepcopy(rows),
            }
            if file and lineage is not None:
                payload.update(complete=True, lineage=copy.deepcopy(lineage), stop="creation")
            return payload

        monkeypatch.setattr("agentmemory.git_intelligence.summary.report", fake_report)
        sample = BudgetMeasurement()
        token = measurement.set(sample)
        try:
            res = summary(object(), budget=budget, file=file)
        finally:
            measurement.reset(token)
        return res, sample.before_bytes

    def encoded_len(obj):
        return len(json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8"))

    # Case A: 13 distinct coverage gaps, 0 findings — exact budget, +1, and -1.
    full_a, base_a = run_case(gaps_13, [], 100_000)
    size_a = encoded_len(full_a)
    assert base_a == size_a and len(full_a["gaps"]) == 13 and "gaps_truncated" not in full_a

    exact_a, base_exact_a = run_case(gaps_13, [], size_a)
    assert exact_a["gaps"] == gaps_13
    assert exact_a["omitted"] == 0
    assert "gaps_truncated" not in exact_a
    assert encoded_len(exact_a) == size_a
    assert base_exact_a == base_a

    plus1_a, _ = run_case(gaps_13, [], size_a + 1)
    assert plus1_a["gaps"] == gaps_13 and "gaps_truncated" not in plus1_a

    minus1_a, base_minus1_a = run_case(gaps_13, [], size_a - 1)
    assert encoded_len(minus1_a) <= size_a - 1
    assert minus1_a["gaps_truncated"] is True
    assert minus1_a["omitted_gaps"] == 13 - len(minus1_a["gaps"]) > 0
    assert minus1_a["omitted"] == 0  # Metadata truncation stays separate from finding omissions.
    assert base_minus1_a == base_a

    # Determinism check on identical input.
    minus1_a_repeat, _ = run_case(gaps_13, [], size_a - 1)
    assert minus1_a == minus1_a_repeat

    # Case B: 13 distinct coverage gaps + 1 finding — exact budget preserves all 13 gaps & finding.
    mod_row = [{"kind": "module", "path": "pkg/a.py", "title": "a.py", "previous": "pkg/a.py"}]
    full_b, base_b = run_case(gaps_13, mod_row, 100_000)
    size_b = encoded_len(full_b)
    assert base_b == size_b and len(full_b["gaps"]) == 13 and len(full_b["items"]) == 1

    exact_b, base_exact_b = run_case(gaps_13, mod_row, size_b)
    assert exact_b["gaps"] == gaps_13
    assert len(exact_b["items"]) == 1 and exact_b["omitted"] == 0
    assert "gaps_truncated" not in exact_b
    assert encoded_len(exact_b) == size_b
    assert base_exact_b == base_b

    # One byte smaller forces compaction so the finding still fits and metadata truncation is explicit.
    minus1_b, base_minus1_b = run_case(gaps_13, mod_row, size_b - 1)
    assert encoded_len(minus1_b) <= size_b - 1
    assert minus1_b["gaps_truncated"] is True
    assert minus1_b["omitted_gaps"] == 13
    assert len(minus1_b["items"]) == 1 and minus1_b["omitted"] == 0
    assert base_minus1_b == base_b

    # Mixed findings + lineage + Unicode coverage gaps: exact budget preserves all, tighter budget respects UTF-8 bytes.
    lineage_hops = [{"previous_path": "pkg/old.py", "path": "pkg/a.py", "commit": "1" * 40}]
    full_u, base_u = run_case(unicode_gaps, mod_row, 100_000, file="pkg/a.py", lineage=lineage_hops)
    size_u = encoded_len(full_u)
    exact_u, _ = run_case(unicode_gaps, mod_row, size_u, file="pkg/a.py", lineage=lineage_hops)
    assert exact_u["gaps"] == unicode_gaps
    assert exact_u["lineage"] == lineage_hops
    assert len(exact_u["items"]) == 1 and exact_u["omitted"] == 0
    assert "gaps_truncated" not in exact_u
    assert base_u == size_u

    tight_u, base_tight_u = run_case(unicode_gaps, mod_row, size_u - 1, file="pkg/a.py", lineage=lineage_hops)
    assert encoded_len(tight_u) <= size_u - 1
    assert base_tight_u == base_u
    assert tight_u["gaps_truncated"] is True and tight_u["omitted_gaps"] == len(unicode_gaps)
    assert tight_u["lineage"] == lineage_hops and len(tight_u["items"]) == 1
