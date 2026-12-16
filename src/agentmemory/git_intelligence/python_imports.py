"""Resolve relative Python import evidence against the scanned file inventory."""

from pathlib import PurePosixPath


def _relative_candidates(
    path: str, package: str, level: int, dotted: str, python_packages: dict[str, str],
) -> list[str]:
    """Look up exact paths rather than recasting a relative import as a suffix."""
    if level < 1:
        return []
    root = PurePosixPath(package)
    parent = PurePosixPath(path).parent
    if not parent.is_relative_to(root):
        return []

    def initializer(directory):
        return python_packages.get(str(directory / "__init__.py")) == package

    # An unmarked src directory is a source root, not an extra package segment.
    src = root / "src"
    if parent.is_relative_to(src) and not initializer(src):
        root = src
    up = level - 1
    if up > len(parent.relative_to(root).parts):
        return []
    target_parent = parent.parents[up - 1] if up else parent
    if target_parent == root and not initializer(root):
        return []
    target = target_parent.joinpath(*dotted.split("."))
    paths = (str(target.with_suffix(".py")), str(target / "__init__.py"))
    return [candidate for candidate in paths if python_packages.get(candidate) == package]


def relative_targets(path, package, evidence, python_packages):
    """Yield each display name and its exact candidates, including unresolved names."""
    # For `from .foo import bar`, bar may be an attribute. For
    # `from . import bar`, bar is the only possible submodule name.
    refs = {(ref["level"], ref["module"] or ref["name"]) for ref in evidence}
    for level, dotted in sorted(refs):
        if dotted != "*":
            yield "." * level + dotted, _relative_candidates(path, package, level, dotted, python_packages)
