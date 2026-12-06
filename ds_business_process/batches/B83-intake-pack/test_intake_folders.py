"""Exercise setup and refresh of the shared intake directory."""

import os
from pathlib import Path
import stat
import subprocess
import sys
from types import SimpleNamespace

import pytest

from ds_business_process.intake import folders


def identity(path):
    info = path.stat()
    return info.st_ino, info.st_mtime_ns


@pytest.fixture
def pack(tmp_path):
    pack = tmp_path / "pack"
    pack.mkdir()
    for name in folders.FORM_FILES:
        (pack / name).write_bytes(name.encode())
    return pack


def test_refresh_preserves_requests(tmp_path, pack):
    top = folders.create(tmp_path, pack)
    assert top == tmp_path / folders.ROOT_NAME
    requests = {}
    for folder in folders.REQUEST_FOLDERS:
        request = top / folder / "request.json"
        request.write_bytes(b"request")
        requests[request] = identity(request)
    check_report = top / folders.REQUEST_FOLDERS[-1] / "request-report.txt"
    check_report.write_text("checked", encoding="utf-8")
    requests[check_report] = identity(check_report)
    expected_contents = {request: request.read_bytes() for request in requests}
    note = top / "READ-ME.txt"
    assert note.read_bytes() == folders.INSTRUCTIONS
    note.write_bytes(b"out of date")
    for name in folders.FORM_FILES:
        assert (top / folders.FORM_FOLDER / name).read_bytes() == (pack / name).read_bytes()
    target = top / folders.FORM_FOLDER / folders.FORM_FILES[0]
    (pack / target.name).write_bytes(b"new form")
    unchanged = top / folders.FORM_FOLDER / folders.FORM_FILES[1]
    original = identity(unchanged)
    assert folders.create(tmp_path, pack) == top
    assert target.read_bytes() == b"new form"
    assert identity(unchanged) == original
    for request, original in requests.items():
        assert identity(request) == original
        assert request.read_bytes() == expected_contents[request]
    assert note.read_bytes() == folders.INSTRUCTIONS
    note_state = identity(note)
    folders.create(tmp_path, pack)
    assert identity(note) == note_state


@pytest.mark.parametrize("path", [folders.FORM_FOLDER, f"{folders.FORM_FOLDER}/{folders.FORM_FILES[0]}", "READ-ME.txt"])
def test_refuses_dangling_links_before_creating_other_folders(tmp_path, pack, path):
    top = tmp_path / folders.ROOT_NAME
    top.mkdir()
    target = top / path
    target.parent.mkdir(exist_ok=True)
    try:
        target.symlink_to(tmp_path / "outside")
    except (OSError, NotImplementedError):
        pytest.skip("Link creation is unavailable for this account.")
    with pytest.raises(ValueError, match="without links or junctions"):
        folders.create(tmp_path, pack)
    assert target.is_symlink()
    assert not (tmp_path / "outside").exists()
    assert not any((top / folder).exists() for folder in folders.REQUEST_FOLDERS)


def test_incomplete_pack_does_not_create_shared_folder(tmp_path, pack):
    (pack / folders.FORM_FILES[-1]).unlink()
    with pytest.raises(ValueError, match="Expected a regular file"):
        folders.create(tmp_path, pack)
    assert not (tmp_path / folders.ROOT_NAME).exists()


def test_source_and_destination_cannot_overlap(tmp_path, pack):
    with pytest.raises(ValueError, match="separate directories"):
        folders.create(pack, pack)
    assert not (pack / folders.ROOT_NAME).exists()

def test_cli_uses_utf8_when_reporting_an_existing_directory(tmp_path, pack):
    place = tmp_path / "資料"
    place.mkdir()
    run = subprocess.run(
        [sys.executable, str(Path(folders.__file__)), str(place), "--pack", str(pack)],
        env=dict(os.environ, PYTHONIOENCODING="cp1252"), capture_output=True, check=False,
    )
    assert run.returncode == 0, run.stderr
    assert Path(run.stdout.decode("utf-8").strip()) == place.resolve() / folders.ROOT_NAME


def test_pack_cannot_be_hidden_inside_the_shared_folder(tmp_path, pack):
    shared = tmp_path / folders.ROOT_NAME.lower()
    shared.mkdir()
    nested = shared / pack.name
    pack.rename(nested)
    if not (tmp_path / folders.ROOT_NAME).is_dir():
        pytest.skip("This filesystem treats the two path spellings as separate directories.")
    with pytest.raises(ValueError, match="separate directories"):
        folders.create(tmp_path, nested)
    assert not (shared / "READ-ME.txt").exists()


def test_rejects_an_existing_file_as_a_queue_without_writing(tmp_path, pack):
    top = tmp_path / folders.ROOT_NAME
    top.mkdir()
    (top / folders.REQUEST_FOLDERS[-1]).write_bytes(b"occupied")
    with pytest.raises(ValueError, match="Expected a directory"):
        folders.create(tmp_path, pack)
    assert not (top / folders.FORM_FOLDER).exists()

def test_detects_a_windows_reparse_point_without_is_junction(tmp_path, pack, monkeypatch):
    target = tmp_path / folders.ROOT_NAME
    original_lstat = Path.lstat

    def lstat(path):
        if path == target:
            return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
        return original_lstat(path)

    monkeypatch.setattr(Path, "lstat", lstat)
    with pytest.raises(ValueError, match="without links or junctions"):
        folders.create(tmp_path, pack)
    assert not (target / "READ-ME.txt").exists()
