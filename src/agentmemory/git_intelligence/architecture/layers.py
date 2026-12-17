"""Conservative graph-based layer inference. Never infer layers from directory names."""

from collections import defaultdict

LAYER_ORDER = ("entry", "intermediate", "foundation", "unclassified")
LAYER_REASONS = {
    "entry": "Has outgoing internal dependencies and no internal dependents.",
    "intermediate": "Both depends on and is depended on by other internal nodes.",
    "foundation": "Depended on by internal nodes with no outgoing internal dependencies.",
    "unclassified": "No unambiguous acyclic dependency position; directory names are not used to infer layers.",
}
MAX_LAYER_MEMBERS = 12


def classify_node(node: dict, *, scope: str) -> tuple[str, str]:
    """Classify one node strictly from directed dependency topology."""
    if node["in_cycle"]:
        return "unclassified", "Participates in a dependency cycle; strict layer order is ambiguous."
    incoming = node["in_degree"]
    outgoing = node["out_degree"]
    if scope == "module" and node.get("package_import_truncated"):
        if incoming == 0 and outgoing == 0:
            return (
                "unclassified",
                "Incomplete Python import parsing in this package may hide incoming or outgoing edges; isolation and layer cannot be verified.",
            )
        return (
            "unclassified",
            "Incomplete Python import parsing in this package may hide incoming edges, outgoing edges, or cycles; inferred layer withheld.",
        )
    if incoming == 0 and outgoing == 0:
        if scope == "module" and node.get("language") in {"JavaScript", "TypeScript"}:
            return (
                "unclassified",
                "JavaScript/TypeScript file-level imports are not parsed statically; layer cannot be inferred.",
            )
        return (
            "unclassified",
            "No resolved internal dependency edges; directory names are not used to infer layers.",
        )
    if incoming == 0 and outgoing > 0:
        return "entry", LAYER_REASONS["entry"]
    if incoming > 0 and outgoing == 0:
        return "foundation", LAYER_REASONS["foundation"]
    return "intermediate", LAYER_REASONS["intermediate"]


def infer_layers(graph: dict) -> dict:
    """Annotate package and module nodes with inferred layers and return layer summaries."""
    package_layers: dict[str, list[str]] = defaultdict(list)
    for pkg_root in sorted(graph["packages"]):
        pkg = graph["packages"][pkg_root]
        layer, reason = classify_node(pkg, scope="package")
        pkg["layer"] = layer
        pkg["layer_basis"] = "inferred"
        pkg["layer_reason"] = reason
        package_layers[layer].append(pkg_root)

    module_layers_by_pkg: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    module_layers_all: dict[str, list[str]] = defaultdict(list)
    for path in sorted(graph["modules"]):
        mod = graph["modules"][path]
        layer, reason = classify_node(mod, scope="module")
        mod["layer"] = layer
        mod["layer_basis"] = "inferred"
        mod["layer_reason"] = reason
        module_layers_by_pkg[mod["package"]][layer].append(path)
        module_layers_all[layer].append(path)

    return {
        "package": {layer: sorted(package_layers.get(layer, [])) for layer in LAYER_ORDER},
        "module_all": {layer: sorted(module_layers_all.get(layer, [])) for layer in LAYER_ORDER},
        "module_by_package": {
            pkg: {layer: sorted(groups.get(layer, [])) for layer in LAYER_ORDER}
            for pkg, groups in sorted(module_layers_by_pkg.items())
        },
    }


def layer_items(
    groups: dict[str, list[str]],
    *,
    scope: str,
    package: str,
    commits: dict[str, str],
    head: str,
) -> list[dict]:
    """Emit compact, deterministic layer summary items with bounded member previews."""
    items: list[dict] = []
    for layer in LAYER_ORDER:
        members = groups.get(layer, [])
        if not members:
            continue
        item = {
            "kind": "layer",
            "scope": scope,
            "layer": layer,
            "package": package,
            "count": len(members),
            "members": members[:MAX_LAYER_MEMBERS],
            "basis": "inferred",
            "commit": commits.get(members[0], head),
            "reason": LAYER_REASONS[layer],
        }
        if len(members) > MAX_LAYER_MEMBERS:
            item["more_members"] = len(members) - MAX_LAYER_MEMBERS
        items.append(item)
    return items
