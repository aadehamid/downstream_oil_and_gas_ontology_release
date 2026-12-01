"""Tests for batch B20, the module's terms move to the new namespace, written before the release files were rebuilt
(validation first, DSBP-DEC-0011).

* The term map has exactly one row for each of the 104 module terms of B19's core (every subject with an rdf:type
  under the old module namespace): 26 object properties, 12 datatype properties, 2 annotation properties, 2 classes,
  11 code lists and 51 code-list values. Each new IRI is the old one's local path under the new namespace, and no two
  terms share one.
* No triple is lost or added: the built core is B19's with each term's IRI replaced, in every position, and nothing
  else; every literal, every label among them, is B19's.
* No old term IRI is left, and no term is left or minted in the old module namespace; what stays under the old
  namespace is the 639 canonical facts, the 256 source records, the 17 scoped sequences, the ontology's own IRI and its
  2 version IRIs.
* Check V5 falls from 1,029 to 925, losing exactly the 104 terms' IRI failures and gaining none.
* No process, process-map row or approved-list entry changes; 556 processes, 19 citing nothing, as before.
* Checks V2 (with the term map) to V4 and V6 to V8 pass (V1 is left to its pinned test), and the taxonomy gate
  (DSBP-DEC-0045) holds, with the code-list values' known failure now read under the new namespace.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B19's, and adds the term map.
"""
from __future__ import annotations

import collections
import csv
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import DCTERMS, RDFS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b20_build_candidate", HERE / "build_candidate.py")
b20 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b20)

IGNORE = frozenset({SKOS.notation})
V5_BEFORE, V5_AFTER = 1029, 925
IRIS_BEFORE, IRIS_AFTER = 1019, 915
OLD, NEW = "https://w3id.org/mpc/ontology/modules/core/", "https://w3id.org/ds-bp/ontology/"
KINDS = {"object property": 26, "datatype property": 12, "annotation property": 2, "class": 2, "code list": 11,
         "code-list value": 51}
MOVED = sum(KINDS.values())
# What stays under the old namespace, by the path after https://w3id.org/mpc/ontology/.
LEFT = {"fact": 639, "source": 256, "sequence": 17, "header": 3}
VERSIONS = LEFT["header"] - 1  # the ontology's own IRI and its version IRIs


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b19():
    return b20.B19.build()


@pytest.fixture(scope="module")
def built():
    return b20.build()


def rename(rows: list[dict]) -> dict:
    return {URIRef(r["baseline_iri"]): URIRef(r["new_iri"]) for r in rows}


def test_the_term_map_has_one_row_for_each_module_term(b19, built):
    rows = built[3]
    assert len(rows) == MOVED == 104
    assert sorted(r["baseline_iri"] for r in rows) == sorted(map(str, d.module_terms(b19[0])))
    assert collections.Counter(r["note"].split(";")[0] for r in rows) == KINDS
    assert {r["status"] for r in rows} == {"retained"}
    assert all(r["note"].endswith("(DSBP-DEC-0091)") for r in rows)


def test_each_new_iri_is_the_old_local_path_under_the_new_namespace(built):
    rows = built[3]
    for r in rows:
        assert r["baseline_iri"].startswith(OLD)
        assert r["new_iri"] == NEW + r["baseline_iri"][len(OLD):]
    assert len({r["new_iri"] for r in rows}) == len(rows)
    news = {r["new_iri"] for r in rows}
    assert NEW + "holdStatus" in news and NEW + "HoldStatus" in news and NEW + "hold-status/no-hold" in news


def test_no_triple_is_lost_or_added(b19, built):
    m = rename(built[3])
    expected = {(m.get(s, s), m.get(p, p), m.get(o, o)) for s, p, o in b19[0]}
    assert len(built[0]) == len(b19[0]) == len(expected)
    assert set(built[0]) == expected


def test_every_literal_and_label_is_b19s(b19, built):
    lits = lambda g: collections.Counter(o for o in g.objects() if isinstance(o, Literal))  # noqa: E731
    assert lits(built[0]) == lits(b19[0])
    m = rename(built[3])
    for old, new in m.items():
        for pred in (SKOS.prefLabel, RDFS.label, SKOS.definition, SKOS.notation):
            assert set(built[0].objects(new, pred)) == set(b19[0].objects(old, pred))


def test_no_old_term_iri_is_left(built):
    g = built[0]
    used = {x for t in g for x in t if isinstance(x, URIRef)}
    assert {URIRef(r["baseline_iri"]) for r in built[3]} & used == set()
    assert d.module_terms(g) == set()
    left = collections.Counter()
    for x in used:
        if str(x).startswith("https://w3id.org/mpc/"):
            path = str(x)[len("https://w3id.org/mpc/ontology/"):]
            left["header" if path.startswith("modules/core") else path.split("/")[0]] += 1
    assert left == LEFT


