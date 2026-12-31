"""Go (go.mod) and Rust (Cargo.toml) manifest discovery (#132)."""

import json

import pytest
from test_git_discovery import commit, git, project as project

from agentmemory.git_intelligence.dependency_history import analyze_dependency_history, classify_constraint_change
from agentmemory.git_intelligence.preflight.diff_service import analyze_diff
from agentmemory.git_intelligence.service import report, scan
from agentmemory.git_intelligence.source import MAX_FACT_BYTES, analyze
from agentmemory.plugins import registry
from agentmemory.plugins.loader import parse
from agentmemory.preferences import scope_key

SECRET = "ghp_" + "A" * 36
GO_REDIS = "github.com/redis/go-redis/v9"
GO_BASE = "module example.com/demo\n\ngo 1.22\n"


def _put(root, rel, text):
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _go(*requires):
    return GO_BASE + "".join(f"require {item}\n" for item in requires)


def _cargo(*dependencies):
    return '[package]\nname = "demo"\nversion = "0.1.0"\n\n[dependencies]\n' + "".join(f"{d}\n" for d in dependencies)


def _rows(result, kind):
    return [row for row in result["items"] if row.get("kind") == kind]


def test_go_mod_direct_requirements():
    fact = analyze(
        "go.mod",
        b"""// Service module
module example.com/demo // canonical
go 1.22
require github.com/BurntSushi/toml v1.3.2
require (
\tgopkg.in/yaml.v3 v3.0.1 // used by config
\t"golang.org/x/sync" v0.7.0

\t// Comment lines and blank lines are skipped.
\tgithub.com/acme/legacy v2.0.0+incompatible
\tgithub.com/acme/snap v0.0.0-20240102030405-abcdef123456
\tgolang.org/x/sys v0.20.0 // indirect
)
require golang.org/x/text v0.15.0 // indirect; pinned
exclude github.com/acme/broken v1.0.0
replace (
\tgithub.com/acme/legacy => ../legacy
)
retract [v1.0.0, v1.1.0] // published by mistake
""",
    )
    assert "limitation" not in fact
    assert fact["dependencies"] == [
        "github.com/BurntSushi/toml",
        "github.com/acme/legacy",
        "github.com/acme/snap",
        "golang.org/x/sync",
        "gopkg.in/yaml.v3",
    ]
    assert fact["indirect_dependencies"] == 2
    assert fact["runtime"] == "1.22"
    assert fact["dependency_details"]["github.com/BurntSushi/toml"] == {"constraint": "v1.3.2", "group": "runtime"}
    assert "broken" not in json.dumps(fact)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "go 1.22\n",
        "not a module file\n",
        GO_BASE + "require (\n\tgithub.com/acme/a v1.0.0\n",
        GO_BASE + "require github.com/acme/a\n",
        GO_BASE + "require (\n<<<<<<< HEAD\n\tgithub.com/acme/a v1.0.0\n)\n",
    ],
)
def test_malformed_go_mod_is_a_gap(text):
    assert analyze("go.mod", text.encode()) == {"limitation": "Unsupported or malformed source"}


def test_cargo_sections_renames_and_targets():
    fact = analyze(
        "Cargo.toml",
        b"""[package]
name = "demo"
rust-version = "1.75"
[dependencies]
serde = { version = "1.0", features = ["derive"] }
json = { package = "serde_json", version = "1" }
local = { path = "../local" }
shared = { workspace = true }
forked = { git = "https://example.com/forked.git" }
[dev-dependencies]
serde = "1.0"
insta = "1.39"
[build-dependencies]
cc = "1"
[target.'cfg(windows)'.dependencies]
windows-sys = "0.52"
[workspace.dependencies]
unused = "1"
""",
    )
    # `shared` may have another crate name in the workspace root.
    assert fact["unresolved_dependencies"] == 1
    assert "workspace" in fact["limitation"]
    assert fact["dependencies"] == [
        "cc", "forked", "insta", "local", "serde", "serde-json", "shared", "windows-sys",
    ]
    details = fact["dependency_details"]
    assert details["serde"] == {"constraint": "1.0", "group": "runtime", "groups": ["runtime", "dev"]}
    assert details["cc"]["group"] == "build" and details["insta"]["group"] == "dev"
    assert details["forked"]["constraint"] == ""
    assert fact["runtime"] == "1.75"


