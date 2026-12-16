"""Static, bounded parsers. Keep identifiers, never source, scripts or doc paragraphs."""

import ast
import hashlib
import json
import re
import tomllib
from pathlib import PurePosixPath

from .history import MANIFESTS
from .python_imports import relative_targets
from .workspaces import npm, pnpm, uv
from .workspaces.discovery import nearest
from .reader import decode, safe

LANGUAGES = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".rs": "Rust",
    ".go": "Go",
    ".java": "Java",
    ".cs": "C#",
    ".rb": "Ruby",
    ".cpp": "C++",
    ".c": "C",
    ".md": "Markdown",
    ".sql": "SQL",
}
IDENT = re.compile(r"[\w.:/@-]{1,96}")
MAX_FACT_BYTES = 16384


def names(values):
    return sorted(
        {
            x
            for x in values
            if isinstance(x, str)
            and IDENT.fullmatch(x)
            and safe(x.lstrip("@"))
            and ".." not in x
            and not x.startswith("/")
        }
    )


def runtime(value):
    return value if isinstance(value, str) and re.fullmatch(r"[0-9vXx., ~^<>=!|*-]{1,64}", value) else ""


def python_source(text):
    if text.count("\n") > 15000 or len(text) > 192000:
        raise ValueError
    tree = ast.parse(text)
    imports = set()
    relative = set()
    for index, node in enumerate(ast.walk(tree)):
        if index > 30000:
            raise ValueError
        if isinstance(node, ast.Import):
            imports.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                for alias in node.names:
                    relative.add((node.level, node.module or "", alias.name, alias.asname or ""))
            elif node.module:
                imports.add(node.module)
    facts = dict(imports=names(imports)[:60])
    relative_imports = []
    remaining = MAX_FACT_BYTES - len(json.dumps(dict(facts, relative_imports=[])))
    for level, module, name, alias in sorted(relative):
        if (module and not names([module])) or (name != "*" and not names([name])):
            continue
        evidence = dict(level=level, module=module, name=name)
        if alias and names([alias]):
            evidence["alias"] = alias
        cost = len(json.dumps(evidence)) + 2  # Include the possible list separator.
        if cost > remaining:
            continue
        remaining -= cost
        relative_imports.append(evidence)
        if len(relative_imports) == 60:
            break
    if relative_imports:
        facts["relative_imports"] = relative_imports
    return facts


def python_manifest(text):
    doc = tomllib.loads(text)
    project = doc.get("project", {})
    deps = project.get("dependencies", [])
    if not isinstance(deps, list) or any(not isinstance(d, str) or "@" in d for d in deps):
        raise ValueError
    dependencies = names(re.split(r"[ <>=!~;\[]", d)[0].lower() for d in deps)
    return dict(
        dependencies=dependencies,
        _workspace=uv.metadata(doc, dependencies),
        entries=names(project.get("scripts", {}).values()),
        runtime=runtime(project.get("requires-python", "")),
        dynamic="dependencies" in project.get("dynamic", []),
    )


def javascript(text):
    doc = json.loads(text)
    deps = set()
    for k in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        deps.update(doc.get(k, {}).keys())
    bins = doc.get("bin", {})
    entries = [doc.get("main"), doc.get("module"), *([bins] if isinstance(bins, str) else bins.values())]
    spaces = doc.get("workspaces", [])
    if isinstance(spaces, dict):
        spaces = spaces.get("packages", [])
    return dict(
        dependencies=names(deps),
        _workspace=npm.metadata(doc, spaces),
        entries=names(entries),
        runtime=runtime(doc.get("engines", {}).get("node", "")),
        workspaces=[safe(s) for s in spaces[:30] if safe(s)],
    )


