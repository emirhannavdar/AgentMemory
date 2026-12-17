"""Only sanitized package identifiers and relationship types leave a parser."""
import re
from dataclasses import dataclass

from ...secret_filter import SecretDetectedError, reject_secrets
from ..reader import safe

_UNBROKEN_TOKEN_RE = re.compile(r"[A-Za-z0-9]{32,}")


def identifier(value):
    if (
        not isinstance(value, str)
        or not 0 < len(value) <= 128
        or not re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]+", value)
        or ".." in value
        or _UNBROKEN_TOKEN_RE.search(value)
    ):
        return ""
    try:
        reject_secrets(value)
    except SecretDetectedError:
        return ""
    body = value[1:] if value.startswith("@") else value
    chunks = body.split("/")
    segments = [seg for chunk in chunks for seg in re.split(r"[-._]+", chunk) if seg]
    if not 1 <= len(segments) <= 16:
        return ""
    if not all(len(seg) <= 32 and bool(safe(seg, 32)) for seg in segments):
        return ""
    return value


@dataclass(frozen=True)
class Package:
    root: str
    path: str
    name: str
    ecosystem: str
    workspace: str
    manager: str
    references: tuple
