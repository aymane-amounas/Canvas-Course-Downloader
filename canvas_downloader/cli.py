"""Command line: guided import, import, open and folder."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import shlex
import signal
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

from . import __version__, settings
from .export import ImportProblem, looks_like_export
from .library import Result, check_writable, import_course

MAX_LISTED = 9
HOW_TO_EXPORT = (
    "To get an export: in Canvas open the course, click Modules, then "
    "Export Course Content, and download the file."
)


def clean(text: str) -> str:
    """Course and file names come from outside: keep them from steering the terminal."""
    return "".join(c if c.isprintable() else "?" for c in text)


def say(text: str = "") -> None:
    encoding = sys.stdout.encoding or "utf-8"
    print(text.encode(encoding, "replace").decode(encoding))


def open_path(path: Path) -> None:
    """Show a folder in the file manager, or a page in the browser."""
    try:
        if path.suffix == ".html":
            webbrowser.open(path.as_uri())
        elif sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            opener = "open" if sys.platform == "darwin" else "xdg-open"
            subprocess.run([opener, str(path)], check=False)
    except OSError as exc:
        say(f"Could not open it automatically ({exc}). Open it yourself: {path}")


def _expand(text: str) -> Path:
    try:
        return Path(text).expanduser()
    except RuntimeError:  # "~someone" who is not a user here
        return Path(text)


def typed_path(answer: str) -> Path:
    """A path typed or dragged into the terminal, which may add quotes or backslashes."""
    text = answer.strip()
    if _expand(text).exists():
        return _expand(text)
    if len(text) > 1 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1]
    elif os.name != "nt":
        try:
            parts = shlex.split(text)
            if len(parts) == 1:
                text = parts[0]
        except ValueError:
            pass
    return _expand(text)


def found_exports(exclude: Path) -> list[Path]:
    candidates = []
    try:
        entries = list(settings.downloads().iterdir())
    except OSError:
        return []
    for path in entries:
        # One unreadable entry must not hide the others.
        try:
            if path.resolve() != exclude.resolve() and (
                path.is_dir() or path.suffix.lower() == ".zip"
            ):
                candidates.append((path.stat().st_mtime, path))
        except (OSError, RuntimeError):
            continue
    candidates.sort(reverse=True)
    found = []
    for _, path in candidates:
        if looks_like_export(path):
            found.append(path)
            if len(found) == MAX_LISTED:
                break
    return found


def folder_or_default() -> Path:
    return settings.saved_folder() or settings.default_folder()


def use_folder(folder: Path) -> Path:
    folder = _expand(str(folder))
    if not folder.is_absolute():
        folder = Path.home() / folder
    folder = folder.resolve()
    downloads = settings.downloads().resolve()
    if folder == downloads or folder in downloads.parents:
        raise ImportProblem(
            f"choose a folder of its own, not {folder}, for example {settings.default_folder()}"
        )
    check_writable(folder)
    settings.save_folder(folder)
    return folder


def report(result: Result) -> None:
    say()
    if result.already:
        say(f"Already imported: {clean(result.title)}. Nothing was changed.")
    else:
        say(f"Imported: {clean(result.title)} ({result.files} course files)")
    say(f"Folder:  {result.folder}")
    say(f"Open:    {result.index}")
    notes = []
    if result.locked:
        notes.append(f"{result.locked} item(s) were locked in Canvas and are not included.")
    if result.online:
        notes.append(f"{result.online} link(s) or tool(s) need an internet connection.")
    for label, names in (
        ("listed by Canvas but missing or incomplete", result.missing),
        ("could not be saved on this computer", result.unsaved),
    ):
        if names:
            notes.append(f"{len(names)} file(s) {label}:")
            notes += [f"  {clean(name)}" for name in names[:10]]
            if len(names) > 10:
                notes.append(f"  and {len(names) - 10} more")
    if notes:
        say()
        for note in notes:
            say(f"- {note}" if not note.startswith("  ") else note)
    say()
    say("This is a copy of the course as it was when you exported it, not a full backup.")


def guided() -> int:
    say("Canvas Course Downloader")
    say("Keeps the courses you export from Canvas in one folder. No login needed.")
    folder = settings.saved_folder()
    if folder is None:
        default = settings.default_folder()
        say()
        say("Where should your courses be saved?")
        while folder is None:
            answer = input(
                f"Press Enter for {default}\nor type another folder (q to quit): "
            ).strip()
            if answer.lower() in ("q", "quit"):
                say("Nothing imported.")
                return 0
            if answer.lower() in ("n", "no"):
                say("Type the folder you want instead.")
                continue
            yes = answer.lower() in ("", "y", "yes")
            try:
                folder = use_folder(default if yes else typed_path(answer))
            except ImportProblem as problem:
                say(f"Cannot use that folder: {clean(str(problem))}.")
    else:
        check_writable(folder)
    say()
    say(f"Courses are saved in: {folder}")
    exports = found_exports(folder)
    if exports:
        say()
        say("Canvas exports found in your Downloads folder, newest first:")
        for number, path in enumerate(exports, 1):
            when = dt.datetime.fromtimestamp(path.stat().st_mtime)
            say(f"  {number}. {clean(path.name)}  ({when:%d %b %H:%M})")
        prompt = "\nType a number, or drag a file here, then press Enter (q to quit): "
    else:
        say()
        say("No Canvas export found in your Downloads folder.")
        say(HOW_TO_EXPORT)
        prompt = "\nDrag the export here and press Enter (q to quit): "
    while True:
        answer = input(prompt).strip()
        if answer.lower() in ("", "q", "quit"):
            say("Nothing imported.")
            return 0
        if answer.isdigit() and 1 <= int(answer) <= len(exports):
            source = exports[int(answer) - 1]
        else:
            source = typed_path(answer)
        try:
            result = import_course(source, folder)
            break
        except ImportProblem as problem:
            say(f"Could not import: {clean(str(problem))}. Nothing was saved.")
    report(result)
    if input("\nOpen the course now? [Y/n] ").strip().lower() in ("", "y", "yes"):
        open_path(result.index)
    return 0


def _interrupt(*_: object) -> None:
    raise KeyboardInterrupt


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="canvas-downloader",
        description="Keep Canvas offline course exports in one folder. Run without "
        "arguments to be guided. It does not sign in to Canvas.",
        epilog=HOW_TO_EXPORT,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")
    add = commands.add_parser("import", help="import one export (ZIP or unzipped folder)")
    add.add_argument("path")
    commands.add_parser("open", help="open the folder that holds your courses")
    where = commands.add_parser("folder", help="show or change that folder")
    where.add_argument("path", nargs="?")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # Closing the terminal should clean up like Ctrl-C does.
    for name in ("SIGTERM", "SIGHUP"):
        if hasattr(signal, name) and threading.current_thread() is threading.main_thread():
            signal.signal(getattr(signal, name), _interrupt)
    try:
        if args.command == "import":
            report(import_course(typed_path(args.path), folder_or_default()))
        elif args.command == "open":
            folder = folder_or_default()
            check_writable(folder)
            say(str(folder))
            open_path(folder)
        elif args.command == "folder":
            if args.path:
                folder = use_folder(typed_path(args.path))
                say(f"Courses will now be saved in: {folder}")
                say("Courses imported earlier stay where they are.")
            else:
                say(str(folder_or_default()))
        elif sys.stdin.isatty():
            return guided()
        else:
            build_parser().print_help()
            return 2
        return 0
    except ImportProblem as problem:
        if args.command in ("folder", "open"):
            print(f"Cannot use that folder: {clean(str(problem))}.", file=sys.stderr)
        else:
            print(f"Could not import: {clean(str(problem))}.", file=sys.stderr)
            print("Nothing was saved.", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Run it again to check or finish the import.", file=sys.stderr)
        return 130
    except OSError as exc:
        print(f"Could not finish: {exc}", file=sys.stderr)
        return 1
