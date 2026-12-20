"""Read a Canvas student offline export, as a ZIP or an already unzipped folder.

Layout, from Canvas's web_zip exporter:

    <name>-<date_time>/index.html
    <name>-<date_time>/viewer/bundle.js
    <name>-<date_time>/viewer/course-data.js     window.COURSE_DATA = {...}
    <name>-<date_time>/viewer/files/...
"""

from __future__ import annotations

import json
import lzma
import os
import re
import stat
import zipfile
import zlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

DATA_FILE = "viewer/course-data.js"
MAX_ENTRIES = 50_000
MAX_TOTAL_BYTES = 20 * 1024**3
MAX_DATA_BYTES = 50 * 1024**2
JUNK = {".DS_Store", "Thumbs.db", "desktop.ini"}


class ImportProblem(Exception):
    """A reason the import cannot happen, written for the student."""


DAMAGED = "the ZIP is damaged or the download did not finish. Download it again from Canvas"
# What zipfile and its decompressors raise for damaged or unusual archives.
BAD_ARCHIVE = (
    zipfile.BadZipFile,
    zlib.error,
    lzma.LZMAError,
    EOFError,
    NotImplementedError,
    RuntimeError,
    ValueError,
)


@dataclass
class Entry:
    path: str  # relative to the folder holding index.html, "/" separated
    size: int
    open: Callable[[], IO[bytes]]


@dataclass
class Export:
    name: str  # the export's own folder or file name, which carries its date
    entries: list[Entry]
    data: dict[str, Any]


def _junk(parts: list[str]) -> bool:
    return "__MACOSX" in parts or parts[-1] in JUNK or parts[-1].startswith("._")


def _check_path(name: str) -> list[str]:
    parts = name.rstrip("/").split("/")
    if (
        "\\" in name
        or name.startswith("/")
        or re.match(r"^[A-Za-z]:", name)
        or any(part in {"", ".", ".."} for part in parts)
        or any(ord(c) < 32 or ord(c) == 127 for c in name)
    ):
        raise ImportProblem(f"the file contains an unsafe path ({name!r})")
    return parts


def _wrong_kind(names: list[str]) -> str:
    last = {name.rsplit("/", 1)[-1] for name in names}
    if "imsmanifest.xml" in last:
        return (
            "this is a course backup for instructors (IMSCC), not the offline export. "
            "In Canvas, open Modules and click Export Course Content"
        )
    if "mimetype" in last and any(n.endswith((".opf", ".xhtml")) for n in names):
        return (
            "this is an ePub file, not the offline export. "
            "In Canvas, open Modules and click Export Course Content"
        )
    return (
        "this is not a Canvas offline course export (it has no index.html with "
        "viewer/course-data.js). In Canvas, open Modules and click Export Course Content"
    )


def _find_root(names: list[str]) -> str:
    """The prefix holding both index.html and the course data: '' or 'folder/'."""
    present = set(names)
    roots = [
        name[: -len(DATA_FILE)]
        for name in names
        if name == DATA_FILE or name.endswith("/" + DATA_FILE)
    ]
    roots = [root for root in roots if root + "index.html" in present]
    if not roots:
        raise ImportProblem(_wrong_kind(names))
    if len(roots) > 1:
        raise ImportProblem("it holds more than one course export; import them one at a time")
    return roots[0]


def _parse_data(entry: Entry) -> dict[str, Any]:
    if entry.size > MAX_DATA_BYTES:
        raise ImportProblem("the course data file is unreasonably large")
    with entry.open() as stream:
        raw = stream.read(MAX_DATA_BYTES + 1)
    # The file is a script. It is read as data and never run.
    text = raw.decode("utf-8-sig", errors="replace").strip()
    match = re.match(r"window\.COURSE_DATA\s*=\s*", text)
    try:
        if not match:
            raise ValueError
        data = json.loads(text[match.end() :].rstrip().rstrip(";"))
        if not isinstance(data, dict) or not isinstance(data.get("modules"), list):
            raise TypeError
    except (ValueError, TypeError, RecursionError):
        raise ImportProblem(
            "the course data inside is damaged or in a format this version does not know"
        ) from None
    return data


