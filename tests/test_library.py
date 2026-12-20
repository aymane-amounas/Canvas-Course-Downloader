import json
import os
import stat
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from exports import members, write_zip

from canvas_downloader import library
from canvas_downloader.export import ImportProblem
from canvas_downloader.library import import_course

TITLE = "Introduction to Computer Science"


def make(tmp_path: Path, name="export.zip", **kwargs) -> Path:
    return write_zip(tmp_path / name, members(**kwargs))


def visible(root: Path) -> list[str]:
    names = sorted(p.name for p in root.iterdir()) if root.exists() else []
    return [n for n in names if n != ".lock"]


def test_import_keeps_the_offline_layout(tmp_path):
    result = import_course(make(tmp_path), tmp_path / "library")
    assert result.folder == tmp_path.resolve() / "library" / TITLE / "2026-12-20 14.05"
    assert result.index.read_text().startswith("<html>")
    assert (result.folder / "viewer/files/Slides/week1.txt").read_text() == "hello"
    assert (result.folder / "viewer/course-data.js").is_file()
    assert (result.files, result.locked, result.online) == (2, 1, 1)
    assert result.missing == [] and result.unsaved == []
    assert visible(tmp_path / "library") == [TITLE]


def test_an_unzipped_folder_works_and_counts_as_the_same_export(tmp_path):
    zipped = make(tmp_path)
    with zipfile.ZipFile(zipped) as archive:
        archive.extractall(tmp_path / "safari")
    (tmp_path / "safari" / ".DS_Store").write_text("junk")
    first = import_course(tmp_path / "safari", tmp_path / "library")
    again = import_course(zipped, tmp_path / "library")
    assert again.already and again.folder == first.folder
    assert len(list(first.folder.parent.glob("2026*"))) == 1


def test_a_later_export_sits_beside_the_old_one(tmp_path):
    root = tmp_path / "library"
    first = import_course(make(tmp_path), root)
    same_minute = make(tmp_path, "b.zip", files={"syllabus.txt": "changed"})
    second = import_course(same_minute, root)
    assert second.folder.name == "2026-12-20 14.05 (2)"
    assert (first.folder / "viewer/files/syllabus.txt").read_text() == "welcome"
    assert visible(root) == [TITLE]


def test_two_courses_with_one_title_stay_apart(tmp_path):
    root = tmp_path / "library"
    first = import_course(make(tmp_path), root)
    other = import_course(make(tmp_path, "b.zip", module_ids=(90,)), root)
    assert other.folder.parent.name == f"{TITLE} (2)"
    assert first.folder.parent.name == TITLE


def test_an_existing_unrelated_folder_is_left_alone(tmp_path):
    mine = tmp_path / "library" / TITLE
    mine.mkdir(parents=True)
    (mine / "notes.txt").write_text("my notes")
    result = import_course(make(tmp_path), tmp_path / "library")
    assert result.folder.parent.name == f"{TITLE} (2)"
    assert os.listdir(mine) == ["notes.txt"]


def test_missing_and_short_files_are_reported(tmp_path):
    content = members()
    del content[next(k for k in content if k.endswith("week1.txt"))]
    content[next(k for k in content if k.endswith("syllabus.txt"))] = "w"
    result = import_course(write_zip(tmp_path / "e.zip", content), tmp_path / "library")
    assert sorted(result.missing) == ["Slides/week1.txt", "syllabus.txt (incomplete)"]


@pytest.mark.parametrize(
    "name",
    ["../escape.txt", "/etc/escape", "a/../../escape", "C:/escape", "a\\..\\escape", "a//b"],
)
def test_unsafe_paths_refuse_the_whole_file(tmp_path, name):
    content = {**members(), name: "x"}
    with pytest.raises(ImportProblem, match="unsafe path"):
        import_course(write_zip(tmp_path / "e.zip", content), tmp_path / "library")
    assert visible(tmp_path / "library") == []
    assert not (tmp_path / "escape.txt").exists()


