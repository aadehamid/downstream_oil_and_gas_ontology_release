"""Exercise setup and refresh of the shared intake directory."""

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
    target = top / folders.FORM_FOLDER / folders.FORM_FILES[0]
    assert target.read_bytes() == (pack / target.name).read_bytes()
    (pack / target.name).write_bytes(b"new form")
    unchanged = top / folders.FORM_FOLDER / folders.FORM_FILES[1]
    original = identity(unchanged)
    assert folders.create(tmp_path, pack) == top
    assert target.read_bytes() == b"new form"
    assert identity(unchanged) == original
    for request, original in requests.items():
        assert identity(request) == original
        assert request.read_bytes() == b"request"


@pytest.mark.parametrize("path", [folders.FORM_FOLDER, f"{folders.FORM_FOLDER}/{folders.FORM_FILES[0]}", "READ-ME.txt"])
def test_refuses_dangling_links_before_creating_other_folders(tmp_path, pack, path):
    top = tmp_path / folders.ROOT_NAME
    top.mkdir()
    target = top / path
    target.parent.mkdir(exist_ok=True)
    target.symlink_to(tmp_path / "outside")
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
