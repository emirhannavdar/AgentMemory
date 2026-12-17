"""Bounded, zero-execution static relative import parser and resolver for JS/TS files."""

import json
import re
from pathlib import PurePosixPath

from ..secret_filter import SecretDetectedError, reject_secrets
from .reader import safe

JS_EXTENSIONS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
JS_EXTENSION_SET = frozenset(JS_EXTENSIONS)
_ESM_TS_FALLBACK = {
    ".js": (".ts", ".tsx"),
    ".jsx": (".tsx", ".ts"),
    ".mjs": (".ts",),
    ".cjs": (".ts",),
}
MAX_JS_RELATIVE_IMPORTS = 60
MAX_JS_SPEC_CHARS = 240
MAX_JS_SEGMENT_CHARS = 64
MAX_JS_SEGMENTS = 32
MAX_FACT_BYTES = 16384
_FACT_METADATA_RESERVE = 360

_FROM_RE = re.compile(
    r"""\b(?:import|export)\s+(?:type\s+)?"""
    r"""(?:\*\s*(?:as\s+[\w$]+\s+)?|[\w$]+(?:\s*,\s*(?:\{[^;]{0,400}\}|\*\s*as\s+[\w$]+))?|\{[^;]{0,400}\})"""
    r"""\s+from\s*(?P<q>['"])(?P<spec>[^'"\r\n]+)(?P=q)"""
)
_SIDE_EFFECT_RE = re.compile(
    r"""(?:^|[;\r\n])\s*import\s+(?P<q>['"])(?P<spec>[^'"\r\n]+)(?P=q)"""
)
_REQUIRE_RE = re.compile(
    r"""(?<![.\w$])require\s*\(\s*(?P<q>['"])(?P<spec>[^'"\r\n]+)(?P=q)\s*\)"""
)


def _strip_comments_and_templates(text: str) -> str:
    """Linear single-pass comment/template stripper that preserves quoted string literals."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
            i += 1
            while i < n:
                c = text[i]
                out.append(c)
                if c == "\\" and i + 1 < n:
                    i += 1
                    out.append(text[i])
                elif c == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == "`":
            out.append(" ")
            i += 1
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    i += 2
                    continue
                if c == "\n":
                    out.append("\n")
                if c == "`":
                    i += 1
                    break
                i += 1
            continue
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
            out.append(" ")
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i = min(n, i + 2)
            out.append(" ")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _is_relative_specifier(spec: str) -> bool:
    return spec in {".", ".."} or spec.startswith("./") or spec.startswith("../")


def _valid_relative_specifier(spec: str) -> bool:
    if (
        not isinstance(spec, str)
        or not 0 < len(spec) <= MAX_JS_SPEC_CHARS
        or not spec.isprintable()
        or any(ch in spec for ch in ("\0", "?", "#", "\\", " ", "\t"))
        or "://" in spec
    ):
        return False
    try:
        reject_secrets(spec)
    except SecretDetectedError:
        return False
    parts = [part for part in spec.split("/") if part and part not in {".", ".."}]
    if len(parts) > MAX_JS_SEGMENTS:
        return False
    return all(len(part) <= MAX_JS_SEGMENT_CHARS and bool(safe(part, MAX_JS_SEGMENT_CHARS)) for part in parts)


def js_source(text: str) -> dict:
    """Extract bounded static relative imports/exports/require() from JS/TS source."""
    if text.count("\n") > 15000 or len(text) > 192000:
        raise ValueError
    cleaned = _strip_comments_and_templates(text)
    raw_specs: set[str] = set()
    for pattern in (_FROM_RE, _SIDE_EFFECT_RE, _REQUIRE_RE):
        for match in pattern.finditer(cleaned):
            spec = match.group("spec")
            if _is_relative_specifier(spec):
                raw_specs.add(spec)

    valid_specs: list[str] = []
    rejected_relative = 0
    for spec in sorted(raw_specs):
        if _valid_relative_specifier(spec):
            valid_specs.append(spec)
        else:
            rejected_relative += 1

    base_overhead = len(json.dumps({"relative_imports": []})) + _FACT_METADATA_RESERVE
    remaining = MAX_FACT_BYTES - base_overhead
    kept: list[str] = []
    truncated_relative = 0
    for index, spec in enumerate(valid_specs):
        if len(kept) == MAX_JS_RELATIVE_IMPORTS:
            truncated_relative += len(valid_specs) - index
            break
        cost = len(json.dumps(spec)) + 2
        if cost > remaining:
            truncated_relative += 1
            continue
        remaining -= cost
        kept.append(spec)

    facts: dict = {}
    if kept:
        facts["relative_imports"] = kept
    if truncated_relative:
        facts["truncated_relative_imports"] = truncated_relative
    if rejected_relative:
        facts["rejected_relative_imports"] = rejected_relative
    if truncated_relative and rejected_relative:
        facts["limitation"] = (
            f"Incomplete JS/TS imports: omitted {truncated_relative} relative (limit) and "
            f"{rejected_relative} relative (unsupported or rejected) JS/TS imports."
        )
    elif truncated_relative:
        facts["limitation"] = f"Import limit reached: omitted {truncated_relative} relative JS/TS imports."
    elif rejected_relative:
        facts["limitation"] = (
            f"Unsupported or rejected JS/TS imports: omitted {rejected_relative} relative JS/TS imports."
        )
    return facts


def _normalize_relative(source_path: str, spec: str) -> str | None:
    parent_parts = list(PurePosixPath(source_path).parent.parts)
    if parent_parts == ["."]:
        parent_parts = []
    parts = list(parent_parts)
    for segment in spec.split("/"):
        if not segment or segment == ".":
            continue
        if segment == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(segment)
    return "/".join(parts)


def resolve_js_relative_targets(
    source_path: str,
    package_root: str,
    specifiers: list,
    js_packages: dict[str, str],
) -> list[tuple[str, list[str]]]:
    """Deterministically resolve relative JS/TS specifiers within the same package."""
    pkg_files = {path for path, pkg in js_packages.items() if pkg == package_root}
    results: list[tuple[str, list[str]]] = []
    for spec in specifiers:
        if not isinstance(spec, str) or not _is_relative_specifier(spec):
            continue
        normalized = _normalize_relative(source_path, spec)
        if normalized is None:
            results.append((spec, []))
            continue
        # Never resolve outside the owning package root.
        if package_root != "." and normalized != package_root and not normalized.startswith(package_root + "/"):
            results.append((spec, []))
            continue

        matches: list[str] = []
        suffix = PurePosixPath(normalized).suffix if normalized else ""
        if suffix in JS_EXTENSION_SET:
            if normalized in pkg_files:
                matches = [normalized]
            else:
                stem = normalized[: -len(suffix)]
                matches = sorted(
                    stem + alt for alt in _ESM_TS_FALLBACK.get(suffix, ()) if (stem + alt) in pkg_files
                )
        else:
            if normalized:
                direct = sorted(
                    f"{normalized}{ext}" for ext in JS_EXTENSIONS if f"{normalized}{ext}" in pkg_files
                )
                if direct:
                    matches = direct
            if not matches:
                prefix = f"{normalized}/" if normalized else ""
                matches = sorted(
                    f"{prefix}index{ext}" for ext in JS_EXTENSIONS if f"{prefix}index{ext}" in pkg_files
                )
        results.append((spec, matches))
    return results