def test_the_facts_sources_and_sequences_now_point_at_the_moved_terms(built):
    g = built[0]
    assert len(set(g.subjects(RDF.type, URIRef(NEW + "CanonicalFact")))) == LEFT["fact"]
    assert len(set(g.subjects(RDF.type, URIRef(NEW + "ScopedSequence")))) == LEFT["sequence"]
    assert len(set(g.subjects(URIRef(NEW + "factSubject"), None))) == LEFT["fact"]


def test_v5_loses_only_the_terms_iri_failures(b19, built):
    before, after = d.company_neutral(b19[0]), d.company_neutral(built[0])
    assert len(before) == V5_BEFORE and len(after) == V5_AFTER
    gone = set(before) - set(after)
    assert gone == {f"V5: the IRI {r['baseline_iri']} contains 'MPC'" for r in built[3]}
    assert set(after) - set(before) == set()
    iris = [f for f in after if f.startswith("V5: the IRI ")]
    assert len([f for f in before if f.startswith("V5: the IRI ")]) == IRIS_BEFORE and len(iris) == IRIS_AFTER


def test_no_process_map_row_or_approval_changes(b19, built):
    assert built[1] == b19[1]
    assert built[2] == b19[2]
    assert d.processes(built[0]) == d.processes(b19[0])
    assert len(d.processes(built[0])) == 556 and none_count(built[0]) == 19


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved, term_rows = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.terms_moved(baseline, term_rows, g) == []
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


def test_the_new_namespace_is_written_with_the_dsbp_prefix(built):
    assert dict(built[0].namespaces())["dsbp"] == URIRef(NEW)
    text = (HERE.parents[1] / "ontology" / "core" / "core.ttl").read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{NEW}> ." in text.splitlines()
    assert "dsbp:accessDate a owl:AnnotationProperty" in text and "dsbp:holdStatus" in text
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)


def test_a_new_iri_already_in_use_is_refused(b19):
    g = rdflib.Graph()
    for t in b19[0]:
        g.add(t)
    g.add((URIRef(NEW + "holdStatus"), RDFS.label, Literal("taken")))
    with pytest.raises(ValueError, match="already in use"):
        b20.move(g)


