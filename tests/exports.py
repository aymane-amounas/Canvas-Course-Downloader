"""Synthetic student exports laid out like Canvas's web_zip exporter writes them."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

STAMP = "2026-Dec-20_14-05-09-123"


def course_data(title="Introduction to Computer Science", module_ids=(11, 12), files=None):
    files = files if files is not None else {"Slides/week1.txt": "hello", "syllabus.txt": "welcome"}
    tree: list = []
    for path, content in files.items():
        nodes = tree
        *folders, name = path.split("/")
        for folder in folders:
            match = next((n for n in nodes if n["name"] == folder), None)
            if not match:
                match = {"type": "folder", "name": folder, "size": None, "files": []}
                nodes.append(match)
            nodes = match["files"]
        nodes.append({"type": "file", "name": name, "size": len(content.encode()), "files": None})
    items = [
        {"id": 1, "title": "Syllabus", "type": "Attachment", "locked": False},
        {"id": 2, "title": "Exam solutions", "type": "Assignment", "locked": True},
        {"id": 3, "title": "Video", "type": "ExternalUrl", "locked": False},
    ]
    modules = [
        {"id": i, "name": f"Week {n}", "items": items if n == 1 else []}
        for n, i in enumerate(module_ids, 1)
    ]
    return {"title": title, "modules": modules, "files": tree}, files


def members(title="Introduction to Computer Science", stamp=STAMP, **kwargs) -> dict[str, str]:
    data, files = course_data(title, **kwargs)
    root = f"{title}-{stamp}/"
    out = {
        root + "index.html": '<html><body><div id="app"></div></body></html>',
        root + "viewer/bundle.js": "/* viewer */",
        root + "viewer/course-data.js": "window.COURSE_DATA = " + json.dumps(data),
    }
    out.update({f"{root}viewer/files/{path}": content for path, content in files.items()})
    return out


def write_zip(path: Path, content: dict[str, str]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, body in content.items():
            archive.writestr(name, body)
    return path
