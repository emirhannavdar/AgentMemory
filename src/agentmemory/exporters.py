"""Local decision export formats and versioned, data-only template plugins."""

import hashlib
import json
import os
import re
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import indent

from .plugins.loader import parse, read_file, template_renderer
from .secret_filter import reject_secrets

PORTABLE_FORMAT = "agentmemory-portable"
PORTABLE_SCHEMA_VERSION = 1
PORTABLE_INTEGRITY_NOTE = (
    "Detects accidental corruption; does not prove authorship or authenticity."
)


class Format(str, Enum):
    markdown = "markdown"
    jsonl = "jsonl"
    portable = "portable"


Record = dict[str, int | str]
Renderer = Callable[[Record], str]


def _markdown(record: Record) -> str:
    title = " ".join(str(record["title"]).split())
    title = re.sub(r"([^\w\s])", r"\\\1", title)
    body = indent(str(record["body"]), "    ")
    return f"## Decision {record['id']} — {title}\n\n{body}\n"


def _jsonl(record: Record) -> str:
    return json.dumps(record, ensure_ascii=False)


def renderer(output_format: Format | None, plugin: Path | None) -> Renderer:
    if plugin is not None:
        if output_format is not None:
            raise ValueError("Choose either --format or --plugin.")
        return template_renderer(parse(read_file(plugin)))
    return _jsonl if output_format == Format.jsonl else _markdown


def export_lines(records: Iterable[Record], render: Renderer) -> Iterable[str]:
    for record in records:
        reject_secrets(str(record["title"]), str(record["body"]))
        output = render(record)
        reject_secrets(output)
        yield output + "\n"


def write_export(destination: Path, records: Iterable[Record], render: Renderer) -> int:
    """Publish a complete UTF-8 snapshot without replacing an existing destination."""
    count = 0
    with TemporaryDirectory(dir=destination.parent, prefix=".agentmemory-") as staging:
        draft = Path(staging) / "export"
        draft.touch(mode=0o600, exist_ok=False)
        with draft.open("w", encoding="utf-8", newline="\n") as stream:
            for line in export_lines(records, render):
                stream.write(line)
                count += 1
        if count:
            os.link(draft, destination)
    return count


def compute_portable_digest(records: dict[str, list[dict]]) -> str:
    """Return a deterministic SHA-256 hex digest over the portable schema header and records."""
    canonical = json.dumps(
        {
            "format": PORTABLE_FORMAT,
            "schema_version": PORTABLE_SCHEMA_VERSION,
            "records": records,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def write_portable_export(
    destination: Path,
    decisions: Iterable[dict],
    errors: Iterable[dict],
) -> dict[str, int | str]:
    """Publish a versioned, integrity-checked portable JSON bundle without replacing an existing file."""
    if destination.is_symlink():
        raise FileExistsError("Refusing to write through a symlink.")

    clean_decisions: list[dict[str, str | None]] = []
    for item in decisions:
        title = str(item["title"])
        body = str(item["body"])
        d_key = item.get("decision_key")
        d_val = item.get("decision_value")
        fields = [title, body]
        if d_key is not None:
            fields.append(str(d_key))
        if d_val is not None:
            fields.append(str(d_val))
        reject_secrets(*fields)
        clean_decisions.append(
            {
                "title": title,
                "body": body,
                "decision_key": str(d_key) if d_key is not None else None,
                "decision_value": str(d_val) if d_val is not None else None,
            }
        )

    clean_errors: list[dict[str, str]] = []
    for item in errors:
        err_text = str(item["error"])
        sol_text = str(item["solution"])
        reject_secrets(err_text, sol_text)
        clean_errors.append({"error": err_text, "solution": sol_text})

    records = {"decisions": clean_decisions, "errors": clean_errors}
    digest = compute_portable_digest(records)
    if not clean_decisions and not clean_errors:
        return {"decisions": 0, "errors": 0, "digest": digest}

    payload = {
        "format": PORTABLE_FORMAT,
        "schema_version": PORTABLE_SCHEMA_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "records": records,
        "integrity": {
            "algorithm": "sha256",
            "digest": digest,
            "note": PORTABLE_INTEGRITY_NOTE,
        },
    }
    serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    reject_secrets(serialized)

    with TemporaryDirectory(dir=destination.parent, prefix=".agentmemory-") as staging:
        draft = Path(staging) / "portable.json"
        draft.touch(mode=0o600, exist_ok=False)
        with draft.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(serialized)
        os.link(draft, destination)
    return {"decisions": len(clean_decisions), "errors": len(clean_errors), "digest": digest}
