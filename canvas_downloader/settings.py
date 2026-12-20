"""The one thing remembered between runs: where courses are kept."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

FOLDER_NAME = "Canvas Course Downloader"


def settings_file() -> Path:
    override = os.environ.get("CANVAS_DOWNLOADER_SETTINGS")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "canvas-course-downloader" / "settings.json"


def downloads() -> Path:
    """The Downloads folder, which Linux desktops may name in another language."""
    if sys.platform.startswith("linux"):
        config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        try:
            text = (config / "user-dirs.dirs").read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            text = ""
        match = re.search(r'^XDG_DOWNLOAD_DIR="([^"]+)"', text, re.MULTILINE)
        if match:
            folder = Path(match[1].replace("$HOME", str(Path.home())))
            if folder.is_absolute() and folder != Path.home():
                return folder
    return Path.home() / "Downloads"


def default_folder() -> Path:
    return downloads() / FOLDER_NAME


def saved_folder() -> Path | None:
    try:
        folder = json.loads(settings_file().read_text(encoding="utf-8"))["folder"]
        return Path(folder) if isinstance(folder, str) and folder else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_folder(folder: Path) -> None:
    path = settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"folder": str(folder)}, indent=2), encoding="utf-8")