def _build(name: str, found: list[tuple[list[str], int, Callable[[], IO[bytes]]]]) -> Export:
    if len(found) > MAX_ENTRIES:
        raise ImportProblem("it holds far more files than a course export should")
    if sum(size for _, size, _ in found) > MAX_TOTAL_BYTES:
        raise ImportProblem("it unpacks to more than 20 GB")
    names = ["/".join(parts) for parts, _, _ in found]
    if len(set(names)) != len(names):
        raise ImportProblem("it lists the same file twice")
    root = _find_root(names)
    entries = [
        Entry(path[len(root) :], size, opener)
        for path, (_, size, opener) in zip(names, found)
        if path.startswith(root)
    ]
    data = _parse_data(next(e for e in entries if e.path == DATA_FILE))
    return Export(root.rstrip("/") or name, entries, data)


def _zip_entries(archive: zipfile.ZipFile) -> list[tuple[list[str], int, Callable]]:
    found = []
    for info in archive.infolist():
        parts = _check_path(info.filename)
        if info.is_dir() or _junk(parts):
            continue
        if stat.S_ISLNK(info.external_attr >> 16):
            raise ImportProblem("it contains a link, which a course export never does")
        if info.flag_bits & 0x1:
            raise ImportProblem("it is password protected")
        found.append((parts, info.file_size, lambda i=info: archive.open(i)))
    return found


def _is_link(path: str) -> bool:
    """A symbolic link, or on Windows a junction or other reparse point."""
    info = os.lstat(path)
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def _folder_entries(folder: Path) -> list[tuple[list[str], int, Callable]]:
    found = []
    for directory, subfolders, files in os.walk(folder, followlinks=False):
        for name in subfolders + files:
            if _is_link(os.path.join(directory, name)):
                raise ImportProblem("the folder contains a link, which a course export never does")
        for name in files:
            path = Path(directory) / name
            parts = list(path.relative_to(folder).parts)
            if _junk(parts):
                continue
            if not path.is_file():
                raise ImportProblem(f"{name!r} is not a regular file")
            found.append((parts, path.stat().st_size, lambda p=path: p.open("rb")))
        if len(found) > MAX_ENTRIES:
            break
    return found


@contextmanager
def open_export(source: Path) -> Iterator[Export]:
    if source.is_dir():
        yield _build(source.name, _folder_entries(source))
        return
    if not source.is_file():
        raise ImportProblem(f"there is no file or folder at {source}")
    if source.suffix.lower() == ".imscc":
        raise ImportProblem(_wrong_kind(["imsmanifest.xml"]))
    if source.suffix.lower() == ".epub":
        raise ImportProblem(_wrong_kind(["mimetype", "content.opf"]))
    if source.suffix.lower() != ".zip" and not zipfile.is_zipfile(source):
        raise ImportProblem(
            f"{source.name!r} is not an export. Choose the downloaded ZIP file, "
            "or the whole folder it unzips into, not a file inside it"
        )
    try:
        with zipfile.ZipFile(source) as archive:
            yield _build(source.stem, _zip_entries(archive))
    except BAD_ARCHIVE:
        raise ImportProblem(DAMAGED) from None


def looks_like_export(path: Path) -> bool:
    """Cheap check used to offer files from the Downloads folder."""
    try:
        if path.is_dir():
            return any(
                (base / "index.html").is_file() and (base / DATA_FILE).is_file()
                for base in [path, *(p for p in path.iterdir() if p.is_dir())]
            )
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as archive:
                return any(name.endswith(DATA_FILE) for name in archive.namelist())
    except (OSError, *BAD_ARCHIVE):
        return False
    return False