def headings(text):
    result = []
    references = {}
    section = ""
    for line in text.splitlines():
        if line.startswith("#"):
            section = safe(line.lstrip("# ").strip())
        match = re.match(r"(?i)^we use `?([\w-]{2,40})\b", line)
        if section and match and safe(match[1]) and len(references) < 10:
            references[match[1].lower()] = section
        if section and (
            re.search(r"(?i)\bdecision\b", section) or re.match(r"(?i)^we (use|chose|decided)", line)
        ):
            result.append(section)
    return dict(sections=list(dict.fromkeys(result))[:10], references=references)


def parser(path):
    name = PurePosixPath(path).name
    if name == "pnpm-workspace.yaml":
        return pnpm.config
    if name == "pyproject.toml":
        return python_manifest
    if name == "package.json":
        return javascript
    if name.endswith(".py"):
        return python_source
    if name.lower().endswith(".md") and re.search("readme|adr|decisions", path.lower()):
        return headings


def analyze(path, raw):
    if b"\0" in raw:
        return dict(limitation="Binary file")
    text = decode(raw)
    if (raw and not text) or any(len(line) > 16384 for line in text.splitlines()):
        return dict(limitation="Encoding or line limit")
    analyzer = parser(path)
    try:
        result = analyzer(text) if analyzer else {}
        if len(json.dumps(result)) > MAX_FACT_BYTES or result.get("dynamic"):
            raise ValueError
    except (KeyError, SyntaxError, ValueError, TypeError, RecursionError, AttributeError, OverflowError):
        return dict(limitation="Unsupported or malformed source")
    return dict(result, sha256=hashlib.sha256(raw).hexdigest())


def code_map(tree, facts, emit, manifests):
    packages = {PurePosixPath(p).parent for p in tree if PurePosixPath(p).name in MANIFESTS}
    roots = {str(p) for p in packages}
    modules = {}
    python_packages = {}
    for path in tree:
        if path.endswith(".py"):
            root = nearest(path, roots)
            python_packages[path] = root
            modules.setdefault((root, PurePosixPath(path).stem), []).append(path)
    for path, blob in tree.items():
        file = PurePosixPath(path)
        package = next((p for p in file.parents if p in packages), PurePosixPath("."))
        role = "file"
        if file.name in MANIFESTS:
            role = "manifest"
        elif (
            file.name.startswith("test_")
            or "tests" in file.parts
            or ".test." in path
            or file.stem.endswith("_test")
        ):
            role = "test"
        elif path.startswith(".github/workflows/"):
            role = "ci"
        elif "migration" in path.lower():
            role = "migration"
        elif file.suffix == ".py":
            role = "module"
        data = {k:v for k,v in facts.get((path, blob), {}).items() if k != "_workspace"}
        manifest_path = (package / "pyproject.toml").as_posix()
        manifest = manifests.get((manifest_path, tree.get(manifest_path)))
        if manifest is not None:
            for dependency, section in data.get("references", {}).items():
                if dependency not in manifest:
                    emit(
                        "discrepancy",
                        path,
                        "Check documentation against package dependencies",
                        section=section,
                        dependency=dependency,
                        other=manifest_path,
                        blob=blob,
                        manifest_blob=tree[manifest_path],
                        basis="inferred",
                        limitation="README or ADR reference missing from direct dependencies. Names may differ.",
                    )
        emit(
            role,
            path,
            file.name,
            blob=blob,
            package=str(package),
            language=LANGUAGES.get(file.suffix, "Other"),
            **data,
        )
        for section in data.get("sections", []):
            emit("documentation", path, "Review section — " + section, blob=blob, basis="inferred")
        for name in data.get("imports", []):
            targets = modules.get((str(package), name.split(".")[-1]), [])
            if len(targets) == 1 and targets[0] != path:
                emit(
                    "import",
                    path,
                    "Possible internal import",
                    other=targets[0],
                    module=name,
                    blob=blob,
                    basis="inferred",
                )
        for name, targets in relative_targets(path, str(package), data.get("relative_imports", []), python_packages):
            if len(targets) == 1 and targets[0] != path:
                emit(
                    "import",
                    path,
                    "Possible internal import",
                    other=targets[0],
                    module=name,
                    blob=blob,
                    basis="inferred",
                )