@pytest.mark.parametrize(
    "text",
    [
        "[dependencies\n",
        "dependencies = []\n",
        "[dependencies]\nserde = 1\n",
        "[dependencies]\nserde = { version = 1 }\n",
        "target = 1\n",
    ],
)
def test_malformed_cargo_toml_is_a_gap(text):
    assert analyze("Cargo.toml", text.encode()) == {"limitation": "Unsupported or malformed source"}


@pytest.mark.parametrize(
    "path, text",
    [
        ("go.mod", _go("github.com/acme/ok v1.0.0", f"github.com/acme/{SECRET} v1.0.0")),
        ("Cargo.toml", _cargo('ok = "1"', f'bad = {{ git = "https://user:{SECRET}@example.com/x" }}')),
    ],
)
def test_secret_entries_are_filtered_and_reported(path, text):
    fact = analyze(path, text.encode())
    assert fact["filtered_dependencies"] == 1
    assert "Filtered 1 dependency" in fact["limitation"]
    assert [name.rsplit("/", 1)[-1] for name in fact["dependencies"]] == ["ok"]
    assert SECRET not in json.dumps(fact)


def test_oversized_dependency_list_is_a_gap():
    requires = [f"github.com/acme/module-{index} v1.0.0" for index in range(400)]
    assert analyze("go.mod", _go(*requires).encode()) == {"limitation": "Unsupported or malformed source"}
    small = analyze("go.mod", _go(*requires[:50]).encode())
    assert len(small["dependencies"]) == 50 and len(json.dumps(small)) <= MAX_FACT_BYTES


def test_go_and_rust_constraint_changes():
    assert classify_constraint_change("v1.2.0", "v1.10.0", "go") == "upgraded"
    assert classify_constraint_change("v2.0.0+incompatible", "v1.9.0", "go") == "downgraded"
    assert classify_constraint_change("v1.0.0-rc.1", "v1.0.0", "go") == "constraint_changed"
    assert classify_constraint_change("1.0", "1.2", "rust") == "upgraded"
    assert classify_constraint_change("1.0", "^1.2", "rust") == "upgraded"
    assert classify_constraint_change("1.0", "=1.0", "rust") == "constraint_changed"


def test_history_and_staged_reintroduction_stay_in_their_ecosystem(project):
    root = project.directory
    serde = 'serde_json = "1.0"'
    for go, cargo, message in (
        (_go(), _cargo(), "chore: init"),
        (_go(f"{GO_REDIS} v9.0.0"), _cargo(serde, 'redis = "0.25"'), "feat: add"),
        (_go(f"{GO_REDIS} v9.5.0"), _cargo(serde, 'redis = "0.25"'), "chore: upgrade"),
        (_go(), _cargo(), "refactor: remove"),
    ):
        _put(root, "go.mod", go)
        _put(root, "Cargo.toml", cargo)
        _put(root, "pyproject.toml", '[project]\nname = "demo"\ndependencies = []\n')
        _put(root, "package.json", '{"name": "demo", "dependencies": {}}\n')
        commit(root, message)
    summary = scan(project)
    assert summary["state"] == "current", summary["gaps"]

    timeline = analyze_dependency_history(project, GO_REDIS)
    assert [item["event"] for item in timeline["items"]] == ["added", "upgraded", "removed"]
    assert {item["ecosystem"] for item in timeline["items"]} == {"go"}
    timeline = analyze_dependency_history(project, "serde_json")
    assert [(item["event"], item["ecosystem"]) for item in timeline["items"]] == [("added", "rust"), ("removed", "rust")]

    # A Python or npm package with the crate's name is not a reintroduction.
    _put(root, "pyproject.toml", '[project]\nname = "demo"\ndependencies = ["redis"]\n')
    _put(root, "package.json", '{"name": "demo", "dependencies": {"redis": "^4.0.0"}}\n')
    git(root, "add", "-A")
    assert not _rows(analyze_diff(project, target="staged"), "reintroduced_change")

    _put(root, "go.mod", _go(f"{GO_REDIS} v9.6.0"))
    _put(root, "Cargo.toml", _cargo('serde-json = "1.0"'))
    git(root, "add", "-A")
    warnings = _rows(analyze_diff(project, target="staged"), "reintroduced_change")
    assert {(w["ecosystem"], w["path"], w["dependency"]) for w in warnings} == {
        ("go", "go.mod", GO_REDIS),
        ("rust", "Cargo.toml", "serde-json"),
    }

    commit(root, "feat: bring back")
    scan(project)
    timeline = analyze_dependency_history(project, GO_REDIS)
    assert timeline["items"][-1]["event"] == "reintroduced"


