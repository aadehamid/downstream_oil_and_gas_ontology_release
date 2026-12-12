"""Tests for batch B52, the scope note on actualization in the lane module, written before the note was added
(validation first, DSBP-DEC-0011).

The owner kept DSBP-P-000295, Record Actual Quantities on Trades, in the operations lane (DSBP-DEC-0132). The one
change is a scope note on the operations lane, added by this batch's build step on top of batch B29's build, which is
frozen. The tests:

* N-1 the operations lane carries the exact skos:scopeNote in the B52 replay.
  From 2026-12-08 the current-module check also allows the later B193 property
  and B195 scheme scope notes.
* N-2 the module is B29's build plus that one triple: no placement, label, definition or other note changes, and
  DSBP-P-000295 is still in the operations lane. Fails on a copy with the placement moved or a second triple added.
* N-3 the note keeps to what the cited passages say: it names the paper's two sections, quotes nothing and attributes
  the split of the work to the owner's choice, not to the paper. Fails on a copy that says the paper puts
  actualization in operations.
* N-4 the manifest is B29's with the module's new hash, its triple count and this decision added.
* N-5 the module still passes checks V1 to V9 in module mode.
* N-6 the README, the decision row and BUILD-STATUS record the batch and the owner's answer.
* N-7 the written files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050); this batch's test takes
  that comparison over from B29's for the module and the manifest, and scripts/check.sh runs this test.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
B29_DIR = HERE.parent / "B29-lane-module"
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0132"
OPERATIONS = URIRef(f"{d.DSBP}lane/operations")
NOTE = ("The cited white paper of the Committee of Chief Risk Officers (2002) lists actualization among the back "
        "office's functions (Section I, 3.3, and Section II, 1.4.1). DSBP-P-000295, Record Actual Quantities on Trades, "
        "stays in this lane by the owner's choice recorded in DSBP-DEC-0132: operations enters the actual quantities "
        "on the trades, and settlement (Settlements & Accounting, DSBP-P-000305, in the back office lane) uses them.")
LANE_DIR = DSBP_ROOT / "ontology" / "lane"
MIGRATION = DSBP_ROOT / "migration"
TAKEN_OVER = ("manifest", "module")


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def b29():
    return load("b52_b29_build_candidate", B29_DIR / "build_candidate.py")


@pytest.fixture(scope="module")
def b52():
    return load("b52_build_candidate", HERE / "build_candidate.py")


@pytest.fixture(scope="module")
def b29_outputs(b29):
    return b29.build()


@pytest.fixture(scope="module")
def outputs(b52):
    return b52.build()


def graph(text: str) -> rdflib.Graph:
    g = rdflib.Graph()
    g.parse(data=text, format="turtle")
    return g


@pytest.fixture(scope="module")
def before(b29_outputs):
    return graph(b29_outputs["module"])


@pytest.fixture(scope="module")
def module(outputs):
    return graph(outputs["module"])


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


def proc(ident: str) -> URIRef:
    return URIRef(f"{d.NEW_PROC}{ident}")


# N-1: the note, on the operations lane only --------------------------------------------------------------------

def n1(module: rdflib.Graph) -> list[str]:
    notes = sorted(module.subject_objects(SKOS.scopeNote))
    if notes != [(OPERATIONS, Literal(NOTE, lang="en"))]:
        return [f"scope notes: {notes}"]
    return []


def test_n1_the_note_sits_on_the_operations_lane(module):
    assert n1(module) == []


def test_n1_the_lane_module_on_disk_holds_the_note():
    graph = d.load(LANE_DIR / "lane.ttl")
    # Later decisions add scope notes to the property (B193) and the scheme (B195).
    assert len(set(graph.objects(d.DSBP.OfficeLanes, SKOS.scopeNote))) == 1
    graph.remove((d.DSBP.officeLane, SKOS.scopeNote, None))
    graph.remove((d.DSBP.OfficeLanes, SKOS.scopeNote, None))
    assert n1(graph) == []


def test_n1_fails_on_a_copy_with_the_note_on_the_process(module):
    broken = copy(module)
    broken.remove((OPERATIONS, SKOS.scopeNote, None))
    broken.add((proc("DSBP-P-000295"), SKOS.scopeNote, Literal(NOTE, lang="en")))
    assert n1(broken)


# N-2: nothing else changes --------------------------------------------------------------------------------------

def n2(module: rdflib.Graph, before: rdflib.Graph) -> list[str]:
    added, removed = set(module) - set(before), set(before) - set(module)
    fails = [f"removed: {t}" for t in sorted(removed)]
    fails += [f"added: {t}" for t in sorted(added) if t != (OPERATIONS, SKOS.scopeNote, Literal(NOTE, lang="en"))]
    if (proc("DSBP-P-000295"), d.DSBP.officeLane, OPERATIONS) not in module:
        fails.append("DSBP-P-000295 left the operations lane")
    return fails


def test_n2_the_module_is_b29s_plus_the_note(module, before):
    assert n2(module, before) == []
    assert len(module) == len(before) + 1


def test_n2_fails_on_a_copy_with_the_placement_moved_or_a_second_triple(module, before):
    moved = copy(module)
    moved.remove((proc("DSBP-P-000295"), d.DSBP.officeLane, OPERATIONS))
    moved.add((proc("DSBP-P-000295"), d.DSBP.officeLane, URIRef(f"{d.DSBP}lane/back-office")))
    assert n2(moved, before)
    extra = copy(module)
    extra.add((OPERATIONS, SKOS.note, Literal("another note", lang="en")))
    assert n2(extra, before)


# N-3: the note keeps to the passages ----------------------------------------------------------------------------

def n3(text: str) -> list[str]:
    fails = []
    for must in ("Committee of Chief Risk Officers (2002)", "Section I, 3.3", "Section II, 1.4.1",
                 "lists actualization among the back office's functions", "DSBP-P-000295",
                 f"by the owner's choice recorded in {DECISION}:", "operations enters the actual quantities",
                 "settlement", "uses them"):
        if must not in text:
            fails.append(f"missing: {must}")
    # The paper's words are not quoted, and the paper is not said to give actualization to operations.
    if re.search(r"[\"“”]", text):
        fails.append("quotes a passage")
    paper, _, choice = text.partition(f"by the owner's choice recorded in {DECISION}")
    if "operations" in paper.lower():
        fails.append("attributes the operations split to the paper")
    if "Chief Risk" in choice:
        fails.append("attributes the owner's choice to the paper")
    return fails


def test_n3_the_note_keeps_to_the_passages():
    assert n3(NOTE) == []


def test_n3_fails_on_a_note_that_says_the_paper_puts_actualization_in_operations():
    assert n3(NOTE.replace("among the back office's functions", "among the operations functions"))
    assert n3(NOTE.replace("lists actualization", "lists \"actualization\""))


def test_n3_the_sections_are_the_ones_b29_records_for_actualization():
    """Section I, 3.3 is B29's back-office quotation; Section II, 1.4.1 is where B29's definition check reads
    actualization as back-office work."""
    with (B29_DIR / "quotes.csv").open(newline="", encoding="utf-8") as fh:
        back = next(r for r in csv.DictReader(fh) if r["lane"] == "back-office")
    assert back["section"].startswith("Section I, 3.3") and "actualization" in back["quote"]
    with (B29_DIR / "definition-terms.csv").open(newline="", encoding="utf-8") as fh:
        row = next(r for r in csv.DictReader(fh) if r["term"] == "movement actualization")
    assert row["where"] == "Section II, 1.4.1: the back office"


# N-4: the manifest ---------------------------------------------------------------------------------------------

def test_n4_the_manifest_is_b29s_with_the_new_hash_count_and_decision(outputs, b29_outputs, module):
    import hashlib
    new, old = json.loads(outputs["manifest"]), json.loads(b29_outputs["manifest"])
    assert new["decisions"] == old["decisions"] + [DECISION]
    assert new["triples"] == len(module) == old["triples"] + 1
    assert new["files"]["lane.ttl"] == hashlib.sha256(outputs["module"].encode("utf-8")).hexdigest()
    assert new["files"]["lane-shapes.ttl"] == old["files"]["lane-shapes.ttl"]
    for key in set(old) - {"decisions", "triples", "files"}:
        assert new[key] == old[key], key
    assert list(new) == list(old)


# N-5: checks V1 to V9 ------------------------------------------------------------------------------------------

def module_args() -> list[str]:
    return ["--module", "lane", "--candidate", str(LANE_DIR / "lane.ttl"),
            "--map", str(MIGRATION / "core-process-map.csv"), "--term-map", str(MIGRATION / "lane-term-map.csv"),
            "--approved", str(MIGRATION / "lane-approved.txt"), "--shapes", str(LANE_DIR / "lane-shapes.ttl"),
            "--queries", str(DSBP_ROOT / "regression" / "queries"),
            "--answers", str(DSBP_ROOT / "regression" / "answers"), "--skip", "V8"]


def test_n5_the_module_passes_checks_v1_to_v9(capsys):
    assert d.main(module_args()) == 0
    out = capsys.readouterr().out
    for cid in ("V1", "V2", "V3", "V4", "V5", "V6", "V7", "V9"):
        assert f"{cid}: pass" in out


# N-6: the records ----------------------------------------------------------------------------------------------

def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (DSBP_ROOT / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next((line for line in register.splitlines() if line.startswith(f"| {ident} |")), "")


def test_n6_the_decision_row_records_the_owners_answer():
    text = row(DECISION)
    cells = text.split(" | ")
    assert len(cells) == 5, text
    assert "batch B52" in cells[1] and "DSBP-P-000295" in cells[1]
    assert cells[2].endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert NOTE in cells[2] and "`batches/B52-actualization-note/`" in cells[2]
    assert cells[3].startswith('"Sounds good to me."') and "2026-12-02 23:54 UTC" in cells[3]
    assert "lanes thread" in cells[4] and cells[4].startswith("2026-12-02")
    assert not re.search(r"\d held", text) and not re.search(r"#\d", text)


def test_n6_build_status_records_the_batch():
    status = flat(DSBP_ROOT / "BUILD-STATUS.md")
    assert f"B52 adds a scope note on actualization to the operations lane ({DECISION}, decided)" in status


def test_n6_the_readme_holds_the_note_and_the_owners_answer():
    text = flat(HERE / "README.md")
    assert NOTE in text and '"Sounds good to me."' in text and "2026-12-02 23:54 UTC" in text
    assert f"Status: applied as a candidate, {DECISION} (Decided (delegated under DSBP-DEC-0040))." in text


def test_n6_b29_hands_the_comparison_on():
    text = (B29_DIR / "test_b29_lane_module.py").read_text(encoding="utf-8")
    assert "batch B52's test compares the module and the manifest now" in text
    assert f"batch B52's test compares the module and the manifest now, {DECISION}" in flat(B29_DIR / "README.md")


def test_n6_no_file_of_the_batch_holds_a_number_sign_before_digits_or_a_figure_before_held():
    for path in HERE.iterdir():
        if path.suffix in {".csv", ".md", ".py"}:
            text = path.read_text(encoding="utf-8")
            assert not re.search(r"#\d", text), path.name
            assert not re.search(r"\d held", text), path.name


# N-7: the written files ----------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(out)], check=True, cwd=HERE)
    return out


HISTORICAL_HASHES = {
    "module": "d6dbe4711126e001fdb7db4bb9a9398567af760e9b2a13b9632248fe8c41d264",
    "manifest": "75787c1c49d9a961d0ccb9ecde47e678b44c476b5d74736db77d21bc35e71658",
}


@pytest.mark.parametrize("key", TAKEN_OVER)
def test_n7_the_builder_reproduces_the_merged_b52_snapshot(b52, fresh, key):
    data = (fresh / b52.OUT[key].relative_to(DSBP_ROOT)).read_bytes()
    assert hashlib.sha256(data).hexdigest() == HISTORICAL_HASHES[key]
    assert bytes([13]) not in data


def test_n7_the_script_writes_only_the_module_and_the_manifest(b52, b29):
    assert set(b52.OUT) == set(TAKEN_OVER)
    assert all(b52.OUT[k] == b29.OUT[k] for k in TAKEN_OVER)


def test_n7_check_sh_runs_this_test():
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True,
                         check=True)
    assert "ds_business_process/batches/B52-actualization-note/test_b52_actualization_note.py" in \
        out.stdout.decode().split()
