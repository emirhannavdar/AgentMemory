"""Assemble deterministic architecture reports with package-first zoom and UTF-8 byte budgets."""

from collections import Counter
import json

from ..._mcp.context_budget import measurement
from .layers import LAYER_ORDER, layer_items

PACKAGE_SUMMARY_MODULE_LIMIT = 40
PACKAGE_SUMMARY_EDGE_LIMIT = 60

KIND_PRIORITY = {
    "cycle": 0,
    "unresolved": 1,
    "entry_point": 2,
    "layer": 3,
    "package": 4,
    "package_edge": 5,
    "package_context": 5,
    "module_edge": 6,
    "module": 7,
}

EMPTY_CYCLE_STATS = {
    "has_cycles": False,
    "cyclic_components": 0,
    "cyclic_nodes": 0,
    "listed": 0,
    "incomplete": False,
    "reasons": [],
}

# Smallest possible non-empty JSON object indented inside `"items": [...]` is >= 25 bytes (`{\n  "k": 1\n}` + 4-space indent).
MIN_JSON_ITEM_BYTES = 24


def _json_size(obj: dict) -> int:
    return len(json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8"))


def _item_bytes(item: dict) -> int:
    """Return exact UTF-8 byte length of one item indented by 4 spaces inside `items`."""
    raw = json.dumps(item, ensure_ascii=False, indent=2)
    return len(raw.encode("utf-8")) + 4 * (raw.count("\n") + 1)


def _item_sort_key(item: dict) -> tuple:
    kind = item["kind"]
    return (
        KIND_PRIORITY.get(kind, 8),
        0 if item.get("scope") == "package" else 1,
        0 if item.get("basis") == "observed" else 1,
        item.get("package", ""),
        item.get("path", ""),
        item.get("source", ""),
        item.get("target", ""),
        item.get("layer", ""),
        tuple(item.get("nodes", ())),
    )


def _abbreviate_cycle(item: dict) -> dict:
    """Build a compact intact cycle record preserving nodes, scope and commit evidence."""
    nodes = list(item.get("nodes", []))
    edge_count = len(item.get("edges", [])) or max(0, len(nodes) - 1)
    unit = "package" if item["scope"] == "package" else "module"
    compact = {
        "kind": "cycle",
        "scope": item["scope"],
        "nodes": nodes,
        "basis": item["basis"],
        "commit": item["commit"],
        "edge_count": edge_count,
        "details_abbreviated": True,
        "reason": f"Cycle across {max(1, len(nodes) - 1)} {unit}s; edge details abbreviated for byte budget",
    }
    if item.get("package"):
        compact["package"] = item["package"]
    return compact


def _package_rollups(graph: dict) -> dict[str, dict]:
    mod_stats = graph.get("cycle_stats", {}).get("module_by_package", {})
    rollups = {
        pkg: {
            "modules": 0,
            "module_edges": 0,
            "module_cycles": mod_stats.get(pkg, EMPTY_CYCLE_STATS)["listed"],
            "has_module_cycles": mod_stats.get(pkg, EMPTY_CYCLE_STATS)["has_cycles"],
            "module_cycles_incomplete": bool(mod_stats.get(pkg, EMPTY_CYCLE_STATS)["incomplete"]),
            "cyclic_modules": mod_stats.get(pkg, EMPTY_CYCLE_STATS)["cyclic_nodes"],
            "isolated_modules": 0,
            "isolation_unknown_modules": 0,
            "truncated_import_modules": 0,
            "rejected_import_modules": 0,
            "unresolved_imports": 0,
        }
        for pkg in graph["packages"]
    }
    for mod in graph["modules"].values():
        slot = rollups[mod["package"]]
        slot["modules"] += 1
        if mod["isolated"]:
            slot["isolated_modules"] += 1
        elif mod.get("isolation_status") == "unknown":
            slot["isolation_unknown_modules"] += 1
        if mod.get("truncated_imports") or mod.get("truncated_relative_imports"):
            slot["truncated_import_modules"] += 1
        if mod.get("rejected_imports") or mod.get("rejected_relative_imports"):
            slot["rejected_import_modules"] += 1
    for edge in graph["module_edges"]:
        rollups[edge["package"]]["module_edges"] += 1
    for item in graph["unresolved"]:
        if item["scope"] == "module" and item["package"] in rollups:
            rollups[item["package"]]["unresolved_imports"] += 1
    return rollups


def _package_item(pkg: dict, rollup: dict, *, selected: bool = False) -> dict:
    item = {
        "kind": "package",
        "package": pkg["package"],
        "path": pkg["path"],
        "name": pkg["name"],
        "ecosystem": pkg["ecosystem"],
        "manager": pkg["manager"],
        "workspace": pkg["workspace"],
        "layer": pkg["layer"],
        "layer_basis": pkg["layer_basis"],
        "layer_reason": pkg["layer_reason"],
        "in_degree": pkg["in_degree"],
        "out_degree": pkg["out_degree"],
        "in_cycle": pkg["in_cycle"],
        "basis": pkg["basis"],
        "commit": pkg["commit"],
        **rollup,
    }
    if selected:
        item["selected"] = True
    if len(pkg["manifests"]) > 1:
        item["manifests"] = pkg["manifests"]
    return item


def _package_context_item(pkg: dict) -> dict:
    """Contextual neighbor package node for edges attached to a single selected package."""
    return {
        "kind": "package_context",
        "package": pkg["package"],
        "path": pkg["path"],
        "name": pkg["name"],
        "ecosystem": pkg["ecosystem"],
        "manager": pkg["manager"],
        "workspace": pkg["workspace"],
        "layer": pkg["layer"],
        "layer_basis": pkg["layer_basis"],
        "in_degree": pkg["in_degree"],
        "out_degree": pkg["out_degree"],
        "in_cycle": pkg["in_cycle"],
        "context": True,
        "basis": pkg["basis"],
        "commit": pkg["commit"],
    }


def _module_item(mod: dict) -> dict:
    item = {
        "kind": "module",
        "package": mod["package"],
        "path": mod["path"],
        "language": mod["language"],
        "layer": mod["layer"],
        "layer_basis": mod["layer_basis"],
        "layer_reason": mod["layer_reason"],
        "isolated": mod["isolated"],
        "isolation_status": mod.get("isolation_status", "isolated" if mod["isolated"] else "connected"),
        "in_cycle": mod["in_cycle"],
        "in_degree": mod["in_degree"],
        "out_degree": mod["out_degree"],
        "basis": mod["basis"],
        "commit": mod["commit"],
    }
    if mod.get("observed_isolated") and not mod["isolated"]:
        item["observed_isolated"] = True
    if mod.get("isolation_reason"):
        item["isolation_reason"] = mod["isolation_reason"]
    if mod["limitation"]:
        item["limitation"] = mod["limitation"]
    if mod.get("truncated_imports"):
        item["truncated_imports"] = mod["truncated_imports"]
    if mod.get("truncated_relative_imports"):
        item["truncated_relative_imports"] = mod["truncated_relative_imports"]
    if mod.get("rejected_imports"):
        item["rejected_imports"] = mod["rejected_imports"]
    if mod.get("rejected_relative_imports"):
        item["rejected_relative_imports"] = mod["rejected_relative_imports"]
    return item


def build_report(
    base: dict,
    graph: dict,
    layers: dict,
    *,
    package: str = "",
    head: str = "",
    module_limit: int = PACKAGE_SUMMARY_MODULE_LIMIT,
    edge_limit: int = PACKAGE_SUMMARY_EDGE_LIMIT,
) -> dict:
    """Build an unbudgeted deterministic architecture report with package-first zoom."""
    rollups = _package_rollups(graph)
    all_packages = sorted(graph["packages"])
    cycle_stats = graph.get("cycle_stats", {})
    pkg_stats = cycle_stats.get("package", EMPTY_CYCLE_STATS)
    mod_stats_by_pkg = cycle_stats.get("module_by_package", {})
    context_packages: list[str] = []

    if package:
        level = "module"
        selected_packages = [package]
        pkg_edges = [e for e in graph["package_edges"] if e["source"] == package or e["target"] == package]
        context_packages = sorted(
            {
                node
                for edge in pkg_edges
                for node in (edge["source"], edge["target"])
                if node != package and node in graph["packages"]
            }
        )
        modules = [m for m in graph["modules"].values() if m["package"] == package]
        mod_edges = [e for e in graph["module_edges"] if e["package"] == package]
        cycles = [
            c
            for c in graph["cycles"]
            if (c["scope"] == "module" and c["package"] == package)
            or (c["scope"] == "package" and package in c["nodes"])
        ]
        entries = [e for e in graph["entry_points"] if e["package"] == package]
        unresolved = [u for u in graph["unresolved"] if u["package"] == package]
        mod_commits = {m["path"]: m["commit"] for m in modules}
        layer_summary_items = layer_items(
            layers["module_by_package"].get(package, {}),
            scope="module",
            package=package,
            commits=mod_commits,
            head=head,
        )
        layer_counts = Counter(m["layer"] for m in modules)

        mod_stat = mod_stats_by_pkg.get(package, EMPTY_CYCLE_STATS)
        pkg_in_cycle = bool(graph["packages"][package]["in_cycle"])
        has_cycles = mod_stat["has_cycles"] or pkg_in_cycle
        cyclic_components = mod_stat["cyclic_components"] + (1 if pkg_in_cycle else 0)
        cyclic_nodes = mod_stat["cyclic_nodes"] + (1 if pkg_in_cycle else 0)
        cycle_reasons = set(mod_stat["reasons"])
        if pkg_in_cycle:
            cycle_reasons.update(pkg_stats["reasons"])
    else:
        large_multi = len(all_packages) > 1 and (
            len(graph["modules"]) > module_limit or len(graph["module_edges"]) > edge_limit
        )
        level = "package" if large_multi else "module"
        selected_packages = all_packages
        pkg_edges = list(graph["package_edges"])
        modules = list(graph["modules"].values())
        mod_edges = list(graph["module_edges"])

        has_mod_cycles = any(s["has_cycles"] for s in mod_stats_by_pkg.values())
        has_cycles = pkg_stats["has_cycles"] or has_mod_cycles
        cyclic_components = pkg_stats["cyclic_components"] + sum(
            s["cyclic_components"] for s in mod_stats_by_pkg.values()
        )
        cyclic_nodes = pkg_stats["cyclic_nodes"] + sum(
            s["cyclic_nodes"] for s in mod_stats_by_pkg.values()
        )
        cycle_reasons = set(pkg_stats["reasons"])

        if level == "package":
            cycles = [c for c in graph["cycles"] if c["scope"] == "package"]
            entries = [e for e in graph["entry_points"] if e["scope"] == "package" or e["via"] == "manifest"]
            unresolved = [u for u in graph["unresolved"] if u["scope"] == "package"]
            pkg_commits = {k: v["commit"] for k, v in graph["packages"].items()}
            layer_summary_items = layer_items(
                layers["package"], scope="package", package="", commits=pkg_commits, head=head
            )
            layer_counts = Counter(graph["packages"][k]["layer"] for k in selected_packages)
            if has_mod_cycles:
                cycle_reasons.add("package_overview")
            if any("import_limit" in s["reasons"] for s in mod_stats_by_pkg.values()):
                cycle_reasons.add("import_limit")
            if any("rejected_import" in s["reasons"] for s in mod_stats_by_pkg.values()):
                cycle_reasons.add("rejected_import")
        else:
            cycles = list(graph["cycles"])
            entries = list(graph["entry_points"])
            unresolved = list(graph["unresolved"])
            mod_commits = {m["path"]: m["commit"] for m in modules}
            layer_summary_items = layer_items(
                layers["module_all"], scope="module", package="", commits=mod_commits, head=head
            )
            if len(all_packages) > 1:
                pkg_commits = {k: v["commit"] for k, v in graph["packages"].items()}
                layer_summary_items.extend(
                    layer_items(
                        layers["package"], scope="package", package="", commits=pkg_commits, head=head
                    )
                )
            layer_counts = Counter(m["layer"] for m in modules)
            for stat in mod_stats_by_pkg.values():
                cycle_reasons.update(stat["reasons"])

    items: list[dict] = []
    items.extend(cycles)
    items.extend(unresolved)
    items.extend(entries)
    items.extend(layer_summary_items)
    items.extend(_package_item(graph["packages"][k], rollups[k], selected=bool(package)) for k in selected_packages)
    items.extend(_package_context_item(graph["packages"][k]) for k in context_packages)
    items.extend(pkg_edges)
    if level == "module":
        items.extend(mod_edges)
        items.extend(_module_item(m) for m in sorted(modules, key=lambda m: m["path"]))

    items.sort(key=_item_sort_key)

    sorted_reasons = sorted(cycle_reasons)
    notes = list(graph["notes"])
    if level == "package":
        notes.insert(
            0,
            "Large multi-package graph summarized at package level. Filter with package to inspect modules.",
        )
    if sorted_reasons:
        if "import_limit" in sorted_reasons or "rejected_import" in sorted_reasons:
            notes.append(
                "Cycle analysis is incomplete ("
                + ", ".join(sorted_reasons)
                + "). Omitted Python imports may hide dependencies or cycles outside the parsed graph."
            )
        else:
            notes.append(
                "Cycle examples are incomplete ("
                + ", ".join(sorted_reasons)
                + "). Cycle presence and cyclic node counts come from exact SCC analysis."
            )

    truncated_selected = [
        m for m in modules if m.get("truncated_imports") or m.get("truncated_relative_imports")
    ]
    rejected_selected = [
        m for m in modules if m.get("rejected_imports") or m.get("rejected_relative_imports")
    ]
    result = dict(base)
    if truncated_selected:
        gaps = list(result.get("gaps", []))
        total_abs = sum(m.get("truncated_imports", 0) for m in truncated_selected)
        total_rel = sum(m.get("truncated_relative_imports", 0) for m in truncated_selected)
        parts = []
        if total_abs:
            parts.append(f"{total_abs} absolute")
        if total_rel:
            parts.append(f"{total_rel} relative")
        gap_msg = (
            f"Import parser limit omitted {' and '.join(parts)} Python imports across "
            f"{len(truncated_selected)} module(s); dependency and cycle analysis is incomplete."
        )
        if gap_msg not in gaps:
            gaps.append(gap_msg)
        result["gaps"] = gaps
    if rejected_selected:
        gaps = list(result.get("gaps", []))
        total_rej_abs = sum(m.get("rejected_imports", 0) for m in rejected_selected)
        total_rej_rel = sum(m.get("rejected_relative_imports", 0) for m in rejected_selected)
        parts = []
        if total_rej_abs:
            parts.append(f"{total_rej_abs} absolute")
        if total_rej_rel:
            parts.append(f"{total_rej_rel} relative")
        gap_msg = (
            f"Unsupported or rejected Python imports omitted {' and '.join(parts)} imports across "
            f"{len(rejected_selected)} module(s); dependency and cycle analysis is incomplete."
        )
        if gap_msg not in gaps:
            gaps.append(gap_msg)
        result["gaps"] = gaps
    result["scope"] = {
        **base.get("scope", {}),
        "package": package or None,
        "level": level,
        "languages": sorted({m["language"] for m in modules}) if package else graph["languages"],
    }
    result["packages"] = all_packages
    result["summary"] = {
        "level": level,
        "packages": len(selected_packages),
        "modules": len(modules),
        "package_edges": len(pkg_edges),
        "module_edges": len(mod_edges),
        "has_cycles": has_cycles,
        "cyclic_components": cyclic_components,
        "cyclic_nodes": cyclic_nodes,
        "cycles": len(cycles),
        "cycle_examples": len(cycles),
        "total_cycles": len(graph["cycles"]) if not package else len(cycles),
        "omitted_cycles": 0,
        "cycles_incomplete": bool(sorted_reasons),
        "cycle_truncation_reasons": sorted_reasons,
        "entry_points": len(entries),
        "isolated_modules": sum(1 for m in modules if m["isolated"]),
        "isolation_unknown_modules": sum(1 for m in modules if m.get("isolation_status") == "unknown"),
        "unresolved": len(unresolved),
        "unclassified": layer_counts.get("unclassified", 0),
        "layers": {layer: layer_counts.get(layer, 0) for layer in LAYER_ORDER},
    }
    if truncated_selected:
        result["summary"]["truncated_import_modules"] = len(truncated_selected)
        result["summary"]["truncated_imports"] = sum(m.get("truncated_imports", 0) for m in truncated_selected)
        result["summary"]["truncated_relative_imports"] = sum(
            m.get("truncated_relative_imports", 0) for m in truncated_selected
        )
    if rejected_selected:
        result["summary"]["rejected_import_modules"] = len(rejected_selected)
        result["summary"]["rejected_imports"] = sum(m.get("rejected_imports", 0) for m in rejected_selected)
        result["summary"]["rejected_relative_imports"] = sum(
            m.get("rejected_relative_imports", 0) for m in rejected_selected
        )
    if notes:
        result["notes"] = notes
    result["items"] = items
    return result


def _finalize_cycle_metadata(
    report: dict,
    *,
    has_cycles: bool,
    base_incomplete: bool,
    base_reasons: set[str],
    kept_cycles: int,
    omitted_cycles: int,
    abbreviated_cycles: bool,
) -> dict:
    reasons = set(base_reasons)
    if omitted_cycles > 0 or abbreviated_cycles:
        reasons.add("byte_budget")
    incomplete = base_incomplete or omitted_cycles > 0 or abbreviated_cycles

    out = dict(report)
    if "summary" in out:
        summary = dict(out["summary"])
        summary["cycles"] = kept_cycles
        summary["cycle_examples"] = kept_cycles
        summary["omitted_cycles"] = omitted_cycles
        summary["cycles_incomplete"] = incomplete
        summary["cycle_truncation_reasons"] = sorted(reasons)
        out["summary"] = summary
    else:
        if has_cycles:
            out["has_cycles"] = True
        if omitted_cycles > 0:
            out["omitted_cycles"] = omitted_cycles
        if incomplete:
            out["cycles_incomplete"] = True
            if reasons:
                out["cycle_truncation_reasons"] = sorted(reasons)
    return out


def pack(data: dict, budget: int | None) -> dict:
    """Fit intact architecture items into a UTF-8 byte budget in O(N) incremental byte accounting."""
    rows = list(data.get("items", []))
    if budget is None:
        return dict(data, items=rows, omitted=0)

    summary = data.get("summary") or {}
    has_cycles = bool(summary.get("has_cycles"))
    base_incomplete = bool(summary.get("cycles_incomplete"))
    base_reasons = set(summary.get("cycle_truncation_reasons") or [])
    total_cycles = sum(1 for r in rows if r["kind"] == "cycle")

    # Cache per-item UTF-8 indented byte lengths so no item is serialized more than once.
    cached_sizes: dict[int, int] = {}

    def size_of(idx: int) -> int:
        val = cached_sizes.get(idx)
        if val is None:
            val = _item_bytes(rows[idx])
            cached_sizes[idx] = val
        return val

    current = measurement.get()
    if current is not None:
        base_unbudgeted = _json_size(dict(data, items=[], omitted=0))
        if rows:
            items_total = 4 + size_of(0) + sum(2 + size_of(i) for i in range(1, len(rows)))
        else:
            items_total = 0
        current.before_bytes = base_unbudgeted + items_total

    report = dict(data, items=[], omitted=len(rows))
    if "summary" in report:
        report["summary"] = dict(report["summary"])

    def with_meta(
        base_report: dict,
        items_list: list[dict],
        omitted_count: int,
        kept_c: int,
        abbreviated: bool,
    ) -> dict:
        candidate = dict(base_report, items=items_list, omitted=omitted_count)
        return _finalize_cycle_metadata(
            candidate,
            has_cycles=has_cycles,
            base_incomplete=base_incomplete,
            base_reasons=base_reasons,
            kept_cycles=kept_c,
            omitted_cycles=max(0, total_cycles - kept_c),
            abbreviated_cycles=abbreviated,
        )

    # Trim optional top-level metadata only as needed so the highest-priority record can fit.
    def first_target_fits(base_report: dict) -> bool:
        if not rows:
            return _json_size(with_meta(base_report, [], 0, 0, False)) <= budget
        first_size = size_of(0)
        if rows[0]["kind"] == "cycle":
            env_full = _json_size(with_meta(base_report, [], len(rows) - 1, 1, False))
            if env_full + 4 + first_size <= budget:
                return True
            compact_size = _item_bytes(_abbreviate_cycle(rows[0]))
            env_compact = _json_size(with_meta(base_report, [], len(rows) - 1, 1, True))
            return env_compact + 4 + compact_size <= budget
        env_first = _json_size(with_meta(base_report, [], len(rows) - 1, 0, False))
        return env_first + 4 + first_size <= budget

    for drop_group in (("notes", "packages"), ("scope",), ("summary",)):
        if first_target_fits(report):
            break
        for key in drop_group:
            report.pop(key, None)

    if _json_size(with_meta(report, [], len(rows), 0, False)) > budget:
        report["gaps"] = ["Limited coverage. Inspect the local scan."]

    # Cache empty-items envelope sizes by (digit_len(omitted), kept_cycles, abbreviated_cycles)
    # so non-cycle iterations do O(1) arithmetic with zero repeated serialization.
    env_cache: dict[tuple[int, int, bool], int] = {}

    def envelope_size(omitted_count: int, kept_c: int, abbreviated: bool) -> int:
        key = (len(str(omitted_count)), kept_c, abbreviated)
        cached = env_cache.get(key)
        if cached is None:
            cached = _json_size(with_meta(report, [], omitted_count, kept_c, abbreviated))
            env_cache[key] = cached
        return cached

    kept: list[dict] = []
    items_bytes = 0
    omitted = len(rows)
    kept_cycles = 0
    abbreviated_cycles = False

    for idx, item in enumerate(rows):
        sep = 4 if not kept else 2
        if item["kind"] == "cycle":
            env_full = envelope_size(omitted - 1, kept_cycles + 1, abbreviated_cycles)
            cost = size_of(idx)
            if env_full + items_bytes + sep + cost <= budget:
                kept.append(item)
                items_bytes += sep + cost
                omitted -= 1
                kept_cycles += 1
                continue
            compact = _abbreviate_cycle(item)
            compact_cost = _item_bytes(compact)
            env_compact = envelope_size(omitted - 1, kept_cycles + 1, True)
            if env_compact + items_bytes + sep + compact_cost <= budget:
                kept.append(compact)
                items_bytes += sep + compact_cost
                omitted -= 1
                kept_cycles += 1
                abbreviated_cycles = True
            continue

        env_next = envelope_size(omitted - 1, kept_cycles, abbreviated_cycles)
        remaining = budget - (env_next + items_bytes + sep)
        if remaining < MIN_JSON_ITEM_BYTES:
            break
        cost = size_of(idx)
        if cost <= remaining:
            kept.append(item)
            items_bytes += sep + cost
            omitted -= 1

    return with_meta(report, kept, omitted, kept_cycles, abbreviated_cycles)