@pytest.mark.parametrize(
    "path, text, reason",
    [
        ("go.mod", GO_BASE + "require (\n", "invalid_go_mod"),
        ("go.mod", _go(f"github.com/acme/{SECRET} v1.0.0"), "filtered_dependencies"),
        ("Cargo.toml", "[dependencies\n", "invalid_toml"),
        ("Cargo.toml", "[dependencies]\nserde = 1\n", "unsupported_dependency_declaration"),
    ],
)
def test_staged_diff_reports_unreadable_manifests(project, path, text, reason):
    root = project.directory
    _put(root, "go.mod", _go())
    _put(root, "Cargo.toml", _cargo())
    commit(root, "chore: init")
    scan(project)
    _put(root, path, text)
    git(root, "add", "-A")
    result = analyze_diff(project, target="staged")
    assert result["diff_coverage"]["manifest_analysis"] == "unavailable"
    assert reason in result["diff_coverage"]["reasons"]
    assert SECRET not in json.dumps(result)


def _rule(ecosystem, dependency):
    return (
        'version=2\nname="dep-rule"\ntype="guardrail"\ndescription="Check"\n[guardrail]\nkind="dependency"\n'
        f'ecosystem="{ecosystem}"\ndependency="{dependency}"\noutcome="violation"\nmessage="Check"\n'
    ).encode()


@pytest.mark.parametrize(
    "ecosystem, dependency, path",
    [("go", GO_REDIS, "svc/go.mod"), ("rust", "serde_json", "crates/core/Cargo.toml")],
)
def test_guardrails_match_go_and_rust_manifests(project, monkeypatch, ecosystem, dependency, path):
    monkeypatch.setattr(registry, "registry_path", lambda: project.database.parent / "plugins.db")
    root = project.directory
    _put(root, "svc/go.mod", _go())
    _put(root, "crates/core/Cargo.toml", _cargo())
    _put(root, "crates/core/build.py", "import serde_json\n")
    commit(root, "chore: init")
    scope = scope_key(project.database, project.scope)
    registry.change(scope, "install", data=_rule(ecosystem, dependency))
    registry.change(scope, "enable", "dep-rule")

    _put(root, "svc/go.mod", _go(f"{GO_REDIS} v9.0.0"))
    _put(root, "crates/core/Cargo.toml", _cargo('serde-json = "1"'))
    scan(project)
    git(root, "add", "-A")
    [staged] = _rows(analyze_diff(project, target="staged"), "guardrail")
    assert (staged["outcome"], staged["path"], staged["ecosystem"]) == ("violation", path, ecosystem)

    commit(root, "feat: add")
    scan(project)
    manifests = {row["path"]: row for row in report(project, kind="manifest")["items"]}
    assert manifests[path]["package"] == path.rsplit("/", 1)[0]
    from agentmemory.plugins.guardrails import evaluate_guardrails

    [saved] = evaluate_guardrails(project, include_passing=True)
    assert (saved["outcome"], saved["path"], saved["ecosystem"]) == ("violation", path, ecosystem)


