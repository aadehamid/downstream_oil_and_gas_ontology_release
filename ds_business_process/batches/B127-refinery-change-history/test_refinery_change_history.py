"""Verify the refinery change inventory against Git and the current Core map."""

from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import re
import runpy

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILD = "business_architecture/ontology/build"
REGISTER = f"{BUILD}/r1/r1-path-compatibility-register"
HELPER = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
REPO = HELPER["REPO"]
BASELINE = HELPER["BASELINE"]
OLD_PROCESS = Namespace("https://w3id.org/mpc/ontology/process/")
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
SCHEME = URIRef("https://w3id.org/mpc/ontology/modules/core")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SUCCESSOR = (HERE / "README.md").relative_to(REPO).as_posix()
LEDGER = PROJECT / "migration/refinery-change-history-files.csv"


def read_rows(data, columns):
    reader = csv.DictReader(data)
    assert reader.fieldnames == list(columns), "Unexpected history CSV columns"
    rows = list(reader)
    assert all(None not in row and None not in row.values() for row in rows), "Incomplete history CSV row"
    return rows


def read_original(path):
    return HELPER["committed_blob"](REPO, BASELINE, path)


@pytest.fixture(scope="module")
def entries():
    HELPER["verify_commit"](REPO, BASELINE)
    return HELPER["tree_entries"](REPO, BASELINE)


@pytest.fixture()
def receipts():
    with (HERE / "history.csv").open(encoding="utf-8", newline="") as data:
        return read_rows(data, ("predecessor_path", "sha256", "git_mode"))


def check_receipts(receipts, entries):
    historical = {
        path for path in entries
        if path.startswith((f"{BUILD}/r1/", f"{BUILD}/scripts/r1-"))
    }
    assert len(receipts) == len(historical) == 9, "Incomplete original inventory"
    assert {row["predecessor_path"] for row in receipts} == historical
    for row in receipts:
        path = row["predecessor_path"]
        original = read_original(path)
        assert sha256(original).hexdigest() == row["sha256"], f"Incorrect original digest: {path}"
        assert entries[path][0].decode("ascii") == row["git_mode"], f"Incorrect original mode: {path}"
    return historical


def check_ledger(ledger, historical):
    assert len(ledger) == len(historical) and {row["path"] for row in ledger} == historical, (
        "Incorrect refinery history ledger membership"
    )
    successor = HELPER["regular_target"](REPO, SUCCESSOR)
    assert successor and BASELINE in successor.read_text(encoding="utf-8"), "Invalid history successor"
    for row in ledger:
        assert (row["disposition"], row["kind"]) == ("superseded", "excluded"), "Invalid history disposition"
        assert row["basis"] == "DSBP-DEC-0254 (file exclusion awaits owner approval)", "Invalid approval basis"
        assert row["reason"].strip() and row["target_path"] == SUCCESSOR, "Invalid history reason or successor"
        assert not any(row[field] for field in HELPER["COLUMNS"][-4:]), "History ledger has a scan finding"


def test_inventory_retains_each_original_file_and_proposes_owner_review(receipts, entries):
    historical = check_receipts(receipts, entries)
    check_ledger(HELPER["collect"]([LEDGER]), historical)


def test_refinery_history_approval_tracks_the_selected_source_revision():
    selected = HELPER["baseline_git"](REPO, "rev-parse", "HEAD").decode().strip()
    tracked = HELPER["tree_paths"](REPO, selected)
    ledger = HELPER["collect"]([LEDGER])
    approval = HELPER["APPROVED_EXCLUSIONS"]
    if approval not in tracked:
        with pytest.raises(ValueError, match="needs the owner's approved exclusion list"):
            HELPER["verify_owner_exclusions"](ledger, REPO, selected, tracked)
        return
    raw = HELPER["committed_blob"](REPO, selected, approval).decode("utf-8")
    affected = {row["path"] for row in ledger}
    approved = [row for row in csv.DictReader(StringIO(raw)) if row["path"] in affected]
    assert sorted(approved, key=lambda row: row["path"]) == HELPER["excluded_rows"](ledger)


def test_a_partial_approval_is_rejected(monkeypatch):
    ledger = HELPER["collect"]([LEDGER])
    approval = HELPER["APPROVED_EXCLUSIONS"]
    verify = HELPER["verify_owner_exclusions"]
    selected = HELPER["baseline_git"](REPO, "rev-parse", "HEAD").decode().strip()
    partial = HELPER["map_text"](HELPER["excluded_rows"](ledger[:-1])).encode("utf-8")
    monkeypatch.setitem(verify.__globals__, "committed_blob", lambda *_: partial)
    with pytest.raises(ValueError, match="approved exclusion list differs"):
        verify(ledger, REPO, selected, {approval})


@pytest.mark.parametrize(("field", "replacement", "message"), [
    ("path", "missing.py", "Incorrect refinery history ledger membership"),
    ("kind", "generalized", "Invalid history disposition"),
    ("basis", "approved", "Invalid approval basis"),
    ("target_path", "missing.md", "Invalid history reason or successor"),
    ("credential_like", "synthetic-scan-hit", "History ledger has a scan finding"),
])
def test_refinery_history_ledger_rejects_bad_rows(receipts, entries, field, replacement, message):
    historical = check_receipts(receipts, entries)
    ledger = HELPER["collect"]([LEDGER])
    ledger[0][field] = replacement
    with pytest.raises(AssertionError, match=message):
        check_ledger(ledger, historical)


@pytest.mark.parametrize(("field", "replacement", "message"), [
    ("sha256", "0" * 64, "Incorrect original digest"),
    ("git_mode", "100755", "Incorrect original mode"),
])
def test_inventory_rejects_incorrect_original_details(receipts, entries, field, replacement, message):
    receipts[0][field] = replacement
    with pytest.raises(AssertionError, match=message):
        check_receipts(receipts, entries)


