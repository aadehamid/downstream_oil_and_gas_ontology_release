"""Tests for batch B17, the core's description introduces its predecessor, written before the release files were
rebuilt (validation first, DSBP-DEC-0011).

* texts.csv lists 1 replacement, the core's dcterms:description. The test writes its old and new text out itself,
  and the list is refused when a row breaks its rules.
* On the core this batch builds, the description is its new text, with the old one's language tag and datatype;
  nothing else differs from B16's core. The title and the reference-model assumption's definition are left.
* The description introduces the predecessor once, as KPI Store 1.2, called "1.2"; B6's 12 source comments that call
  it "1.2" are still there.
* Check V5 falls from 1,031 to 1,030: the description's failure goes, the title's and the assumption's stay, and none
  is new.
* No IRI changes, no process is added or removed, and no migration-map row changes; the changed subject joins the
  approved list; 556 processes, 19 citing nothing, as before.
* Checks V2 to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate (DSBP-DEC-0045) holds.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B16's.
"""
from __future__ import annotations

import csv
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDFS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b17_build_candidate", HERE / "build_candidate.py")
b17 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b17)

IGNORE = frozenset({SKOS.notation})
V5_BEFORE, V5_AFTER = 1031, 1030
CORE_IRI = URIRef("https://w3id.org/mpc/ontology/modules/core")
ASSUMPTION = URIRef("https://w3id.org/mpc/ontology/modules/core/evidence-basis/reference-model-assumption")
# Each replacement, written out here rather than read from texts.csv, so a wrong text in texts.csv still fails.
PINNED = {
    (CORE_IRI, DCTERMS.description): (
        "Governed definitions of MPC's business processes: identity, hierarchy, relationships, and lifecycle.",
        "Governed, company-agnostic definitions of downstream oil and gas business processes: identity, hierarchy, "
        "relationships, and lifecycle. Generalized from the core module of KPI Store 1.2, which defined one company's "
        "business processes and which this module's notes call \"1.2\"; the migration map pairs each process's 1.2 "
        "IRI with its neutral ID."),
}
GONE = {"V5: core dcterms:description contains 'MPC'"}
LEFT = {"V5: core dcterms:title contains 'MPC'", "V5: reference-model-assumption skos:definition contains 'MPC'"}
SOURCE_COMMENTS = 12


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b16():
    return b17.B16.build()


@pytest.fixture(scope="module")
def built():
    return b17.build()


def test_the_texts_are_the_slice():
    rows = b17.read_texts()
    got = {(URIRef(r["subject"]), b17.FIELDS[r["field"]]): (r["old"], r["new"]) for r in rows}
    assert got == PINNED
    assert len(rows) == 1


def test_each_value_is_its_new_text_with_the_old_tag(b16, built):
    for (s, pred), (old, new) in PINNED.items():
        before, after = list(b16[0].objects(s, pred)), list(built[0].objects(s, pred))
        assert before == [Literal(old, lang="en")]
        assert after == [Literal(new, lang=before[0].language, datatype=before[0].datatype)]


def test_nothing_else_changes_from_b16(b16, built):
    removed = set(b16[0]) - set(built[0])
    added = set(built[0]) - set(b16[0])
    assert {(s, p) for s, p, _ in removed} == set(PINNED)
    assert {(s, p) for s, p, _ in added} == set(PINNED)
    assert len(removed) == len(added) == 1


def test_the_title_and_the_assumption_are_left(b16, built):
    assert list(b17.FIELDS) == ["description"]
    for s, pred in ((CORE_IRI, DCTERMS.title), (ASSUMPTION, SKOS.definition)):
        assert list(built[0].objects(s, pred)) == list(b16[0].objects(s, pred))


def test_the_description_introduces_the_predecessor_once(built):
    (desc,) = built[0].objects(CORE_IRI, DCTERMS.description)
    assert str(desc).count("KPI Store 1.2") == 1
    assert '"1.2"' in str(desc)
    assert "company-agnostic" in str(desc)


def test_b6s_source_comments_that_call_it_1_2_are_still_there(built):
    comments = [o for _, _, o in built[0].triples((None, RDFS.comment, None)) if "1.2" in str(o)]
    assert len(comments) == SOURCE_COMMENTS


def test_v5_loses_only_the_descriptions_failure(b16, built):
    before, after = d.company_neutral(b16[0]), d.company_neutral(built[0])
    assert len(before) == V5_BEFORE and len(after) == V5_AFTER
    assert set(before) - set(after) == GONE
    assert set(after) - set(before) == set()
    assert LEFT <= set(after)


def test_the_iris_do_not_change(b16, built):
    assert d.processes(b16[0]) == d.processes(built[0])
    assert len(d.processes(built[0])) == 556
    subjects = lambda g: {s for s in g.subjects() if isinstance(s, URIRef)}  # noqa: E731
    assert subjects(b16[0]) == subjects(built[0])


def test_no_map_row_changes(b16, built):
    assert b16[1] == built[1]


def test_the_core_joins_the_approved_list(b16, built):
    assert built[2] - b16[2] == {"core"}
    assert b16[2] <= built[2]
    assert none_count(built[0]) == 19


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows) == []


def java_works() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def test_the_built_core_passes_v8(built):
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    assert d.logic(built[0]) == []


