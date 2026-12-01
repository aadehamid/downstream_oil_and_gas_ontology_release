"""Tests for batch B21, the source records move to the new namespace, written before the release files were rebuilt
(validation first, DSBP-DEC-0011).

* Every one of the 256 source records left under the old source namespace has a disposition under the evidence rules,
  and none is internal: 253 are APQC's framework kept as a crosswalk only (its 7.2.2 record, its 251 elements and 1.2's
  unversioned record), 2 are public works with no public copy found yet, and 1 is a glossary nothing cites.
* The source map has exactly one row for each of the 302 source records the baseline names under the old source
  namespace: the 256 this batch moves (`retained`), the 45 batch B6 re-pointed to their web addresses (`modified`) and
  the private workbook B6 removed (`excluded`). Each moved record's new IRI is its old local path under the new source
  namespace, and no two records share one.
* No triple is lost or added: the built core is B20's with each record's IRI replaced, in every position, and nothing
  else; every literal is B20's.
* No IRI is left in the old source namespace; what stays under the old namespace is the 639 canonical facts, the 17
  scoped sequences, the ontology's own IRI and its 2 version IRIs. Every citation and reference of a moved record,
  from a process or from another record, points at its new IRI.
* Check V5 falls from 925 to 669, losing exactly the 256 records' IRI failures and gaining none.
* No process, process-map row, approved-list entry or term-map row changes; 556 processes, 19 citing nothing.
* Checks V2 (with the term map and the source map) to V4 and V6 to V8 pass (V1 is left to its pinned test), and the
  taxonomy gate (DSBP-DEC-0045) holds, with the source's known failure now read under the new namespace.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B20's, and adds the source map.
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
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b21_build_candidate", HERE / "build_candidate.py")
b21 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b21)

IGNORE = frozenset({SKOS.notation})
V5_BEFORE, V5_AFTER = 925, 669
IRIS_BEFORE, IRIS_AFTER = 915, 659
OLD, NEW = "https://w3id.org/mpc/ontology/source/", "https://w3id.org/ds-bp/ontology/source/"
MOVED = 256
DISPOSITIONS = {"crosswalk only": 253, "public work with no public copy found yet": 2,
                "public glossary that nothing cites": 1}
STATUSES = {"retained": 256, "modified": 45, "excluded": 1}
# What stays under the old namespace, by the path after https://w3id.org/mpc/ontology/.
LEFT = {"fact": 639, "sequence": 17, "header": 3}


def none_count(g: rdflib.Graph) -> int:
    return sum(1 for s in d.processes(g) if not any(g.objects(s, DCTERMS.source)))


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b20():
    return b21.B20.build()


@pytest.fixture(scope="module")
def built():
    return b21.build()


def moved_rows(built) -> list[dict]:
    return [r for r in built[4] if r["status"] == "retained"]


def rename(rows: list[dict]) -> dict:
    return {URIRef(r["baseline_iri"]): URIRef(r["new_iri"]) for r in rows}


def test_every_record_left_has_a_disposition_and_none_is_internal(b20):
    g = b20[0]
    records = d.source_records(g)
    assert len(records) == MOVED
    kinds = collections.Counter(b21.disposition(g, r).split(":")[0].split(";")[0].split(" (")[0] for r in records)
    assert kinds == DISPOSITIONS
    notes = collections.Counter(b21.disposition(g, r) for r in records)
    assert notes[b21.ELEMENT] == 250 and notes[b21.UNREFERENCED_ELEMENT] == 1
    assert all(d._public(g, r) != ["a public source (this one is internal)"] for r in records)
    assert not any(d.INTERNAL_SOURCE.search(str(x)) for r in records for x in [r, *g.objects(r, None)])


def test_a_record_with_no_disposition_is_refused(b20):
    g = rdflib.Graph()
    for t in b20[0]:
        g.add(t)
    g.add((URIRef(OLD + "unexplained"), RDF.type, DCTERMS.BibliographicResource))
    with pytest.raises(ValueError, match="no disposition"):
        b21.move(g)


def test_the_source_map_has_one_row_for_each_baseline_record(baseline, built):
    rows = built[4]
    assert len(rows) == 302 == len(d.source_records(baseline))
    assert sorted(r["baseline_iri"] for r in rows) == sorted(map(str, d.source_records(baseline)))
    assert collections.Counter(r["status"] for r in rows) == STATUSES
    assert all(r["note"].endswith("(DSBP-DEC-0092)") for r in moved_rows(built))
    with b21.B6_REGISTER.open(encoding="utf-8") as fh:
        b6 = {OLD + r["id"]: r["url"] for r in csv.DictReader(fh) if r["disposition"] != "not-found"}
    assert {r["baseline_iri"]: r["new_iri"] for r in rows if r["status"] == "modified"} == b6
    assert [r["baseline_iri"] for r in rows if r["status"] == "excluded"] == [b21.WORKBOOK]


def test_each_new_iri_is_the_old_local_path_under_the_new_namespace(b20, built):
    rows = moved_rows(built)
    assert sorted(r["baseline_iri"] for r in rows) == sorted(map(str, d.source_records(b20[0])))
    for r in rows:
        assert r["baseline_iri"].startswith(OLD)
        assert r["new_iri"] == NEW + r["baseline_iri"][len(OLD):]
    assert len({r["new_iri"] for r in built[4] if r["new_iri"]}) == len([r for r in built[4] if r["new_iri"]])
    news = {r["new_iri"] for r in rows}
    assert {NEW + "src-ccro-002a", NEW + "apqc-pcf-7.2.2", NEW + "apqc-pcf-7.2.2/element/10003"} <= news


def test_no_triple_is_lost_or_added(b20, built):
    m = rename(moved_rows(built))
    expected = {(m.get(s, s), p, m.get(o, o)) for s, p, o in b20[0]}
    assert len(built[0]) == len(b20[0]) == len(expected)
    assert set(built[0]) == expected


def test_every_literal_is_b20s(b20, built):
    lits = lambda g: collections.Counter(o for o in g.objects() if isinstance(o, Literal))  # noqa: E731
    assert lits(built[0]) == lits(b20[0])
    for old, new in rename(moved_rows(built)).items():
        assert set(built[0].predicate_objects(new)) == {(p, rename(moved_rows(built)).get(o, o))
                                                        for p, o in b20[0].predicate_objects(old)}


def test_no_iri_is_left_in_the_old_source_namespace(built):
    g = built[0]
    used = {x for t in g for x in t if isinstance(x, URIRef)}
    assert {x for x in used if str(x).startswith(OLD)} == set()
    left = collections.Counter()
    for x in used:
        if str(x).startswith("https://w3id.org/mpc/"):
            path = str(x)[len("https://w3id.org/mpc/ontology/"):]
            left["header" if path.startswith("modules/core") else path.split("/")[0]] += 1
    assert left == LEFT


def test_every_citation_and_reference_points_at_the_new_iri(b20, built):
    m = rename(moved_rows(built))
    for pred, n in ((DCTERMS.source, 299), (DCTERMS.references, 498), (DCTERMS.isPartOf, 251)):
        before = [(s, o) for s, o in b20[0].subject_objects(pred) if o in m]
        after = [(s, o) for s, o in built[0].subject_objects(pred) if str(o).startswith(NEW)]
        assert len(before) == len(after) == n
        assert {(m.get(s, s), m[o]) for s, o in before} == set(after)


def test_v5_loses_only_the_records_iri_failures(b20, built):
    before, after = d.company_neutral(b20[0]), d.company_neutral(built[0])
    assert len(before) == V5_BEFORE and len(after) == V5_AFTER
    assert set(before) - set(after) == {f"V5: the IRI {r['baseline_iri']} contains 'MPC'" for r in moved_rows(built)}
    assert set(after) - set(before) == set()
    iris = [f for f in after if f.startswith("V5: the IRI ")]
    assert len([f for f in before if f.startswith("V5: the IRI ")]) == IRIS_BEFORE and len(iris) == IRIS_AFTER


def test_no_process_map_row_approval_or_term_changes(b20, built):
    assert built[1] == b20[1]
    assert built[2] == b20[2]
    assert built[3] == b20[3]
    assert d.processes(built[0]) == d.processes(b20[0])
    assert len(d.processes(built[0])) == 556 and none_count(built[0]) == 19


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved, term_rows, source_rows = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.terms_moved(baseline, term_rows, g) == []
    assert d.sources_moved(baseline, source_rows, g) == []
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


def test_a_new_iri_already_in_use_is_refused(b20):
    g = rdflib.Graph()
    for t in b20[0]:
        g.add(t)
    g.add((URIRef(NEW + "src-ccro-002a"), DCTERMS.title, Literal("taken")))
    with pytest.raises(ValueError, match="already in use"):
        b21.move(g)


def test_this_batchs_files_name_no_company_system():
    """The owner's rule: no company system name anywhere in the release, the migration map included."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()) + [HERE.parents[1] / "migration" / "core-source-map.csv"]:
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
    assert figures(r"moves the N source records", text) == [MOVED]
    assert figures(r"accounts for all N", text) == [302]
    assert figures(r"the N batch B6 re-pointed", text) == [45]
    assert figures(r"N of V5's N failures are IRIs", text) == [IRIS_AFTER, V5_AFTER]
    assert figures(r"the N canonical facts and the N scoped sequences", text) == [639, 17]
    assert figures(r"still has N processes, and N still cite nothing", text) == [556, 19]
    assert figures(r"its N elements", text) == [251]
    assert figures(r"N of them referenced by a process", text) == [250]
    # The second statement of each figure (round 1's finding 4)
    cites = figures(r"N citations by `dcterms:source`, N references by `dcterms:references` and the N elements'", text)
    assert cites == [299, 498, 251]
    assert figures(r"Crosswalk only \(N\)", text) == [DISPOSITIONS["crosswalk only"]]
    public = DISPOSITIONS["public work with no public copy found yet"]
    assert figures(r"public copy found yet \(N\)", text) == [public]
    assert figures(r"the N this batch moves", text) == figures(r"\x4eone of the N", text) == [MOVED]
    assert figures(r"N moved, N re-pointed", text) == [STATUSES["retained"], STATUSES["modified"]]
    assert figures(r"The other N", text) == [V5_AFTER - IRIS_AFTER]
    assert figures(r"N failures on N scope notes", text) == [9, 7]
    assert figures(r"its N version IRIs", text) == [LEFT["header"] - 1]