def check_register_agreement(table, document):
    markdown_slugs = re.findall(r"^\| `([^`]+)` \|", document, re.MULTILINE)
    assert len(table) == len({row["slug"] for row in table}) == 42, "Incorrect compatibility inventory"
    assert markdown_slugs == [row["slug"] for row in table], "CSV and Markdown register identifiers differ"


@pytest.fixture()
def register_rows(entries):
    table = list(csv.DictReader(StringIO(read_original(REGISTER + ".csv").decode("utf-8"))))
    document = read_original(REGISTER + ".md").decode("utf-8")
    check_register_agreement(table, document)
    return table


def test_compatibility_register_rejects_a_changed_markdown_identifier(register_rows):
    document = read_original(REGISTER + ".md").decode("utf-8")
    wrong = re.sub(r"(?m)^\| `CM-1-1-4` \|", "| `CM-unknown` |", document)
    with pytest.raises(AssertionError, match="CSV and Markdown register identifiers differ"):
        check_register_agreement(register_rows, wrong)


@pytest.mark.parametrize(("table", "message"), [
    ("mode,wrong\n100644,a\n", "Unexpected history CSV columns"),
    ("mode,digest\n100644\n", "Incomplete history CSV row"),
])
def test_history_csv_rejects_invalid_input(table, message):
    with pytest.raises(AssertionError, match=message):
        read_rows(StringIO(table), ("mode", "digest"))


@pytest.fixture()
def mapped_rows():
    with (PROJECT / "migration/core-process-map.csv").open(encoding="utf-8", newline="") as data:
        return read_rows(data, ("baseline_iri", "new_iri", "status", "note"))


@pytest.fixture()
def core():
    return Graph().parse(PROJECT / "ontology/core/core.ttl")


def check_current_core(register_rows, mapped_rows, core):
    mapped = {row["baseline_iri"]: row for row in mapped_rows}
    assert len(mapped) == len(mapped_rows), "Duplicate predecessor identifier"
    counts = Counter(row["new_iri"] for row in mapped_rows if row["new_iri"])
    dispositions = Counter()
    for row in register_rows:
        old = OLD_PROCESS[row["slug"]]
        trace = mapped[str(old)]
        dispositions[trace["status"]] += 1
        assert not any(next(core.triples(pattern), None) for pattern in (
            (old, None, None), (None, old, None), (None, None, old),
        )), f"Predecessor identity leaked into Core: {old}"
        if trace["status"] == "excluded":
            assert not trace["new_iri"] and trace["note"].strip()
        else:
            target = URIRef(trace["new_iri"])
            assert str(target).startswith(PROCESS), f"Expected an active process: {target}"
            assert (target, RDF.type, SKOS.Concept) in core and (target, SKOS.inScheme, SCHEME) in core, (
                f"Missing process concept in Core: {target}"
            )
            assert (target, OWL.deprecated, Literal(True)) not in core, f"Deprecated destination process: {target}"
            assert (target, DS.conceptKind, DS["concept-kind/structural-anchor"]) not in core, (
                f"Structural anchor used for a process: {target}"
            )
            assert counts[str(target)] == 1, f"Duplicate destination process: {target}"
    assert dispositions == {"retained": 16, "modified": 11, "excluded": 15}


def test_current_core_accounts_for_every_compatibility_register_identifier(register_rows, mapped_rows, core):
    check_current_core(register_rows, mapped_rows, core)


def test_current_core_rejects_a_duplicate_predecessor_identifier(register_rows, mapped_rows, core):
    with pytest.raises(AssertionError, match="Duplicate predecessor identifier"):
        check_current_core(register_rows, [*mapped_rows, mapped_rows[0]], core)


def test_current_core_rejects_a_leaked_excluded_identifier(register_rows, mapped_rows, core):
    core.add((OLD_PROCESS["CM-1-1-4-6"], RDF.type, SKOS.Concept))
    with pytest.raises(AssertionError, match="Predecessor identity leaked into Core"):
        check_current_core(register_rows, mapped_rows, core)


def test_current_core_rejects_a_code_list_target(register_rows, mapped_rows, core):
    first = OLD_PROCESS[register_rows[0]["slug"]]
    trace = next(row for row in mapped_rows if row["baseline_iri"] == str(first))
    assert trace["status"] in {"retained", "modified"}
    trace["new_iri"] = "https://w3id.org/ds-bp/ontology/hold-status/no-hold"
    with pytest.raises(AssertionError, match="Expected an active process"):
        check_current_core(register_rows, mapped_rows, core)


@pytest.mark.parametrize(("defect", "message"), [
    ("outside scheme", "Missing process concept in Core"),
    ("deprecated", "Deprecated destination process"),
    ("root", "Structural anchor used for a process"),
    ("duplicate destination", "Duplicate destination process"),
])
def test_current_core_rejects_wrong_destination(register_rows, mapped_rows, core, defect, message):
    first = OLD_PROCESS[register_rows[0]["slug"]]
    trace = next(row for row in mapped_rows if row["baseline_iri"] == str(first))
    target = URIRef(trace["new_iri"])
    if defect == "outside scheme":
        core.remove((target, SKOS.inScheme, SCHEME))
    elif defect == "deprecated":
        core.add((target, OWL.deprecated, Literal(True)))
    elif defect == "root":
        trace["new_iri"] = str(PROCESS["DSBP-P-000676"])
    else:
        other = next(row for row in mapped_rows if row["new_iri"] and row != trace)
        trace["new_iri"] = other["new_iri"]
    with pytest.raises(AssertionError, match=message):
        check_current_core(register_rows, mapped_rows, core)
