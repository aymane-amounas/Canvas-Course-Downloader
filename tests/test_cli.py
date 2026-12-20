from pathlib import Path

import pytest
from exports import members, write_zip

from canvas_downloader import cli, settings


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    home = tmp_path / "home"
    (home / "Downloads").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.setenv("CANVAS_DOWNLOADER_SETTINGS", str(tmp_path / "settings.json"))
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True, raising=False)
    return home


def answers(monkeypatch, *replies):
    queue = list(replies)
    monkeypatch.setattr("builtins.input", lambda prompt="": print(prompt) or queue.pop(0))


def test_first_run_guides_to_an_import(home, monkeypatch, capsys):
    write_zip(home / "Downloads" / "course.zip", members())
    write_zip(home / "Downloads" / "unrelated.zip", {"a.txt": "x"})
    opened = []
    monkeypatch.setattr(cli, "open_path", opened.append)
    answers(monkeypatch, "", "1", "y")
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    library = home / "Downloads" / "Canvas Course Downloader"
    assert settings.saved_folder() == library.resolve()
    assert "1. course.zip" in out and "unrelated.zip" not in out
    assert "Imported: Introduction to Computer Science" in out
    assert opened[0].name == "index.html" and opened[0].is_file()


def test_second_run_remembers_the_folder(home, monkeypatch, capsys):
    cli.main(["folder", str(home / "Study")])
    answers(monkeypatch, "q")
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert "Press Enter for" not in out
    assert "No Canvas export found" in out and "Export Course Content" in out


def test_import_command_takes_a_dragged_path(home, capsys):
    source = write_zip(home / "Downloads" / "my course (1).zip", members())
    dragged = str(source).replace(" ", "\\ ").replace("(", "\\(").replace(")", "\\)")
    if cli.os.name == "nt":
        dragged = f'"{source}"'
    assert cli.main(["import", dragged]) == 0
    assert "index.html" in capsys.readouterr().out


def test_wrong_file_exits_with_an_explanation(home, capsys):
    bad = write_zip(home / "Downloads" / "backup.imscc", {"imsmanifest.xml": "x"})
    assert cli.main(["import", str(bad)]) == 1
    err = capsys.readouterr().err
    assert "Export Course Content" in err and "Nothing was saved" in err


def test_no_terminal_prints_help(home, monkeypatch, capsys):
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: False, raising=False)
    assert cli.main([]) == 2
    assert "Export Course Content" in capsys.readouterr().out.replace("\n", " ")


def test_closed_input_stops_cleanly(home, monkeypatch, capsys):
    def closed(prompt=""):
        raise EOFError

    monkeypatch.setattr("builtins.input", closed)
    assert cli.main([]) == 130
    assert "Stopped" in capsys.readouterr().err


def test_terminal_control_characters_are_removed():
    assert cli.clean("a\x1b[2Jb\u202ec") == "a?[2Jb?c"


def test_bad_files_in_downloads_do_not_block_the_list(home, monkeypatch, capsys):
    downloads = home / "Downloads"
    good = write_zip(downloads / "good.zip", members())
    data = bytearray(good.read_bytes())
    data[bytes(data).index(b"PK\x01\x02") + 6] = 99
    (downloads / "odd.zip").write_bytes(bytes(data))
    if cli.os.name != "nt":
        (downloads / "gone.zip").symlink_to(downloads / "nowhere")
        (downloads / "loop.zip").symlink_to(downloads / "loop.zip")
    assert cli.found_exports(home / "library") == [good]


def test_folder_questions_and_wrong_choices_ask_again(home, monkeypatch, capsys):
    write_zip(home / "Downloads" / "course.zip", members())
    monkeypatch.setattr(cli, "open_path", lambda path: None)
    answers(monkeypatch, str(home / "Downloads"), "y", "12", "1", "n")
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert "folder of its own" in out and "Nothing was saved" in out and "Imported:" in out
    assert settings.saved_folder() == settings.default_folder().resolve()


def test_a_relative_folder_is_under_home(home, capsys):
    assert cli.main(["folder", "Study"]) == 0
    assert settings.saved_folder() == (home / "Study").resolve()


def test_q_quits_at_the_folder_question(home, monkeypatch, capsys):
    answers(monkeypatch, "no", "q")
    assert cli.main([]) == 0
    assert settings.saved_folder() is None and not (home / "q").exists()


def test_an_unknown_user_in_a_path_is_not_a_traceback(home, capsys):
    assert cli.main(["import", "~nobody-at-all-xyz/a.zip"]) == 1
    assert "no file or folder" in capsys.readouterr().err