def test_the_readmes_table_matches_the_dispositions():
    rows = [line for line in readme().splitlines() if line.startswith("| ") and "|" in line[2:]]
    table = {c[0]: int(c[1]) for c in ([x.strip() for x in r.strip("|").split("|")] for r in rows)
             if c[0] in DISPOSITIONS or c[0] == "internal"}
    assert table == {**DISPOSITIONS, "internal": 0}


def test_the_decision_row_holds_the_rule_and_the_figures():
    text = row(b21.DECISION)
    decision = text.split(" | ")[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert f"`{NEW}`" in decision and "local path" in decision
    assert figures(r"V5 falls from N to N", decision) == [V5_BEFORE, V5_AFTER]
    assert figures(r"moves the N source records", decision) == [MOVED]
    assert figures(r"N processes, N citing nothing", decision) == [556, 19]
    assert figures(r"N are APQC's framework", decision) == [DISPOSITIONS["crosswalk only"]]
    assert figures(r"its N elements \(N referenced by a process", decision) == [251, 250]
    public = DISPOSITIONS["public work with no public copy found yet"]
    assert figures(r"N are public works batch B6 found no", decision) == [public]
    assert figures(r"one row for each of the N source records", decision) == [sum(STATUSES.values())]
    assert figures(r"the N batch B6 re-pointed", decision) == [STATUSES["modified"]]
    assert figures(r"the N canonical facts and the N scoped seque", decision) == [LEFT["fact"], LEFT["sequence"]]
    assert figures(r"its N version IRIs", decision) == [LEFT["header"] - 1]
    assert "cmsg_" not in text and "Yes, move them" in text and "decision card of 2026-12-01" in text


def test_build_status_states_the_v5_figure():
    status = (HERE.parents[1] / "BUILD-STATUS.md").read_text(encoding="utf-8")
    assert figures(r"V5's N company-term failures", status) == [V5_AFTER, V5_AFTER]
    assert figures(r"N before batch B21", status) == [V5_BEFORE, V5_BEFORE]
    assert figures(r"(?:proposed|decided)\): the N source records left", status) == [MOVED]
    assert figures(r"moves the N source records", status) == [MOVED]
    assert figures(r"N APQC crosswalk records, N public works", status) == [
        DISPOSITIONS["crosswalk only"], DISPOSITIONS["public work with no public copy found yet"]]
    assert figures(r"accounts for all N of the baseline's", status) == [sum(STATUSES.values())]
    assert figures(r"so that N of the N are IRIs", status) == [IRIS_AFTER, V5_AFTER]


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE / "taxonomy-known.csv"
DSBP = "https://w3id.org/ds-bp/ontology/"
CODE_PROPERTIES = (DSBP + "evidenceRow", DSBP + "sourceRow", str(DCTERMS.identifier))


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


def test_the_known_list_differs_from_b20s_only_in_the_sources_namespace_and_reason():
    with KNOWN.open(encoding="utf-8") as fh:
        mine = {r["id"]: r for r in csv.DictReader(fh)}
    with (HERE.parent / "B20-module-namespace" / "taxonomy-known.csv").open(encoding="utf-8") as fh:
        b20 = {r["id"]: r for r in csv.DictReader(fh)}
    assert set(mine) == set(b20)
    for k in mine:
        if k != "TX-4":
            assert mine[k] == b20[k]
    assert mine["TX-4"]["pattern"] == b20["TX-4"]["pattern"].replace(
        r"https://w3id\.org/mpc/ontology/(modules/core>", r"https://w3id\.org/(mpc/ontology/modules/core>").replace(
        r"|source/apqc", r"|ds-bp/ontology/source/apqc")
    assert mine["TX-4"]["count"] == b20["TX-4"]["count"] == "2"
    assert mine["TX-4"]["reason"].startswith(b20["TX-4"]["reason"]) and "(DSBP-DEC-0092)" in mine["TX-4"]["reason"]


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv",
                 "--source-map-out": RELEASE / "migration" / "core-source-map.csv"}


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


@pytest.mark.parametrize("flag", ["--map-out", "--term-map-out", "--source-map-out"])
def test_the_release_maps_have_their_columns_and_unix_line_ends(flag):
    data = RELEASE_FILES[flag].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(RELEASE_FILES["--approved-out"]) == built[2]


def test_the_release_maps_pass_v2(baseline):
    core = d.load(RELEASE_FILES["--out"])
    assert d.terms_moved(baseline, d.read_map(RELEASE_FILES["--term-map-out"]), core) == []
    assert d.sources_moved(baseline, d.read_map(RELEASE_FILES["--source-map-out"]), core) == []


def test_the_release_core_holds_no_excluded_or_re_pointed_source_under_the_new_namespace():
    core = d.load(RELEASE_FILES["--out"])
    rows = [r for r in d.read_map(RELEASE_FILES["--source-map-out"]) if r["status"] != "retained"]
    assert len(rows) == STATUSES["modified"] + STATUSES["excluded"]
    held = {str(x) for t in core for x in t if isinstance(x, URIRef)}
    assert not {d.moved_source_iri(r["baseline_iri"]) for r in rows} & held


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)


def test_b3s_approved_list_is_gone():
    assert not (RELEASE / "migration" / "core-b3-approved.txt").exists()