def test_this_batchs_files_name_no_company_system():
    """The owner's rule: no company system name anywhere in the release, the migration map included."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.suffix in {".md", ".csv", ".py"}:
            text = path.read_text(encoding="utf-8")
            assert [t for t, rx in terms if rx.search(text)] == [], path.name


def test_the_decision_is_recorded_as_delegated():
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next(line for line in register.splitlines() if line.startswith(f"| {b17.DECISION} |"))
    decision = row.split(" | ")[2]
    endings = (" Proposed (delegated under DSBP-DEC-0040), pending the independent review.",
               " Decided (delegated under DSBP-DEC-0040).")
    assert decision.endswith(endings), "the decision cell's status sentence"
    if decision.endswith(endings[1]):
        assert "Independent reviewer (" in row, "a decided row quotes the independent review"
    assert "texts.csv" in decision


README_COUNTS = [  # each figure as the README states it
    "V5 falls from 1,031 to 1,030",
    "1 replacement",
    "B6's 12 source comments",
    "2 of V5's 1,030 failures",
    "the other 9 failures are on 7 scope notes",
    "1,019 are IRIs",
    "The core still has 556 processes, and 19 still cite nothing",
    "46 other literals",
]


def test_the_readme_states_the_counts():
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    for line in README_COUNTS:
        assert line in readme, line


def test_the_readmes_counts_are_the_built_cores(b16, built):
    g = built[0]
    failures = d.company_neutral(g)
    iris = [f for f in failures if f.startswith("V5: the IRI ")]
    literal = [f for f in failures if f not in iris]
    assert len(failures) == 1030 and len(iris) == 1019
    left = [f for f in literal if f not in LEFT]
    assert len(left) == 9
    assert all(" skos:scopeNote " in f for f in left)
    assert len({f.split(" ")[1] for f in left}) == 7
    assert len(d.processes(g)) == 556 and none_count(g) == 19
    kpi_store = [o for _, _, o in g if isinstance(o, Literal) and "KPI Store" in str(o) and "KPI Store 1.2" not in str(o)]
    assert len(kpi_store) == 46


# The list is refused when a row breaks its rules ------------------------------------------------------------------

def write(tmp_path, rows):
    path = tmp_path / "texts.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=b17.COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


def raw():
    with b17.TEXTS.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.mark.parametrize("change, message", [
    ({"field": "title"}, "is not one of"),
    ({"new": ""}, "must be given"),
    ({"reason": " "}, "needs its reason"),
    ({"new": "Governed definitions of MPC's business processes."}, "keeps"),
])
def test_a_broken_row_is_refused(tmp_path, change, message):
    rows = raw()
    rows[0] = {**rows[0], **change}
    with pytest.raises(ValueError, match=message):
        b17.read_texts(write(tmp_path, rows))


def test_two_rows_for_one_subject_and_field_are_refused(tmp_path):
    rows = raw()
    with pytest.raises(ValueError, match="one row for each"):
        b17.read_texts(write(tmp_path, [rows[0], {**rows[0], "new": rows[0]["new"] + " More."}]))


def test_a_row_whose_old_text_is_not_on_b16s_core_is_refused(b16):
    rows = b17.read_texts()
    g = rdflib.Graph()
    for t in b16[0]:
        g.add(t)
    bad = [{**rows[0], "old": rows[0]["old"] + " "}]
    with pytest.raises(ValueError, match="not the old text"):
        b17.apply(g, bad)


TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B7-sources" / "taxonomy-known.csv"
CODE_PROPERTIES = (str(d.CORE.evidenceRow), str(d.CORE.sourceRow), str(DCTERMS.identifier))


def taxonomy_failures(graph: rdflib.Graph, tmp_path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    graph.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), *(f"--code-property={c}" for c in CODE_PROPERTIES), str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    assert out.returncode == (1 if fails else 0), out.stderr
    return fails


def test_the_core_fails_check_taxonomy_only_where_listed(built, tmp_path):
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {row["id"]: 0 for row in known}
    unlisted = []
    for failure in taxonomy_failures(built[0], tmp_path):
        hits = [row["id"] for row in known if re.fullmatch(row["pattern"], failure)]
        if len(hits) == 1:
            got[hits[0]] += 1
        else:
            unlisted.append(failure)
    assert unlisted == []
    assert got == {row["id"]: int(row["count"]) for row in known}


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt"}


@pytest.fixture(scope="module")
def fresh_build(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    paths = {flag: out / path.name for flag, path in RELEASE_FILES.items()}
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"),
                    *[x for flag, path in paths.items() for x in (flag, str(path))]], check=True, cwd=HERE)
    return paths


@pytest.mark.parametrize("flag", sorted(RELEASE_FILES))
def test_the_release_file_is_what_the_script_writes(fresh_build, flag):
    assert RELEASE_FILES[flag].read_bytes() == fresh_build[flag].read_bytes()


def test_the_release_map_has_its_columns_and_unix_line_ends():
    data = RELEASE_FILES["--map-out"].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(RELEASE_FILES["--approved-out"]) == built[2]


def test_b3s_approved_list_is_gone():
    assert not (RELEASE / "migration" / "core-b3-approved.txt").exists()
