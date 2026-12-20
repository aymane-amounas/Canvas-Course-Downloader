"""The central folder: one folder per course, one folder per export of it."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .export import DATA_FILE, Export, ImportProblem, open_export
from .utils import RESERVED, safe_name

MARKER = "course.json"
STAGING = ".importing-"
LOCK = ".lock"


@dataclass
class Result:
    title: str
    folder: Path
    already: bool = False
    files: int = 0
    locked: int = 0
    online: int = 0
    missing: list[str] = field(default_factory=list)
    unsaved: list[str] = field(default_factory=list)

    @property
    def index(self) -> Path:
        return self.folder / "index.html"


def _windows_unsafe(part: str) -> bool:
    return (
        bool(re.search(r'[<>:"|?*]', part))
        or part.endswith((".", " "))
        or part.split(".", 1)[0].upper() in RESERVED
    )


def _extract(export: Export, target: Path) -> tuple[str, list[str], set[str]]:
    """Copy every file, never over another. Returns a fingerprint of what the
    export holds, why files could not be stored, and which ones."""
    digests, unsaved, skipped = [], [], set()
    for entry in export.entries:
        parts = entry.path.split("/")
        digest = hashlib.sha256()
        out = None
        try:
            if os.name == "nt" and any(map(_windows_unsafe, parts)):
                raise OSError("name not allowed on Windows")
            destination = target.joinpath(*parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            out = destination.open("xb")
        except FileExistsError:
            unsaved.append(f"{entry.path} (another file or folder already has that name)")
        except OSError as exc:
            unsaved.append(f"{entry.path} ({exc.strerror or exc})")
        if not out:
            skipped.add(entry.path)
        try:
            with entry.open() as stream:
                while chunk := stream.read(1024 * 1024):
                    digest.update(chunk)
                    if out:
                        out.write(chunk)
        finally:
            if out:
                out.close()
        digests.append(f"{entry.path}\0{digest.hexdigest()}")
    needed = {"index.html", DATA_FILE, "viewer/bundle.js"}
    lost = [u for u in unsaved if u.split(" (")[0] in needed]
    if lost:
        raise ImportProblem(f"this computer could not store {', '.join(lost)}")
    fingerprint = hashlib.sha256("\n".join(sorted(digests)).encode()).hexdigest()
    return fingerprint, unsaved, skipped


def _walk_tree(nodes: Any, prefix: str = "") -> list[tuple[str, Any]]:
    files = []
    for node in nodes if isinstance(nodes, list) else []:
        if not isinstance(node, dict) or not isinstance(node.get("name"), str):
            continue
        path = prefix + node["name"]
        if node.get("type") == "folder":
            files += _walk_tree(node.get("files"), path + "/")
        else:
            files.append((path, node.get("size")))
    return files


def _items(data: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        item
        for module in data["modules"]
        if isinstance(module, dict)
        for item in (module.get("items") if isinstance(module.get("items"), list) else [])
        if isinstance(item, dict)
    ]


def _inspect(result: Result, data: dict[str, Any], folder: Path, export: Export) -> None:
    """Compare what the course data lists with what is on disk."""
    base = folder / "viewer" / "files"
    present = {e.path for e in export.entries}
    result.files = sum(1 for path in present if path.startswith("viewer/files/"))
    for path, size in _walk_tree(data.get("files")):
        if ".." in path.split("/"):
            continue
        try:
            actual = (base / path).stat().st_size
        except (OSError, ValueError):
            result.missing.append(path)
            continue
        if isinstance(size, int) and actual != size:
            result.missing.append(f"{path} (incomplete)")
    items = _items(data)
    result.locked = sum(1 for item in items if item.get("locked"))
    result.online = sum(
        1 for item in items if item.get("type") in ("ExternalUrl", "ContextExternalTool")
    )


def _export_date(export: Export, source: Path) -> str:
    match = re.search(r"(\d{4}-[A-Z][a-z]{2}-\d{2})_(\d{2})-(\d{2})-\d{2}", export.name)
    if match:
        try:
            day = dt.datetime.strptime(match[1], "%Y-%b-%d")
            return f"{day:%Y-%m-%d} {match[2]}.{match[3]}"
        except ValueError:
            pass
    return f"{dt.datetime.fromtimestamp(source.stat().st_mtime):%Y-%m-%d %H.%M}"


def _read_marker(folder: Path) -> dict[str, Any] | None:
    try:
        marker = json.loads((folder / MARKER).read_text(encoding="utf-8"))
        if isinstance(marker.get("imports"), list) and isinstance(marker.get("modules"), list):
            return marker
    except (OSError, ValueError, AttributeError):
        pass
    return None


def _course_folder(root: Path, title: str, modules: list[str]) -> tuple[Path, dict[str, Any]]:
    """The folder for this course. Two courses may share a title, so the module
    ids say whether an existing folder is the same one."""
    name = safe_name(title, "Course", 60)
    number = 1
    while True:
        label = name if number == 1 else f"{name} ({number})"
        folder = root / safe_name(label)
        empty = folder.is_dir() and not folder.is_symlink() and not any(folder.iterdir())
        if empty or (not folder.exists() and not folder.is_symlink()):
            return folder, {"title": title, "modules": modules, "imports": []}
        marker = None if folder.is_symlink() else _read_marker(folder)
        if marker and marker.get("title") == title:
            known = set(marker["modules"])
            if known & set(modules) or (not known and not modules):
                marker["modules"] = sorted(known | set(modules))
                return folder, marker
        number += 1


def check_writable(root: Path) -> None:
    try:
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=root):
            pass
    except OSError as exc:
        raise ImportProblem(f"cannot write to {root}: {exc.strerror or exc}") from None


@contextmanager
def _locked(root: Path) -> Iterator[None]:
    """One import at a time chooses a course folder and records itself in it."""
    with (root / LOCK).open("a+b") as handle:
        if sys.platform == "win32":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX)
            yield


def _intact(folder: Path, export: Export, skipped: set[str]) -> bool:
    """Whether a saved copy still has every file this export would give it."""
    for entry in export.entries:
        if entry.path in skipped:
            continue
        try:
            if folder.joinpath(*entry.path.split("/")).stat().st_size != entry.size:
                return False
        except OSError:
            return False
    return True


def _clear_stale(root: Path) -> None:
    """Leftovers of imports killed more than a day ago."""
    for folder in root.glob(STAGING + "*"):
        if not folder.is_symlink() and time.time() - folder.stat().st_mtime > 86_400:
            shutil.rmtree(folder, ignore_errors=True)


def _place(
    export: Export,
    source: Path,
    root: Path,
    staging: Path,
    title: str,
    modules: list[str],
    fingerprint: str,
    unsaved: list[str],
    skipped: set[str],
) -> Result:
    course, marker = _course_folder(root, title, modules)
    marker["imports"] = [i for i in marker["imports"] if (course / str(i.get("folder"))).is_dir()]
    for earlier in marker["imports"]:
        folder = course / str(earlier.get("folder"))
        # A copy that lost files is not a duplicate: import the export again.
        if earlier.get("fingerprint") == fingerprint and _intact(folder, export, skipped):
            result = Result(title, folder, already=True)
            _inspect(result, export.data, folder, export)
            return result
    date = _export_date(export, source)
    label, number = date, 1
    while (course / label).exists():
        number += 1
        label = f"{date} ({number})"
    course.mkdir(parents=True, exist_ok=True)
    final = course / label
    # mkdtemp is private to this user; give the course normal permissions.
    mask = os.umask(0)
    os.umask(mask)
    staging.chmod(0o777 & ~mask)
    # Recorded first: a record without a folder is dropped next time, while a
    # folder without a record would be orphaned.
    marker["imports"].append({"folder": label, "fingerprint": fingerprint})
    temporary = course / (MARKER + ".tmp")
    temporary.write_text(json.dumps(marker, indent=2), encoding="utf-8")
    os.replace(temporary, course / MARKER)
    staging.rename(final)
    result = Result(title, final, unsaved=unsaved)
    _inspect(result, export.data, final, export)
    if os.name == "nt":
        result.unsaved += [
            f"{e.path} (path too long for Windows to open)"
            for e in export.entries
            if len(str(final.joinpath(*e.path.split("/")))) >= 260
        ]
    return result


def import_course(source: Path, root: Path) -> Result:
    source, root = source.resolve(), root.expanduser().resolve()
    if source == root or root in source.parents or (source.is_dir() and source in root.parents):
        raise ImportProblem("choose the downloaded export, not the course folder or its parent")
    check_writable(root)
    _clear_stale(root)
    with open_export(source) as export:
        size = sum(entry.size for entry in export.entries)
        if size > shutil.disk_usage(root).free:
            raise ImportProblem(f"not enough free disk space ({size / 1e9:.1f} GB needed)")
        title = str(export.data.get("title") or "Course")
        title = title.encode("utf-8", "replace").decode("utf-8")
        modules = sorted(
            str(m.get("id", m.get("exportId")))
            for m in export.data["modules"]
            if isinstance(m, dict) and (m.get("id") or m.get("exportId"))
        )
        staging = Path(tempfile.mkdtemp(prefix=STAGING, dir=root))
        try:
            fingerprint, unsaved, skipped = _extract(export, staging)
            with _locked(root):
                return _place(
                    export, source, root, staging, title, modules, fingerprint, unsaved, skipped
                )
        finally:
            shutil.rmtree(staging, ignore_errors=True)