def test_a_link_inside_the_zip_is_refused(tmp_path):
    archive_path = make(tmp_path)
    with zipfile.ZipFile(archive_path, "a") as archive:
        info = zipfile.ZipInfo("x/link")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(info, "/etc/passwd")
    with pytest.raises(ImportProblem, match="link"):
        import_course(archive_path, tmp_path / "library")


@pytest.mark.skipif(sys.platform == "win32", reason="needs symlink rights")
def test_a_link_inside_a_folder_is_refused(tmp_path):
    with zipfile.ZipFile(make(tmp_path)) as archive:
        archive.extractall(tmp_path / "out")
    (tmp_path / "out" / "secret").symlink_to(tmp_path / "export.zip")
    with pytest.raises(ImportProblem, match="link"):
        import_course(tmp_path / "out", tmp_path / "library")


@pytest.mark.parametrize(
    "content, message",
    [
        ({"imsmanifest.xml": "<m/>"}, "instructors"),
        ({"mimetype": "application/epub+zip", "content.opf": "x"}, "ePub"),
        ({"notes.pdf": "x"}, "not a Canvas offline course export"),
        ({"index.html": "x", "viewer/course-data.js": "alert(1)"}, "damaged"),
        ({"index.html": "x", "viewer/course-data.js": "window.COURSE_DATA = {oops"}, "damaged"),
        ({"index.html": "x", "viewer/course-data.js": "window.COURSE_DATA = []"}, "damaged"),
    ],
)
def test_other_files_are_explained(tmp_path, content, message):
    with pytest.raises(ImportProblem, match=message):
        import_course(write_zip(tmp_path / "e.zip", content), tmp_path / "library")
    assert visible(tmp_path / "library") == []


