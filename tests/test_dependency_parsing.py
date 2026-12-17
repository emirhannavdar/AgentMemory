"""Regression tests for standards-based Python/npm dependency extraction and coverage."""

import json

from test_git_discovery import commit, git, project as project

from agentmemory.git_intelligence import snapshots
from agentmemory.git_intelligence.preflight.diff_service import analyze_diff
from agentmemory.git_intelligence.service import report as saved_report, scan, status
from agentmemory.git_intelligence.source import javascript, python_manifest, valid_package_name
from agentmemory.git_intelligence.workspaces.models import identifier


def _items(report, kind):
    return [row for row in report["items"] if row.get("kind") == kind]


def test_python_and_npm_dependency_extraction_whitespace_extras_markers_long_names_and_secrets():
    # 1. Leading/trailing whitespace, extras, environment markers, PEP 503 normalization, long hyphenated names.
    py_toml = """
[project]
name = "acme-project-common-shared-config-library"
dependencies = [
    "  redis>=5  ",
    "My_Pkg[extra1, extra2] >= 1.2, < 2.0 ; python_version >= '3.12'",
    "my.pkg>=1.0",
    "acme-project-common-shared-config-library>=0.4.0",
]
"""
    parsed_py = python_manifest(py_toml)
    assert parsed_py["dependencies"] == [
        "acme-project-common-shared-config-library",
        "my-pkg",
        "redis",
    ]
    assert parsed_py["_workspace"]["name"] == "acme-project-common-shared-config-library"
    assert "filtered_dependencies" not in parsed_py
    assert "limitation" not in parsed_py

    # 2. Long npm names & scoped npm packages stay accepted without collapsing scope or separators.
    js_json = json.dumps(
        {
            "name": "@acme/project-common-shared-config-library",
            "dependencies": {
                "acme-project-common-shared-config-library": "^1.0.0",
                "@acme/project-common-shared-config-library": "^2.0.0",
                "my_js_pkg": "^3.0.0",
            },
        }
    )
    parsed_js = javascript(js_json)
    assert parsed_js["dependencies"] == [
        "@acme/project-common-shared-config-library",
        "acme-project-common-shared-config-library",
        "my_js_pkg",
    ]
    assert parsed_js["_workspace"]["name"] == "@acme/project-common-shared-config-library"
    assert "filtered_dependencies" not in parsed_js
    assert "limitation" not in parsed_js

    # 3. Credential/secret tokens and 32+-char unbroken tokens stay strictly rejected without leaking values.
    ghp_secret = "ghp_1234567890abcdef1234567890abcdef"
    sk_secret = "sk-1234567890abcdef1234567890abcdef1234"
    unbroken_token = "a" * 36
    digits_token = "pkg-1234567890"
    for bad in (ghp_secret, sk_secret, unbroken_token, digits_token):
        assert not valid_package_name(bad, ecosystem="python")
        assert not valid_package_name(bad, ecosystem="javascript")
        assert identifier(bad) == ""

    mixed_py = f"""
[project]
name = "demo"
dependencies = [
    "redis>=5",
    "{ghp_secret}>=1",
    "safe-pkg ; os_name == '{sk_secret}'",
    "{unbroken_token}>=1",
]
"""
    res_mixed_py = python_manifest(mixed_py)
    assert res_mixed_py["dependencies"] == ["redis"]
    assert res_mixed_py["filtered_dependencies"] == 3
    assert "Filtered 3 dependency" in res_mixed_py["limitation"]
    dumped_py = json.dumps(res_mixed_py)
    for secret in (ghp_secret, sk_secret, unbroken_token):
        assert secret not in dumped_py

    mixed_js = json.dumps(
        {
            "name": "web",
            "dependencies": {
                "react": "^19.0.0",
                ghp_secret: "^1.0.0",
                "other": f"https://user:{sk_secret}@example.invalid/pkg.tgz",
            },
        }
    )
    res_mixed_js = javascript(mixed_js)
    assert res_mixed_js["dependencies"] == ["react"]
    assert res_mixed_js["filtered_dependencies"] == 2
    assert "Filtered 2 dependency" in res_mixed_js["limitation"]
    dumped_js = json.dumps(res_mixed_js)
    assert ghp_secret not in dumped_js and sk_secret not in dumped_js


