"""Verify the file migration of the protected KPI Store governance records."""

from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path, PurePosixPath
import re
import runpy

import pytest

from ds_business_process.validation.dsbp_checks import read_terms

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HELPER = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
REPO, BASELINE = HELPER["REPO"], HELPER["BASELINE"]
PREDECESSOR = "business_architecture/domain/kpi-store-decisions/"


@pytest.fixture(scope="module")
def modes():
    return {
        path: mode for path, mode in HELPER["baseline_modes"](REPO).items()
        if path.startswith(PREDECESSOR)
    }


@pytest.fixture()
def receipts():
    with (HERE / "history.csv").open(encoding="utf-8", newline="") as handle:
        data = csv.DictReader(handle)
        assert data.fieldnames == ["predecessor_path", "sha256", "git_mode"]
        rows = list(data)
    assert all(None not in row and None not in row.values() for row in rows)
    return rows


def check_history(rows, modes):
    assert len(rows) == len(modes) == 14
    assert {row["predecessor_path"] for row in rows} == modes.keys(), "Incorrect predecessor inventory"
    assert Counter(
        "answer" if "/answers/" in path else "index" if path.endswith("/README.md") else "decision"
        for path in modes
    ) == {"answer": 7, "decision": 6, "index": 1}
    for row in rows:
        path = row["predecessor_path"]
        assert row["git_mode"].encode("ascii") == modes[path], f"Incorrect Git mode: {path}"
        content = HELPER["committed_blob"](REPO, BASELINE, path)
        assert row["sha256"] == sha256(content).hexdigest(), f"Incorrect file digest: {path}"


def test_history_matches_the_pinned_git_tree(receipts, modes):
    check_history(receipts, modes)


@pytest.mark.parametrize(("field", "value", "message"), [
    ("predecessor_path", PREDECESSOR + "other.md", "Incorrect predecessor inventory"),
    ("sha256", "0" * 64, "Incorrect file digest"),
    ("git_mode", "100755", "Incorrect Git mode"),
])
def test_history_rejects_tampered_records(receipts, modes, field, value, message):
    receipts[0][field] = value
    with pytest.raises(AssertionError, match=message):
        check_history(receipts, modes)


SLUG = runpy.run_path(str(REPO / "scripts/build_docs_html.py"))["slug"]
SUCCESSOR = (HERE / "README.md").relative_to(REPO).as_posix()
LEDGER = PROJECT / "migration/kpi-decision-history-files.csv"


def check_link(repo, document, link):
    name, _, fragment = link.partition("#")
    tail = name
    base = PurePosixPath(document).parent
    while tail.startswith("../") and base != PurePosixPath("."):
        tail = tail[3:]
        base = base.parent
    assert HELPER["safe_relative"](tail) is not None, "Unsafe history link"
    target = HELPER["regular_target"](repo, (base / tail).as_posix())
    assert target, "Invalid history link target"
    if fragment:
        headings = re.findall(r"^#{1,6} +(.+)$", target.read_text(encoding="utf-8"), re.MULTILINE)
        assert fragment in {SLUG(heading) for heading in headings}, "Missing history link heading"


def check_ledger(ledger, modes, successor):
    assert len(ledger) == len(modes) and {row["path"] for row in ledger} == modes.keys(), (
        "Incomplete predecessor file ledger"
    )
    for row in ledger:
        assert row["target_path"] == successor and row["reason"].strip(), "Missing successor or reason"
        assert (row["disposition"], row["kind"]) == ("superseded", "excluded"), "Invalid history disposition"
        assert row["basis"] == "DSBP-DEC-0257 (file exclusion awaits owner approval)", "Invalid approval basis"
        assert not any(row[field] for field in HELPER["COLUMNS"][-4:]), "History ledger has a scan finding"