def test_truncated_and_corrupted_downloads(tmp_path):
    good = make(tmp_path).read_bytes()
    (tmp_path / "half.zip").write_bytes(good[: len(good) // 2])
    (tmp_path / "flipped.zip").write_bytes(good.replace(b"welcome", b"wElcome"))
    for name in ("half.zip", "flipped.zip"):
        with pytest.raises(ImportProblem, match="damaged"):
            import_course(tmp_path / name, tmp_path / "library")
    assert visible(tmp_path / "library") == []


def test_interrupting_leaves_nothing_behind(tmp_path, monkeypatch):
    def interrupted(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(library, "_course_folder", interrupted)
    with pytest.raises(KeyboardInterrupt):
        import_course(make(tmp_path), tmp_path / "library")
    assert visible(tmp_path / "library") == []


def test_names_that_differ_only_in_capitals_never_overwrite(tmp_path):
    source = make(tmp_path, files={"a.txt": "lower", "A.txt": "UPPER"})
    result = import_course(source, tmp_path / "library")
    saved = sorted(p.read_text() for p in (result.folder / "viewer/files").iterdir())
    if len(saved) == 1:  # case-insensitive disk
        assert "already has that name" in result.unsaved[0]
    else:
        assert saved == ["UPPER", "lower"] and result.unsaved == []


def test_a_hostile_title_stays_inside_the_library(tmp_path):
    content = members(title="x")
    key = next(k for k in content if k.endswith("course-data.js"))
    content[key] = content[key].replace('"title": "x"', '"title": "../../../escape"')
    result = import_course(write_zip(tmp_path / "e.zip", content), tmp_path / "library")
    assert (tmp_path / "library").resolve() in result.folder.parents


def test_too_large_and_too_many_are_refused(tmp_path, monkeypatch):
    from canvas_downloader import export

    monkeypatch.setattr(export, "MAX_TOTAL_BYTES", 10)
    with pytest.raises(ImportProblem, match="20 GB"):
        import_course(make(tmp_path), tmp_path / "library")
    monkeypatch.setattr(export, "MAX_TOTAL_BYTES", 10**9)
    monkeypatch.setattr(export, "MAX_ENTRIES", 2)
    with pytest.raises(ImportProblem, match="more files"):
        import_course(make(tmp_path), tmp_path / "library")


def test_refuses_to_import_from_inside_the_library(tmp_path):
    result = import_course(make(tmp_path), tmp_path / "library")
    for source in (result.folder, tmp_path / "library", tmp_path):
        with pytest.raises(ImportProblem, match="choose the downloaded export"):
            import_course(source, tmp_path / "library")


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
def test_unwritable_folder(tmp_path):
    locked = tmp_path / "locked"
    locked.mkdir(mode=0o500)
    with pytest.raises(ImportProblem, match="cannot write"):
        import_course(make(tmp_path), locked / "library")


def test_odd_archives_are_explained_not_crashed(tmp_path):
    good = make(tmp_path).read_bytes()
    central = good.index(b"PK\x01\x02")
    for name, offset, value in (("version.zip", 6, 99), ("method.zip", 10, 9)):
        data = bytearray(good)
        data[central + offset] = value
        (tmp_path / name).write_bytes(bytes(data))
        with pytest.raises(ImportProblem):
            import_course(tmp_path / name, tmp_path / "library")
    assert visible(tmp_path / "library") == []


def test_odd_course_data(tmp_path):
    content = members(title="x")
    key = next(k for k in content if k.endswith("course-data.js"))
    content[key] = 'window.COURSE_DATA = {"title": "a\\ud800b", "modules": [{"id": 1, "items": 5}]}'
    result = import_course(write_zip(tmp_path / "e.zip", content), tmp_path / "library")
    assert result.index.is_file()


def test_parallel_imports_keep_courses_apart(tmp_path):
    sources = [make(tmp_path, f"{n}.zip", module_ids=(n,)) for n in range(1, 9)]
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda s: import_course(s, tmp_path / "library"), sources))
    assert len({r.folder.parent for r in results}) == 8
    for result in results:
        record = json.loads((result.folder.parent / "course.json").read_text())
        assert [i["folder"] for i in record["imports"]] == [result.folder.name]


def test_a_kill_before_the_rename_leaves_no_orphan(tmp_path, monkeypatch):
    def killed(self, target):
        raise KeyboardInterrupt

    source, root = make(tmp_path), tmp_path / "library"
    with monkeypatch.context() as patch:
        patch.setattr(Path, "rename", killed)
        with pytest.raises(KeyboardInterrupt):
            import_course(source, root)
    result = import_course(source, root)
    assert not result.already and result.folder.parent.name == TITLE
    assert visible(root) == [TITLE]


def test_a_damaged_copy_is_imported_again(tmp_path):
    source = make(tmp_path)
    first = import_course(source, tmp_path / "library")
    first.index.unlink()
    second = import_course(source, tmp_path / "library")
    assert not second.already and second.index.is_file()


def test_a_damaged_copy_is_noticed_even_when_some_files_could_not_be_saved(tmp_path):
    content = members(files={"q": "a file"})
    clash = next(k for k in content if k.endswith("viewer/files/q"))
    content[clash + "/z"] = "needs q to be a folder"
    source = write_zip(tmp_path / "e.zip", content)
    first = import_course(source, tmp_path / "library")
    assert first.unsaved
    assert import_course(source, tmp_path / "library").already
    first.index.unlink()
    second = import_course(source, tmp_path / "library")
    assert not second.already and second.index.is_file()


@pytest.mark.skipif(sys.platform == "win32", reason="needs symlink rights")
def test_a_course_moved_behind_a_link_does_not_break_importing(tmp_path):
    source, root = make(tmp_path), tmp_path / "library"
    first = import_course(source, root)
    moved = tmp_path / "other-drive"
    first.folder.parent.rename(moved)
    (root / TITLE).symlink_to(moved)
    second = import_course(source, root)
    assert second.folder.parent.name == f"{TITLE} (2)"


def test_a_file_from_inside_an_export_is_explained(tmp_path):
    (tmp_path / "index.html").write_text("<html></html>")
    with pytest.raises(ImportProblem, match="not a file inside it"):
        import_course(tmp_path / "index.html", tmp_path / "library")
