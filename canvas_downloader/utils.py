"""Filename sanitization and path safety."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10)
}


def safe_name(value: object, fallback: str = "untitled", limit: int = 150) -> str:
    """Sanitize one filename/folder component for Windows, macOS and Linux."""
    name = unicodedata.normalize("NFKC", str(value or "")).strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]', "_", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    if name in {"", ".", ".."}:
        name = fallback
    if name.split(".", 1)[0].upper() in RESERVED:
        name = "_" + name
    return name[:limit].rstrip(" .") or fallback


def under_root(root: Path, *parts: str) -> Path:
    """Join sanitized parts under root, refusing any path that escapes it."""
    root = root.resolve()
    result = root.joinpath(*(safe_name(p) for p in parts)).resolve()
    if result != root and root not in result.parents:
        raise ValueError("Refusing to write outside the output directory")
    return result
