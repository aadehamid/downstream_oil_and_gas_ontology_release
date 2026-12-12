"""Exercise setup and refresh of the shared intake directory."""

import os
from pathlib import Path
import stat
import subprocess
import sys
from types import SimpleNamespace

import pytest

from ds_business_process.intake import folders
from ds_business_process.intake.__main__ import main as intake_main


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


def test_group_help_and_folders_work_without_site_packages(tmp_path, pack):
    checkout = Path(folders.__file__).resolve().parents[2]
    module = [sys.executable, "-S", "-m", "ds_business_process.intake"]
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    top = subprocess.run([*module, "--help"], cwd=checkout, env=env, capture_output=True, text=True)
    assert top.returncode == 0
    assert ("{build,check,check-module-draft,resolve-kpi-links,compare-term-changes,compare-domain-settings,"
            "compare-reference-items,compare-new-measures,compare-core-process-map,"
            "compare-process-responsibility,normalize-kgcl,audit-suggestions,manual-suggestions,"
            "request-specialist-draft,folders}") in top.stdout
    help_output = subprocess.run([*module, "folders", "--help"], cwd=checkout, env=env,
                                 capture_output=True, text=True)
    assert help_output.returncode == 0
    assert "usage: python -m ds_business_process.intake folders" in help_output.stdout
    run = subprocess.run([*module, "folders", str(tmp_path), "--pack", str(pack)], cwd=checkout, env=env,
                         capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert (tmp_path / folders.ROOT_NAME / folders.FORM_FOLDER / folders.FORM_FILES[0]).is_file()


def test_group_preserves_the_separator_for_a_dash_prefixed_place(tmp_path, pack, monkeypatch):
    place = tmp_path / "-queue"
    place.mkdir()
    monkeypatch.chdir(tmp_path)
    assert intake_main(["folders", "--pack", str(pack), "--", "-queue"]) == 0
    assert (place / folders.ROOT_NAME).is_dir()


def test_group_preserves_a_separator_immediately_after_the_command(capsys):
    with pytest.raises(SystemExit) as refusal:
        intake_main(["folders", "--", "-h"])
    assert refusal.value.code == 2
    assert "--pack" in capsys.readouterr().err


@pytest.mark.parametrize("root", ["checkout", *folders.BUNDLE_MARKERS])
def test_group_refuses_to_write_a_queue_in_a_protected_directory(tmp_path, pack, monkeypatch, capsys, root):
    protected = tmp_path / "protected"
    protected.mkdir()
    place = protected / "nested"
    place.mkdir()
    if root == "checkout":
        monkeypatch.setattr(folders, "CHECKOUT", protected)
    else:
        marker = protected / root
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("", encoding="utf-8")
    assert intake_main(["folders", str(place), "--pack", str(pack)]) == 2
    assert "Keep the shared folder outside" in capsys.readouterr().err
    assert not (place / folders.ROOT_NAME).exists()


@pytest.mark.parametrize("nested", ["", folders.FORM_FOLDER])
def test_group_refuses_a_checkout_at_or_under_the_queue(tmp_path, pack, monkeypatch, nested):
    top = tmp_path / folders.ROOT_NAME
    checkout = top / nested
    checkout.mkdir(parents=True)
    monkeypatch.setattr(folders, "CHECKOUT", checkout)
    assert intake_main(["folders", str(tmp_path), "--pack", str(pack)]) == 2
    assert not (top / "READ-ME.txt").exists()


@pytest.mark.parametrize("linked", ["place", "pack"])
def test_refuses_linked_root_before_creating_queue(tmp_path, pack, linked):
    place = tmp_path / "requests"
    place.mkdir()
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(place if linked == "place" else pack, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Link creation is unavailable on this test host.")
    with pytest.raises(ValueError, match="without links or junctions"):
        folders.create(alias if linked == "place" else place, alias if linked == "pack" else pack)
    assert not (place / folders.ROOT_NAME).exists()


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