def test_this_batchs_files_name_no_company_system():
    """The owner's rule: no company system name anywhere in the release, the migration map included."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()):
        if path.is_file() and path.suffix in {".md", ".csv", ".py"}:
            text = path.read_text(encoding="utf-8")
            assert [t for t, rx in terms if rx.search(text)] == [], path.name


# The records state the figures --------------------------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"


def figures(pattern: str, text: str) -> list[int]:
    """Every figure the pattern finds, read as a whole number on word boundaries, so a digit put in front fails."""
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def readme() -> str:
    return (HERE / "README.md").read_text(encoding="utf-8")


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


def test_the_readme_states_the_counts():
    text = readme()
    assert figures(r"V5 falls from N to N", text) == [V5_BEFORE, V5_AFTER] * 2
    assert figures(r"moves the module's N terms", text) == [MOVED]
    assert figures(r"its N properties and classes, its N code lists and their N values", text) == [42, 11, 51]
    assert figures(r"N object properties, N datatype properties, N annotation properties and N classes", text) == [
        26, 12, 2, 2]
    assert figures(r"N of V5's N failures are IRIs", text) == [IRIS_AFTER, V5_AFTER]
    assert figures(r"the N canonical facts, the N source records and the N scoped sequences", text) == [639, 256, 17]
    assert figures(r"still has N processes, and N still cite nothing", text) == [556, 19]
    assert figures(r"the N code-list values that have no notation", text) == [46]
    assert figures(r"Check V5 failed N times", text) == [IRIS_BEFORE]
    assert figures(r"its N version IRIs", text) == [VERSIONS, VERSIONS]
    assert figures(r"the scheme of the N processes", text) == [556]
    assert figures(r"The other N are", text) == [V5_AFTER - IRIS_AFTER]
    assert figures(r"N failures on N scope notes", text) == [9, 7]
    assert 1 + 9 == V5_AFTER - IRIS_AFTER  # the assumption's definition and the scope notes' failures


def test_the_readme_counts_the_moved_properties_the_approved_list_names(built):
    props = [r["new_iri"] for r in built[3] if r["note"].split(";")[0].endswith("property")]
    named = [p for p in props if d.local_id(p) in built[2]]
    assert figures(r"N of the N moved properties", readme()) == [len(named), len(props)] == [25, 40]


def test_the_readmes_table_matches_the_term_map(built):
    rows = [line for line in readme().splitlines() if line.startswith("| ") and "|" in line[2:]]
    table = {c[0]: int(c[1]) for c in ([x.strip() for x in r.strip("|").split("|")] for r in rows)
             if c[0] in KINDS}
    assert table == KINDS


def test_the_decision_row_holds_the_rule_and_the_figures():
    text = row(b20.DECISION)
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert f"`{NEW}`" in decision and "local path" in decision
    assert figures(r"V5 falls from N to N", decision) == [V5_BEFORE, V5_AFTER]
    assert figures(r"moves the module's N terms", decision) == [MOVED]
    assert figures(r"N processes, N citing nothing", decision) == [556, 19]
    assert figures(r"\(N properties and classes, N code lists and their N values\)", decision) == [
        MOVED - KINDS["code list"] - KINDS["code-list value"], KINDS["code list"], KINDS["code-list value"]]
    assert figures(r"losing only the N terms' IRI failures", decision) == [MOVED]
    assert figures(r"the N canonical facts, the N source records and the N scoped sequences", decision) == [
        LEFT["fact"], LEFT["source"], LEFT["sequence"]]
    assert figures(r"its N version IRIs", decision) == [VERSIONS]
    assert figures(r"the N code-list values that have none", decision) == [46]
    assert figures(r"moving the N items", text) == [IRIS_BEFORE]
    assert "`governedBy`" in decision and "never merged" in decision
    assert "cmsg_" not in text and "Yes, move them" in text and "decision card of 2026-12-01" in text


def test_build_status_states_the_v5_figure():
    status = (HERE.parents[1] / "BUILD-STATUS.md").read_text(encoding="utf-8")
    assert figures(r"V5's N company-term failures", status) == [V5_AFTER, V5_AFTER]
    assert figures(r"N before batch B20", status) == [V5_BEFORE, V5_BEFORE]
    assert figures(r"so that N of the N are IRIs", status) == [IRIS_AFTER, V5_AFTER]
    assert figures(r"the N canonical facts, the N source records, the N scoped sequences", status) == [
        LEFT["fact"], LEFT["source"], LEFT["sequence"]]
    assert figures(r"its N version IRIs", status) == [VERSIONS]
    assert figures(r"the module's N terms, its N properties and classes, its N code lists and their N values",
                   status) == [MOVED, MOVED - KINDS["code list"] - KINDS["code-list value"], KINDS["code list"],
                               KINDS["code-list value"]]


# The dated notes in earlier batches' records state this batch's figures
NOTED = ["B11-company-traces/README.md", "B12-parked-changes/README.md", "B12-parked-changes/build_candidate.py",
         "B17-core-header/README.md", "B19-core-title/README.md"]


@pytest.mark.parametrize("name", NOTED)
def test_the_dated_notes_state_this_batchs_figures(name):
    text = " ".join((HERE.parent / name).read_text(encoding="utf-8").split())
    moved = figures(r"moves the module's N terms", text)
    remain = figures(r"so N such IRIs remain", text)
    assert moved and set(moved) == {MOVED}
    assert remain and set(remain) == {IRIS_AFTER} and len(remain) == len(moved)
    assert set(figures(r"V5 counts N failures", text)) <= {V5_AFTER}


def test_nine_pairs_of_new_iris_differ_only_in_case(built):
    news = [r["new_iri"] for r in built[3]]
    folded = collections.Counter(n.casefold() for n in news)
    assert sum(1 for n in folded.values() if n > 1) == 9 and max(folded.values()) == 2


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE / "taxonomy-known.csv"
CODE_PROPERTIES = (NEW + "evidenceRow", NEW + "sourceRow", str(DCTERMS.identifier))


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
    got = {r["id"]: 0 for r in known}
    unlisted = []
    for failure in taxonomy_failures(built[0], tmp_path):
        hits = [r["id"] for r in known if re.fullmatch(r["pattern"], failure)]
        if len(hits) == 1:
            got[hits[0]] += 1
        else:
            unlisted.append(failure)
    assert unlisted == []
    assert got == {r["id"]: int(r["count"]) for r in known}


def test_the_known_list_differs_from_b7s_only_in_the_code_lists_namespace_and_reason():
    with KNOWN.open(encoding="utf-8") as fh:
        mine = {r["id"]: r for r in csv.DictReader(fh)}
    with (HERE.parent / "B7-sources" / "taxonomy-known.csv").open(encoding="utf-8") as fh:
        b7 = {r["id"]: r for r in csv.DictReader(fh)}
    assert set(mine) == set(b7)
    for k in mine:
        if k != "TX-1":
            assert mine[k] == b7[k]
    assert mine["TX-1"]["pattern"] == b7["TX-1"]["pattern"].replace(
        r"https://w3id\.org/mpc/ontology/modules/core/", r"https://w3id\.org/ds-bp/ontology/")
    assert mine["TX-1"]["count"] == b7["TX-1"]["count"] == "46"


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv"}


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


@pytest.mark.parametrize("flag", ["--map-out", "--term-map-out"])
def test_the_release_maps_have_their_columns_and_unix_line_ends(flag):
    data = RELEASE_FILES[flag].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(RELEASE_FILES["--approved-out"]) == built[2]


def test_the_release_term_map_passes_v2(baseline, built):
    assert d.terms_moved(baseline, d.read_map(RELEASE_FILES["--term-map-out"]), d.load(RELEASE_FILES["--out"])) == []


def test_b3s_approved_list_is_gone():
    assert not (RELEASE / "migration" / "core-b3-approved.txt").exists()