def test_go_module_paths_are_case_sensitive(project, monkeypatch):
    monkeypatch.setattr(registry, "registry_path", lambda: project.database.parent / "plugins.db")
    root = project.directory
    upper, lower = "github.com/Acme/kit", "github.com/acme/kit"
    both = analyze("go.mod", _go(f"{upper} v1.0.0", f"{lower} v2.0.0").encode())
    assert both["dependencies"] == [upper, lower]
    assert [both["dependency_details"][name]["constraint"] for name in (upper, lower)] == ["v1.0.0", "v2.0.0"]

    _put(root, "go.mod", _go(f"{upper} v1.0.0", f"{lower} v1.0.0"))
    commit(root, "chore: init")
    _put(root, "go.mod", _go(f"{lower} v1.0.0"))
    commit(root, "fix: drop one")
    scan(project)
    scope = scope_key(project.database, project.scope)
    registry.change(scope, "install", data=_rule("any", upper))
    registry.change(scope, "enable", "dep-rule")

    removed = analyze_dependency_history(project, upper)
    assert removed["dependency"] == upper
    assert [(item["event"], item["dependency"]) for item in removed["items"]][-1] == ("removed", upper)
    kept = analyze_dependency_history(project, lower)
    assert "removed" not in [item["event"] for item in kept["items"]]

    # Only the exact path is a reintroduction or matches the rule.
    _put(root, "go.mod", _go(f"{lower} v1.1.0", "github.com/ACME/kit v1.0.0"))
    git(root, "add", "-A")
    result = analyze_diff(project, target="staged")
    assert not _rows(result, "reintroduced_change") and not _rows(result, "guardrail")

    _put(root, "go.mod", _go(f"{lower} v1.0.0", f"{upper} v1.0.0"))
    git(root, "add", "-A")
    result = analyze_diff(project, target="staged")
    assert [row["dependency"] for row in _rows(result, "reintroduced_change")] == [upper]
    assert [row["outcome"] for row in _rows(result, "guardrail")] == ["violation"]


@pytest.mark.parametrize("ecosystem, outcome", [("rust", "unknown"), ("any", "unknown"), ("go", "pass")])
def test_workspace_alias_is_a_gap_not_a_pass(project, monkeypatch, ecosystem, outcome):
    from agentmemory.plugins.guardrails import evaluate_guardrails

    monkeypatch.setattr(registry, "registry_path", lambda: project.database.parent / "plugins.db")
    root = project.directory
    _put(
        root,
        "Cargo.toml",
        '[workspace]\nmembers = ["demo"]\n\n[workspace.dependencies]\n'
        'serialization = { package = "serde", version = "1" }\n',
    )
    _put(root, "demo/Cargo.toml", _cargo())
    commit(root, "chore: init")
    scan(project)
    scope = scope_key(project.database, project.scope)
    registry.change(scope, "install", data=_rule(ecosystem, "example.com/serde" if ecosystem == "go" else "serde"))
    registry.change(scope, "enable", "dep-rule")

    # The unused declaration in the workspace root is neither a use nor a gap.
    [unused] = evaluate_guardrails(project, include_passing=True)
    assert unused["outcome"] == "pass"

    _put(root, "demo/Cargo.toml", _cargo("serialization.workspace = true"))
    for target in ("working_tree", "staged"):
        if target == "staged":
            git(root, "add", "-A")
        result = analyze_diff(project, target=target)
        assert result["diff_coverage"]["manifest_analysis"] == "partial"
        assert "unresolved_workspace_dependencies" in result["diff_coverage"]["reasons"]
        rows = _rows(result, "guardrail")
        assert [row["outcome"] for row in rows] == ([] if outcome == "pass" else [outcome])

    commit(root, "feat: serialize")
    scan(project)
    manifests = {row["path"]: row for row in report(project, kind="manifest")["items"]}
    assert manifests["demo/Cargo.toml"]["dependencies"] == ["serialization"]
    assert manifests["demo/Cargo.toml"]["unresolved_dependencies"] == 1
    [saved] = evaluate_guardrails(project, include_passing=True)
    assert saved["outcome"] == outcome


def test_workspace_dependency_that_matches_by_key_is_still_a_violation(project, monkeypatch):
    monkeypatch.setattr(registry, "registry_path", lambda: project.database.parent / "plugins.db")
    root = project.directory
    _put(root, "Cargo.toml", _cargo())
    commit(root, "chore: init")
    scan(project)
    scope = scope_key(project.database, project.scope)
    registry.change(scope, "install", data=_rule("rust", "serde"))
    registry.change(scope, "enable", "dep-rule")
    _put(root, "Cargo.toml", _cargo("serde = { workspace = true }"))
    git(root, "add", "-A")
    assert [row["outcome"] for row in _rows(analyze_diff(project, target="staged"), "guardrail")] == ["violation"]


def test_guardrail_names_are_validated_per_ecosystem():
    assert parse(_rule("any", GO_REDIS))
    with pytest.raises(ValueError, match="valid normalized dependency name"):
        parse(_rule("rust", GO_REDIS))
    with pytest.raises(ValueError, match="python, javascript, go or rust"):
        parse(_rule("ruby", "redis"))