def check_protected_answer_lines(text, originals):
    lines = {line.strip() for record in originals for line in record.splitlines() if len(line.strip()) >= 45}
    assert not any(line in text for line in lines), "History output copies a protected answer line"


def test_every_proposed_supersession_points_to_current_documentation(modes):
    ledger = HELPER["collect"]([LEDGER])
    check_ledger(ledger, modes, SUCCESSOR)
    report = HELPER["regular_target"](REPO, SUCCESSOR)
    assert report
    text = report.read_text(encoding="utf-8")
    historical_ids = {Path(path).stem for path in modes if Path(path).stem.startswith("KPI-DEC-")}
    assert set(re.findall(r"^\| (KPI-DEC-\d{4})\.", text, re.MULTILINE)) == historical_ids
    assert BASELINE in text
    links = re.findall(r"\]\(([^)]+)\)", text)
    assert links and any("#" in link for link in links)
    for link in links:
        check_link(REPO, SUCCESSOR, link)

    output = text + LEDGER.read_text(encoding="utf-8") + (HERE / "history.csv").read_text(encoding="utf-8")
    assert not any(pattern.search(output) for _, pattern, _ in read_terms()), "Company term in history output"
    originals = (HELPER["committed_blob"](REPO, BASELINE, path).decode("utf-8") for path in modes if "/answers/" in path)
    check_protected_answer_lines(output, originals)

    selected = HELPER["baseline_git"](REPO, "rev-parse", "HEAD").decode().strip()
    tracked = HELPER["tree_paths"](REPO, selected)
    approval = HELPER["APPROVED_EXCLUSIONS"]
    if approval in tracked:
        raw = HELPER["committed_blob"](REPO, selected, approval).decode("utf-8")
        approved = [row for row in csv.DictReader(raw.splitlines(keepends=True)) if row["path"] in modes]
        assert sorted(approved, key=lambda row: row["path"]) == HELPER["excluded_rows"](ledger)
    else:
        with pytest.raises(ValueError, match="needs the owner's approved exclusion list"):
            HELPER["verify_owner_exclusions"](ledger, REPO, selected, tracked)


@pytest.mark.parametrize(("link", "message"), [
    ("/guide.md", "Unsafe history link"),
    ("../../../guide.md", "Unsafe history link"),
    ("dir/../guide.md", "Unsafe history link"),
    ("../missing.md", "Invalid history link target"),
    ("../guide.md#missing", "Missing history link heading"),
])
def test_history_links_reject_invalid_routes(tmp_path, link, message):
    (tmp_path / "guide.md").write_text("# Available section\n", encoding="utf-8")
    with pytest.raises(AssertionError, match=message):
        check_link(tmp_path, "history/README.md", link)


def test_history_links_refuse_symlinks(tmp_path):
    real = tmp_path / "guide.md"
    real.write_text("# Available section\n", encoding="utf-8")
    try:
        (tmp_path / "alias.md").symlink_to(real)
    except OSError:
        pytest.skip("Creating symlinks is unavailable on this test host.")
    with pytest.raises(AssertionError, match="Invalid history link target"):
        check_link(tmp_path, "history/README.md", "../alias.md#available-section")


@pytest.mark.parametrize(("field", "value", "message"), [
    ("reason", "", "Missing successor or reason"),
    ("kind", "generalized", "Invalid history disposition"),
    ("basis", "approved", "Invalid approval basis"),
    ("env_names", "example-environment", "History ledger has a scan finding"),
])
def test_history_ledger_rejects_bad_dispositions(modes, field, value, message):
    ledger = HELPER["collect"]([LEDGER])
    ledger[0][field] = value
    with pytest.raises(AssertionError, match=message):
        check_ledger(ledger, modes, SUCCESSOR)


def test_history_protects_answer_text_in_a_broken_copy():
    private = "This synthetic private answer contains an operational approval."
    with pytest.raises(AssertionError, match="copies a protected answer line"):
        check_protected_answer_lines("History records " + private, [private])