def test_diff_and_history_handle_whitespace_long_names_filtered_deps_and_format7_staleness(
    project, monkeypatch
):
    root = project.directory
    (root / "pyproject.toml").write_text(
        '[project]\nname="demo"\ndependencies=["redis>=5", "My_Pkg[dev]>=1.0"]\n', encoding="utf-8"
    )
    (root / "package.json").write_text(
        '{"name":"demo-js","dependencies":{"react":"^19.0.0"}}\n', encoding="utf-8"
    )
    commit(root, "feat: baseline manifests")
    scan(project)

    # Reproduction A: leading/trailing whitespace, extras, markers, and PEP 503 casing changes
    # MUST NOT produce any false dependency addition, removal, or reintroduction!
    (root / "pyproject.toml").write_text(
        '[project]\nname="demo"\ndependencies=[\n'
        '  " redis>=5 ",\n'
        '  "my.pkg[dev,test] >= 1.0 ; python_version >= \'3.12\'",\n'
        ']\n',
        encoding="utf-8",
    )
    git(root, "add", "pyproject.toml")
    ws_diff = analyze_diff(project, target="staged")
    assert ws_diff["diff"]["manifest_analysis"] == "complete"
    assert ws_diff["diff_coverage"]["complete"] is True
    assert not _items(ws_diff, "diff_dependency")
    assert not _items(ws_diff, "reintroduced_change")

    # Reproduction B: adding legitimate 41-char hyphenated Python & npm packages MUST appear cleanly.
    long_dep = "acme-project-common-shared-config-library"
    scoped_long = "@acme/project-common-shared-config-library"
    (root / "pyproject.toml").write_text(
        f'[project]\nname="demo"\ndependencies=[" redis>=5 ", "my-pkg>=1.0", "{long_dep}>=1.0"]\n',
        encoding="utf-8",
    )
    (root / "package.json").write_text(
        json.dumps(
            {
                "name": "demo-js",
                "dependencies": {"react": "^19.0.0", long_dep: "^1.0.0", scoped_long: "^2.0.0"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    git(root, "add", "pyproject.toml", "package.json")
    long_diff = analyze_diff(project, target="staged")
    assert long_diff["diff"]["manifest_analysis"] == "complete"
    assert long_diff["diff_coverage"]["complete"] is True
    added = {(r["path"], r["ecosystem"], r["dependency"]) for r in _items(long_diff, "diff_dependency") if r["action"] == "added"}
    assert ("pyproject.toml", "python", long_dep) in added
    assert ("package.json", "javascript", long_dep) in added
    assert ("package.json", "javascript", scoped_long) in added
    assert not [r for r in _items(long_diff, "diff_dependency") if r["action"] == "removed"]

    # Commit the long dependencies and verify historical scan records them identically to live diff.
    commit(root, "feat: add long hyphenated packages")
    scan_res = scan(project)
    assert scan_res["state"] == "current"
    hist_deps = {
        (r["path"], r["dependency"])
        for r in saved_report(project, kind="dependency")["items"]
        if r["title"].startswith("Added ")
    }
    assert ("pyproject.toml", long_dep) in hist_deps
    assert ("package.json", long_dep) in hist_deps
    assert ("package.json", scoped_long) in hist_deps

    # Filtered sensitive dependency on one manifest side MUST report incomplete coverage,
    # NEVER leak the secret, and NEVER emit false removals/additions or reintroductions!
    secret_dep = "ghp_1234567890abcdef1234567890abcdef"
    (root / "pyproject.toml").write_text(
        f'[project]\nname="demo"\ndependencies=["redis>=5", "my-pkg>=1.0", "{long_dep}>=1.0", "{secret_dep}>=1"]\n',
        encoding="utf-8",
    )
    git(root, "add", "pyproject.toml")
    filt_diff = analyze_diff(project, target="staged")
    assert filt_diff["diff"]["manifest_analysis"] == "unavailable"
    assert filt_diff["diff_coverage"]["complete"] is False
    assert "filtered_dependencies" in filt_diff["diff_coverage"]["reasons"]
    assert not _items(filt_diff, "diff_dependency")
    assert not _items(filt_diff, "reintroduced_change")
    assert secret_dep not in json.dumps(filt_diff)

    # Historical scan with a filtered dependency records partial coverage and emits no false dependency diff.
    commit(root, "chore: add filtered dep in history")
    hist_filt = scan(project)
    assert hist_filt["state"] == "partial"
    assert hist_filt["coverage"]["partially_inspected"] >= 1
    assert hist_filt["coverage"]["partial_breakdown"].get("filtered_dependencies") == 1
    assert "Incomplete dependency history" in hist_filt["gaps"]
    assert secret_dep.encode("utf-8") not in project.database.read_bytes()

    # Unsupported direct URL reference still reports unsupported_dependency_declaration.
    (root / "pyproject.toml").write_text(
        '[project]\nname="demo"\ndependencies=["foo @ https://example.invalid/foo.whl"]\n',
        encoding="utf-8",
    )
    git(root, "add", "pyproject.toml")
    direct_diff = analyze_diff(project, target="staged")
    assert direct_diff["diff_coverage"]["complete"] is False
    assert "unsupported_dependency_declaration" in direct_diff["diff_coverage"]["reasons"]

    # Legacy FORMAT = 6 snapshot is flagged stale under FORMAT = 7 without mutating the DB on read.
    git(root, "reset", "--quiet", "HEAD", "pyproject.toml")
    git(root, "checkout", "--", "pyproject.toml")
    with monkeypatch.context() as legacy:
        legacy.setattr(snapshots, "FORMAT", 6)
        scan(project)
    before = project.database.read_bytes()
    st = status(project)
    assert st["state"] == "stale"
    assert project.database.read_bytes() == before
