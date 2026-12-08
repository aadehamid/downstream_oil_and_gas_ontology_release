"""Tests for dsbp_checks.py.

Two kinds of test, following the validation-first rule (decision DSBP-DEC-0011):

* On the untouched baseline, used as an "identity" candidate, the checks that guard what must not change pass,
  and the neutrality check V5 fails, because the baseline still names company systems.
* Each check is shown failing on a deliberately broken copy, so we know it can catch the mistake it is for.

Run from the repository root:

    uv run --with rdflib --with pyshacl --with owlready2 --with pytest python -m pytest ds_business_process/validation
"""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dsbp_checks as d  # noqa: E402


@pytest.fixture(scope="session")
def baseline() -> rdflib.Graph:
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="session")
def rows(baseline) -> list[dict]:
    """Every baseline process under a new neutral ID (DSBP-DEC-0031): retained, or deprecated where the baseline
    already deprecates it."""
    return [{"baseline_iri": str(s), "new_iri": f"{d.NEW_PROC}DSBP-P-{i:06d}",
             "status": "deprecated" if (s, OWL.deprecated, Literal(True)) in baseline else "retained", "note": ""}
            for i, s in enumerate(sorted(d.processes(baseline), key=str), start=1)]


@pytest.fixture(scope="session")
def candidate(baseline, rows) -> rdflib.Graph:
    """The baseline with every process IRI replaced by its new one, and nothing else changed."""
    m = {URIRef(r["baseline_iri"]): URIRef(r["new_iri"]) for r in rows}
    out = rdflib.Graph()
    for s, p, o in baseline:
        out.add((m.get(s, s), p, m.get(o, o)))
    return out


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    out.namespace_manager = g.namespace_manager
    return out


def java_works() -> bool:
    """A real Java, not a stub that only sits on the PATH (as macOS ships one)."""
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def some_process(g: rdflib.Graph, at_level: int) -> URIRef:
    return sorted(s for s in d.processes(g) if d.level(g, s) == at_level)[0]


# The baseline as an identity candidate ---------------------------------------------------------------------------
def test_baseline_has_the_recorded_shape(baseline):
    procs = d.processes(baseline)
    assert len(procs) == 707
    counts = {}
    for s in procs:
        counts[d.level(baseline, s)] = counts.get(d.level(baseline, s), 0) + 1
    assert counts == {0: 2, 1: 10, 2: 13, 3: 48, 4: 137, 5: 474, 6: 23}


def test_v1_passes_on_the_real_releases():
    # Pinned (scripts/pinned-tests.txt): it asks whether 1.2's releases are still as shipped, so it fails, as it should,
    # in a tree where the runner has cut a correction release. The V1 tests below build their own releases and still run.
    assert d.baseline_untouched() == []


def test_identity_passes_v2_v3_v7(baseline, rows, candidate):
    assert d.nothing_lost(baseline, rows, candidate) == []
    assert d.only_approved_changed(baseline, candidate, rows, set()) == []
    assert d.relationships_kept(baseline, candidate, rows) == []


def test_identity_v4_finds_only_the_two_known_missing_definitions(baseline):
    # CM-1-1-4-6 also lacks a definition, but it is retired (owl:deprecated), so V4 does not require one.
    fails = d.structure(baseline)
    assert sorted(fails) == sorted(f"V4: {x} has no definition" for x in ("CM-1-1-3-5-3", "CM-1-1-4-6-1"))


def test_identity_passes_v6_because_no_definition_changed(baseline, rows, candidate):
    assert d.evidence(baseline, candidate, rows) == []


def test_v5_is_red_on_the_baseline(baseline):
    fails = d.company_neutral(baseline)
    assert any("'XPIMS'" in f for f in fails)
    assert any("'DPO'" in f for f in fails)


# Each check fails on a deliberately broken copy -------------------------------------------------------------------
def test_v1_fails_when_one_byte_changes(tmp_path):
    rel = tmp_path / "releases"
    shutil.copytree(d.RELEASES / "core" / "2.4.0", rel / "core" / "2.4.0")
    f = rel / "core" / "2.4.0" / "core.ttl"
    data = bytearray(f.read_bytes())
    data[-2] = ord(" ") if data[-2] != ord(" ") else ord("\t")
    f.write_bytes(bytes(data))
    core_only = {k: v for k, v in d.read_manifest_list().items() if k.startswith("core/2.4.0/")}
    assert d.baseline_untouched(rel, core_only) == ["V1: core/2.4.0/core.ttl differs from its manifest hash"]


def test_v2_fails_when_a_row_is_dropped(baseline, rows):
    fails = d.nothing_lost(baseline, rows[1:])
    assert fails == [f"V2: {rows[0]['baseline_iri']} has 0 rows in the migration map; it needs exactly one"]


def test_v2_fails_on_a_duplicate_a_bad_status_and_an_unexplained_exclusion(baseline, rows):
    broken = [dict(r) for r in rows] + [dict(rows[0])]
    broken[1]["status"] = "kept"
    broken[2]["status"], broken[2]["note"] = "excluded", ""
    fails = d.nothing_lost(baseline, broken)
    assert any("has 2 rows" in f for f in fails)
    assert any("unknown status 'kept'" in f for f in fails)
    assert any("excluded with no reason" in f for f in fails)


def test_v2_fails_when_a_kept_concept_keeps_its_old_code_or_shares_a_new_id(baseline, rows):
    broken = [dict(r) for r in rows]
    broken[0]["new_iri"] = broken[0]["baseline_iri"]          # the old, place-shaped code carried over
    broken[2]["new_iri"] = broken[1]["new_iri"]               # two concepts under one new ID
    fails = d.nothing_lost(baseline, broken)
    assert any("is not a neutral ID" in f for f in fails)
    assert any("is given to 2 baseline processes" in f for f in fails)


def test_v3_fails_when_a_concept_outside_the_list_changes(baseline, rows, candidate):
    g = copy(candidate)
    s = some_process(g, 5)
    g.set((s, SKOS.prefLabel, Literal("Changed without approval", lang="en")))
    fails = d.only_approved_changed(baseline, g, rows, set())
    old = next(r["baseline_iri"] for r in rows if r["new_iri"] == str(s))
    assert len(fails) == 1 and fails[0].startswith(f"V3: {d.local_id(old)} (now {d.local_id(str(s))}) changed")
    assert d.only_approved_changed(baseline, g, rows, {d.local_id(str(s))}) == []   # approved by new ID
    assert d.only_approved_changed(baseline, g, rows, {d.local_id(old)}) == []      # or by old code


def test_v4_fails_on_a_cycle(baseline):
    g = copy(baseline)
    child = some_process(g, 2)
    parent = g.value(child, SKOS.broader)
    g.add((parent, SKOS.broader, child))
    assert any("cycle" in f for f in d.structure(g))


def test_v4_fails_on_a_deleted_definition_a_second_parent_and_a_duplicate_label(baseline):
    g = copy(baseline)
    a, b = sorted(s for s in d.processes(g) if d.level(g, s) == 4)[:2]
    g.remove((a, SKOS.definition, None))
    other = next(x for x in sorted(d.processes(g), key=str)
                 if d.level(g, x) == 3 and x != g.value(a, SKOS.broader))
    g.add((a, SKOS.broader, other))
    g.set((b, SKOS.prefLabel, g.value(some_process(g, 5), SKOS.prefLabel)))
    fails = d.structure(g)
    assert f"V4: {d.local_id(str(a))} has no definition" in fails
    assert any(f.startswith(f"V4: {d.local_id(str(a))} at level 4 has 2 parents") for f in fails)
    assert any("is shared by" in f for f in fails)


def test_v4_fails_on_a_level_jump(baseline):
    g = copy(baseline)
    s = some_process(g, 5)
    g.set((s, d.CORE.taxonomyLevel, Literal(6)))
    assert any(f"{d.local_id(str(s))} is level 6 under a level-4 parent" in f for f in d.structure(g))


def test_v5_fails_when_xpims_is_put_back_into_one_label(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nXPIMS,yes,system,test\n", encoding="utf-8")
    g = rdflib.Graph()
    s = URIRef(d.DSBP + "process/X-1")
    g.add((s, d.DSBP.taxonomyLevel, Literal(0)))
    g.add((s, SKOS.prefLabel, Literal("Run the refinery planning model", lang="en")))
    g.add((s, SKOS.example, Literal("for example in a commercial planning model", lang="en")))
    assert d.company_neutral(g, terms) == []          # skos:example may name a product the register does not list
    g.set((s, SKOS.prefLabel, Literal("Run XPIMS", lang="en")))
    assert len(d.company_neutral(g, terms)) == 1
    g.set((s, SKOS.prefLabel, Literal("Run XPIMS-based model", lang="en")))  # a hyphen does not hide the term
    assert len(d.company_neutral(g, terms)) == 1


def test_v5_reads_examples_other_subjects_and_the_new_namespace(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nXPIMS,yes,system,test\nMPC,yes,company,test\n", encoding="utf-8")
    s = URIRef(d.DSBP + "process/X-1")
    for prop, subject, text in [
            (SKOS.example, s, "Runs in XPIMS"),                                 # a company-built system as example
            (d.DSBP.primaryPurpose, s, "Uses an MPC-owned tool"),               # a module property, new namespace
            (RDFS.comment, URIRef(d.DSBP + "SomeClass"), "Uses an MPC-owned tool"),  # not a process
            (SKOS.definition, URIRef(d.DSBP + "system/X"), "Uses an MPC-owned tool")]:
        g = rdflib.Graph()
        g.add((s, d.DSBP.taxonomyLevel, Literal(0)))
        g.add((subject, prop, Literal(text, lang="en")))
        assert len(d.company_neutral(g, terms)) == 1, prop
    g = rdflib.Graph()
    g.add((s, SKOS.example, Literal("MPC calls this a planning cycle", lang="en")))  # a company name may stand here
    assert d.company_neutral(g, terms) == []


def test_v6_fails_when_a_changed_definition_has_no_complete_public_source(baseline, rows, candidate):
    g = copy(candidate)
    s = some_process(g, 5)
    g.set((s, SKOS.definition, Literal("A new public definition.", lang="en")))
    g.remove((s, DCTERMS.source, None))
    src = URIRef("https://example.org/standard")
    g.add((s, DCTERMS.source, src))
    for p, o in [(DCTERMS.title, "A standard"), (DCTERMS.publisher, "A body"),
                 (DCTERMS.hasVersion, "1.0"), (d.DSBP.accessDate, "2026-11-24")]:
        g.add((src, p, Literal(o)))
    assert d.evidence(baseline, g, rows) == []
    g.remove((src, d.DSBP.accessDate, None))
    fails = d.evidence(baseline, g, rows)
    assert len(fails) == 1 and "access date" in fails[0]


def test_v6_refuses_the_internal_workbook_as_evidence(baseline, rows, candidate):
    g = copy(candidate)
    s = some_process(g, 5)
    g.set((s, SKOS.definition, Literal("A new definition.", lang="en")))
    g.remove((s, DCTERMS.source, None))
    g.add((s, DCTERMS.source, URIRef("urn:step3c-definition-workbook")))
    assert any("internal" in f for f in d.evidence(baseline, g, rows))


def test_v7_fails_when_one_fact_is_deleted(baseline, rows, candidate):
    procs = d.processes(baseline)
    facts = [(s, p, o) for s, p, o in baseline
             if s in procs and o in procs and str(p).startswith(str(d.CORE))]
    assert facts, "the baseline should hold process-to-process statements in the core namespace"
    m = {URIRef(r["baseline_iri"]): URIRef(r["new_iri"]) for r in rows}
    s, p, o = sorted(facts)[0]
    g = copy(candidate)
    g.remove((m[s], p, m[o]))
    assert len(d.relationships_kept(baseline, g, rows, set())) == 1

def test_v8_passes_a_consistent_graph_and_fails_a_contradiction():
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    ex = rdflib.Namespace("https://example.org/t#")
    g = rdflib.Graph()
    g.add((URIRef("https://example.org/t"), RDF.type, OWL.Ontology))
    for c in (ex.A, ex.B):
        g.add((c, RDF.type, OWL.Class))
    g.add((ex.A, OWL.disjointWith, ex.B))
    g.add((ex.x, RDF.type, OWL.NamedIndividual))
    g.add((ex.x, RDF.type, ex.A))
    assert d.logic(g) == []
    g.add((ex.x, RDF.type, ex.B))
    assert d.logic(g) == ["V8: the reasoner found the candidate inconsistent"]


def test_v8_runs_on_the_baseline(baseline):
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    assert d.logic(baseline) == []


def test_v8_reads_an_xsd_date_range_and_still_finds_a_contradiction():
    """HermiT refuses xsd:date, which the OWL 2 datatype map leaves out (batch B32's validFrom). V8 reads such a
    range as rdfs:Literal, so the check runs and still finds a contradiction elsewhere."""
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    ex = rdflib.Namespace("https://example.org/v#")
    g = rdflib.Graph()
    g.add((URIRef("https://example.org/v"), RDF.type, OWL.Ontology))
    g.add((ex.validFrom, RDF.type, OWL.DatatypeProperty))
    g.add((ex.validFrom, RDFS.range, XSD.date))
    for c in (ex.A, ex.B):
        g.add((c, RDF.type, OWL.Class))
    g.add((ex.A, OWL.disjointWith, ex.B))
    g.add((ex.x, RDF.type, OWL.NamedIndividual))
    g.add((ex.x, RDF.type, ex.A))
    assert d.logic(g) == []
    g.add((ex.x, RDF.type, ex.B))
    assert d.logic(g) == ["V8: the reasoner found the candidate inconsistent"]
    assert XSD.date in d.NOT_OWL2_DATATYPES and XSD.dateTime not in d.NOT_OWL2_DATATYPES


def test_v8_reads_the_two_duration_subtypes():
    """xsd:yearMonthDuration and xsd:dayTimeDuration are outside the OWL 2 datatype map too: a range in either runs."""
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    ex = rdflib.Namespace("https://example.org/w#")
    for dt in (XSD.yearMonthDuration, XSD.dayTimeDuration):
        assert dt in d.NOT_OWL2_DATATYPES
        g = rdflib.Graph()
        g.add((URIRef("https://example.org/w"), RDF.type, OWL.Ontology))
        g.add((ex.prop, RDF.type, OWL.DatatypeProperty))
        g.add((ex.prop, RDFS.range, dt))
        assert d.logic(g) == [], dt


def test_v8_finds_an_unsatisfiable_class():
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    ex = rdflib.Namespace("https://example.org/u#")
    g = rdflib.Graph()
    g.add((URIRef("https://example.org/u"), RDF.type, OWL.Ontology))
    for c in (ex.A, ex.B):
        g.add((c, RDF.type, OWL.Class))
    g.add((ex.A, OWL.disjointWith, ex.B))
    g.add((ex.C, RDF.type, OWL.Class))
    g.add((ex.C, RDFS.subClassOf, ex.A))
    assert d.logic(g) == []
    g.add((ex.C, RDFS.subClassOf, ex.B))   # C is both A and B, which cannot be: no individual can be a C
    assert [f for f in d.logic(g) if "unsatisfiable" in f and "C" in f]


def test_v8_reports_a_java_that_does_not_work(monkeypatch):
    owlready2 = pytest.importorskip("owlready2")

    def broken(*args, **kwargs):
        raise owlready2.OwlReadyJavaError("java: command not found")
    monkeypatch.setattr(owlready2, "sync_reasoner_hermit", broken)
    g = rdflib.Graph()
    g.add((URIRef("https://example.org/j"), RDF.type, OWL.Ontology))
    assert d.logic(g) == ["V8: the reasoner could not run (OwlReadyJavaError); HermiT needs a working Java"]


def test_cli_exits_non_zero_on_the_identity_candidate_because_of_v5(rows, candidate, tmp_path, capsys):
    m = tmp_path / "map.csv"
    with m.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"])
        w.writeheader()
        w.writerows(rows)
    c = tmp_path / "candidate.ttl"
    candidate.serialize(c, format="turtle")
    # V1 reads this tree's releases, not the candidate, and a cut tree fails it (see the pinned test above), so it is
    # skipped here: this test is about the candidate's checks.
    assert d.main(["--candidate", str(c), "--map", str(m), "--skip", "V1", "V8", "V9"]) == 1
    out = capsys.readouterr().out
    assert "V5: FAIL" in out and "V2: pass" in out and "V3: pass" in out and "V7: pass" in out
    # V5 alone makes it fail: with V4 skipped too it still fails, and with V5 skipped as well it passes.
    assert d.main(["--candidate", str(c), "--map", str(m), "--skip", "V1", "V4", "V8", "V9"]) == 1
    out = capsys.readouterr().out
    assert [line.split(":")[0] for line in out.splitlines() if ": FAIL" in line] == ["V5"]
    assert d.main(["--candidate", str(c), "--map", str(m), "--skip", "V1", "V4", "V5", "V8", "V9"]) == 0
    capsys.readouterr()
    # V9 is not built, so it fails unless it is skipped: an unbuilt check never reads as a pass.
    assert d.main(["--candidate", str(c), "--map", str(m), "--skip", "V1", "V4", "V5", "V8"]) == 1
    assert "V9: FAIL" in capsys.readouterr().out
    capsys.readouterr()
    with pytest.raises(FileNotFoundError):
        d.main(["--candidate", str(c), "--map", str(m), "--approved", str(tmp_path / "typo.txt")])


def test_cli_reports_v1_and_fails_on_it(rows, candidate, tmp_path, capsys, monkeypatch):
    # The CLI tests above skip V1, which reads this tree's releases. This one stands in a result for it, so the CLI's
    # handling of V1 is tested on a shipped tree and a cut tree alike.
    m = tmp_path / "map.csv"
    with m.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"])
        w.writeheader()
        w.writerows(rows)
    c = tmp_path / "candidate.ttl"
    candidate.serialize(c, format="turtle")
    others = ["--skip", "V4", "V5", "V8", "V9"]
    monkeypatch.setattr(d, "baseline_untouched", lambda: [])
    assert d.main(["--candidate", str(c), "--map", str(m)] + others) == 0
    assert "V1: pass" in capsys.readouterr().out
    monkeypatch.setattr(d, "baseline_untouched", lambda: ["V1: manifest x/1.0.0/manifest.json is in the recorded list and missing"])
    assert d.main(["--candidate", str(c), "--map", str(m)] + others) == 1
    out = capsys.readouterr().out
    assert [line.split(":")[0] for line in out.splitlines() if ": FAIL" in line] == ["V1"]
    assert "x/1.0.0/manifest.json" in out
    assert d.main(["--candidate", str(c), "--map", str(m), "--skip", "V1", "V4", "V5", "V8", "V9"]) == 0
    capsys.readouterr()


# Fixes from the independent review, rounds 1 and 2, each shown failing on a broken copy ---------------------------------
def test_v2_fails_when_a_kept_concept_is_missing_from_the_candidate(baseline, rows, candidate):
    g = copy(candidate)
    gone = URIRef(rows[5]["new_iri"])
    g.remove((gone, None, None))
    assert d.nothing_lost(baseline, rows, g) == [
        f"V2: {rows[5]['baseline_iri']} is retained but its new IRI {d.local_id(str(gone))} "
        f"is not a process in the candidate"]
    g = copy(candidate)
    g.remove((gone, d.CORE.taxonomyLevel, None))      # still has a label, but no level: no longer a process
    assert len(d.nothing_lost(baseline, rows, g)) == 1


@pytest.mark.parametrize("bad", ["DSBP-P-000001/", "x/DSBP-P-000001", "DSBP-P-1"])
def test_v2_fails_on_a_new_iri_with_extra_path_or_a_short_number(baseline, rows, bad):
    broken = [dict(r) for r in rows]
    broken[0]["new_iri"] = d.NEW_PROC + bad
    assert any("is not a neutral ID" in f for f in d.nothing_lost(baseline, broken))


def test_v2_fails_when_an_excluded_concept_keeps_a_new_iri_or_stays_in_the_candidate(baseline, rows):
    broken = [dict(r) for r in rows]
    broken[0]["status"], broken[0]["note"] = "excluded", "DSBP-DEC-0018: test"
    g = rdflib.Graph()
    g.add((URIRef(broken[0]["baseline_iri"]), SKOS.prefLabel, Literal("still here")))
    fails = d.nothing_lost(baseline, broken, g)
    assert any("is excluded but still has a new IRI" in f for f in fails)
    assert any("is excluded but is still in the candidate" in f for f in fails)
    g = rdflib.Graph()
    g.add((URIRef(d.NEW_PROC + "DSBP-P-000002"), SKOS.narrower, URIRef(broken[0]["baseline_iri"])))  # as object
    assert any("is excluded but is still in the candidate" in f for f in d.nothing_lost(baseline, broken, g))


def test_v3_sees_through_the_move_to_the_new_namespace(baseline, rows, candidate):
    """A candidate that moves every module property to the new namespace and changes nothing else passes V3."""
    g = rdflib.Graph()
    for s, p, o in candidate:
        g.add((s, URIRef(str(p).replace(str(d.CORE), str(d.DSBP))), o))
    assert d.only_approved_changed(baseline, g, rows, set()) == []
    assert d.relationships_kept(baseline, g, rows) == []
    s = some_process(g, 5)
    g.set((s, d.DSBP.primaryPurpose, Literal("Changed without approval", lang="en")))
    assert len(d.only_approved_changed(baseline, g, rows, set())) == 1


def test_v3_fails_on_an_unapproved_exclusion_or_new_concept(baseline, rows, candidate):
    # A concept nothing points at, so excluding it changes no other concept's statements.
    i = next(i for i, r in enumerate(rows) if not list(baseline.subject_predicates(URIRef(r["baseline_iri"]))))
    broken = [dict(r) for r in rows]
    broken[i].update(status="excluded", new_iri="", note="test")
    g = copy(candidate)
    g.remove((URIRef(rows[i]["new_iri"]), None, None))
    new = URIRef(d.NEW_PROC + "DSBP-P-000900")
    g.add((new, d.CORE.taxonomyLevel, Literal(1)))
    fails = d.only_approved_changed(baseline, g, broken, set())
    old = d.local_id(rows[i]["baseline_iri"])
    assert f"V3: {old} is excluded but is not on the approved list" in fails
    assert "V3: DSBP-P-000900 is a new concept but is not on the approved list" in fails
    assert d.only_approved_changed(baseline, g, broken, {old, "DSBP-P-000900"}) == []


def test_v4_fails_on_a_dangling_parent_a_negative_or_double_level_and_blank_or_double_definitions(baseline):
    g = copy(baseline)
    a, b, c, e = sorted(s for s in d.processes(g) if d.level(g, s) == 5)[:4]
    g.set((a, SKOS.broader, URIRef(d.OLD_PROC + "NOT-THERE")))
    g.add((b, d.CORE.taxonomyLevel, Literal(7)))
    g.set((c, SKOS.definition, Literal("   ", lang="en")))
    g.add((e, SKOS.definition, Literal("A second definition.", lang="en")))
    top = some_process(g, 0)
    g.set((top, d.CORE.taxonomyLevel, Literal(-1)))
    fails = d.structure(g)
    assert f"V4: {d.local_id(str(a))} sits under NOT-THERE, which is not a process in the candidate" in fails
    assert f"V4: {d.local_id(str(b))} has 2 different levels; it needs one" in fails
    assert f"V4: {d.local_id(str(c))} has no definition" in fails
    assert f"V4: {d.local_id(str(e))} has 2 definitions; it needs one" in fails
    assert f"V4: {d.local_id(str(top))} has a negative level -1" in fails


def test_v4_runs_the_shacl_shapes(baseline, tmp_path):
    shapes = tmp_path / "shapes.ttl"
    shapes.write_text("""@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
<https://example.org/s#NeedsNotation> a sh:NodeShape ; sh:targetClass skos:Concept ;
    sh:property [ sh:path skos:prefLabel ; sh:minCount 1 ] .
""", encoding="utf-8")
    g = rdflib.Graph()
    s = URIRef(d.NEW_PROC + "DSBP-P-000001")
    g.add((s, RDF.type, SKOS.Concept))
    g.add((s, d.DSBP.taxonomyLevel, Literal(0)))
    g.add((s, SKOS.definition, Literal("A test concept.", lang="en")))
    assert any("SHACL shapes do not conform" in f for f in d.structure(g, shapes))
    g.add((s, SKOS.prefLabel, Literal("Test", lang="en")))
    assert d.structure(g, shapes) == []


def _sourced(candidate, src, facts):
    g = copy(candidate)
    s = some_process(g, 5)
    g.set((s, SKOS.definition, Literal("A new public definition.", lang="en")))
    g.remove((s, DCTERMS.source, None))
    g.add((s, DCTERMS.source, src))
    for p, o in facts:
        g.add((src, p, o if not isinstance(o, str) else Literal(o)))
    return g


FULL = [(DCTERMS.title, "A standard"), (DCTERMS.publisher, "A body"), (DCTERMS.hasVersion, "1.0"),
        (d.DSBP.accessDate, "2026-11-24")]


def test_v6_takes_the_url_from_the_iri_when_the_identifier_is_not_a_url(baseline, rows, candidate):
    g = _sourced(candidate, URIRef("https://example.org/standard"), FULL + [(DCTERMS.identifier, "ISO 22400-2")])
    assert d.evidence(baseline, g, rows) == []


def test_v6_refuses_a_minted_iri_a_blank_value_and_an_internal_identifier(baseline, rows, candidate):
    minted = _sourced(candidate, URIRef(d.DSBP + "source/my-standard"), FULL)
    assert any("URL" in f for f in d.evidence(baseline, minted, rows))
    blank = _sourced(candidate, URIRef("https://example.org/standard"),
                     [(p, "  " if p == DCTERMS.publisher else o) for p, o in FULL])
    assert any("publisher" in f for f in d.evidence(baseline, blank, rows))
    internal = _sourced(candidate, URIRef("https://example.org/standard"),
                        FULL + [(DCTERMS.identifier, "Step3C-Definition-Workbook row 12")])
    assert any("internal" in f for f in d.evidence(baseline, internal, rows))


def test_v6_sees_a_second_definition_added_beside_the_old_one(baseline, rows, candidate):
    g = copy(candidate)
    s = next(x for x in sorted(d.processes(g), key=str) if g.value(x, SKOS.definition) is not None)
    g.remove((s, DCTERMS.source, None))
    g.add((s, SKOS.definition, Literal("An added definition.", lang="fr")))
    assert len(d.evidence(baseline, g, rows)) == 1


def test_v7_checks_approved_concepts_too_and_allows_listed_removals(baseline, rows, candidate):
    procs = d.processes(baseline)
    s, p, o = sorted((s, p, o) for s, p, o in baseline
                     if s in procs and o in procs and str(p).startswith(str(d.CORE)))[0]
    m = {URIRef(r["baseline_iri"]): URIRef(r["new_iri"]) for r in rows}
    g = copy(candidate)
    g.remove((m[s], p, m[o]))
    assert len(d.relationships_kept(baseline, g, rows)) == 1      # being approved in V3 does not excuse it
    fact = f"{d.local_id(str(s))} {d.local_id(str(p))} {d.local_id(str(o))}"
    assert d.relationships_kept(baseline, g, rows, {fact}) == []


def test_v7_skips_statements_whose_end_is_excluded(baseline, rows, candidate):
    procs = d.processes(baseline)
    s, p, o = sorted((s, p, o) for s, p, o in baseline
                     if s in procs and o in procs and str(p).startswith(str(d.CORE)))[0]
    broken = [dict(r) for r in rows]
    r = next(r for r in broken if r["baseline_iri"] == str(o))
    r.update(status="excluded", new_iri="", note="test")
    g = copy(candidate)
    g.remove((URIRef(next(x["new_iri"] for x in rows if x["baseline_iri"] == str(o))), None, None))
    assert not [f for f in d.relationships_kept(baseline, g, broken) if d.local_id(str(o)) in f]


def test_read_approved_refuses_a_missing_file(tmp_path):
    assert d.read_approved(None) == set()
    with pytest.raises(FileNotFoundError):
        d.read_approved(tmp_path / "missing.txt")


def test_an_approved_iri_approves_that_iri_only(tmp_path):
    # A full IRI on the list stays whole: shortened to its last segment, it would approve every IRI ending in
    # "final" or "index.php?id=L", such as a source page's.
    approved = tmp_path / "approved.txt"
    approved.write_text("CM-1-1\nhttps://www.iso.org/standard/65694.html\n", encoding="utf-8")
    assert d.read_approved(approved) == {"CM-1-1", "https://www.iso.org/standard/65694.html"}
    old = rdflib.Graph()
    new = rdflib.Graph()
    for iri in ("https://www.iso.org/standard/65694.html", "https://example.org/other/65694.html"):
        new.add((URIRef(iri), DCTERMS.title, Literal("A source", lang="en")))
    fails = d.only_approved_changed(old, new, [], d.read_approved(approved))
    assert fails == [
        "V3: https://example.org/other/65694.html is not a process, changed, and is not on the approved list "
        "(0 statements removed, 1 added)"]


def test_a_process_iri_on_the_approved_list_approves_that_process_only(tmp_path):
    # A process may be listed by its full IRI as well as by its ID; either approves that one process.
    approved = tmp_path / "approved.txt"
    approved.write_text(f"{d.NEW_PROC}DSBP-P-000998\n", encoding="utf-8")
    new = rdflib.Graph()
    for cid in ("DSBP-P-000998", "DSBP-P-000999"):
        new.add((URIRef(d.NEW_PROC + cid), d.DSBP.taxonomyLevel, Literal(4)))
    assert d.only_approved_changed(rdflib.Graph(), new, [], d.read_approved(approved)) == [
        "V3: DSBP-P-000999 is a new concept but is not on the approved list"]


def test_cli_passes_removals_and_shapes_through(baseline, rows, candidate, tmp_path, capsys):
    procs = d.processes(baseline)
    s, p, o = sorted((s, p, o) for s, p, o in baseline
                     if s in procs and o in procs and str(p).startswith(str(d.CORE)))[0]
    m = {URIRef(r["baseline_iri"]): URIRef(r["new_iri"]) for r in rows}
    g = copy(candidate)
    g.remove((m[s], p, m[o]))
    mp, c = tmp_path / "map.csv", tmp_path / "candidate.ttl"
    with mp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"])
        w.writeheader()
        w.writerows(rows)
    g.serialize(c, format="turtle")
    only7 = ["--skip", "V1", "V2", "V3", "V4", "V5", "V6", "V8", "V9"]
    assert d.main(["--candidate", str(c), "--map", str(mp)] + only7) == 1
    rm = tmp_path / "removals.txt"
    rm.write_text(f"{d.local_id(str(s))} {d.local_id(str(p))} {d.local_id(str(o))}\n", encoding="utf-8")
    assert d.main(["--candidate", str(c), "--map", str(mp), "--removals", str(rm)] + only7) == 0
    shapes = tmp_path / "shapes.ttl"
    shapes.write_text("""@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
<https://example.org/s#Never> a sh:NodeShape ; sh:targetClass skos:Concept ;
    sh:property [ sh:path skos:prefLabel ; sh:maxCount 0 ] .
""", encoding="utf-8")
    capsys.readouterr()
    d.main(["--candidate", str(c), "--map", str(mp), "--shapes", str(shapes),
            "--skip", "V1", "V2", "V3", "V5", "V6", "V7", "V8"])
    assert "SHACL shapes do not conform" in capsys.readouterr().out


def test_v3_refuses_a_stray_old_iri_even_when_its_code_is_approved(baseline, rows, candidate):
    g = copy(candidate)
    old = URIRef(rows[3]["baseline_iri"])
    g.add((old, d.CORE.taxonomyLevel, Literal(4)))
    g.add((URIRef(d.NEW_PROC + d.local_id(str(old))), d.CORE.taxonomyLevel, Literal(4)))   # new namespace, old code
    fails = d.only_approved_changed(baseline, g, rows, {d.local_id(str(old))})
    assert sum("neither a mapped concept nor a new neutral ID" in f for f in fails) == 2


def test_v3_sees_a_property_left_in_both_namespaces(baseline, rows, candidate):
    g = copy(candidate)
    s = some_process(g, 5)
    for o in list(g.objects(s, d.CORE.primaryPurpose)) or [Literal("x")]:
        g.add((s, d.CORE.primaryPurpose, o))
        g.add((s, d.DSBP.primaryPurpose, o))
    assert any("in both the old and the new namespace" in f for f in d.only_approved_changed(baseline, g, rows, set()))


def test_v5_lets_a_cited_filing_name_its_company_but_not_a_system(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nXPIMS,yes,system,test\nMPC,yes,company,test\n", encoding="utf-8")
    s, src = URIRef(d.NEW_PROC + "DSBP-P-000001"), URIRef("https://www.sec.gov/example-10-k")
    g = rdflib.Graph()
    g.add((s, d.DSBP.taxonomyLevel, Literal(0)))
    g.add((s, DCTERMS.source, src))
    g.add((src, DCTERMS.title, Literal("MPC 2025 Form 10-K")))
    assert d.company_neutral(g, terms) == []
    g.add((src, DCTERMS.description, Literal("Describes XPIMS")))
    assert len(d.company_neutral(g, terms)) == 1
    g = rdflib.Graph()
    g.add((URIRef(d.DSBP + "SomeClass"), DCTERMS.title, Literal("MPC terms")))   # not a cited source
    assert len(d.company_neutral(g, terms)) == 1


@pytest.mark.parametrize("iri", ["http://w3id.org/ds-bp/source/ref-1", "https://W3ID.ORG/ds-bp/source/ref-1"])
def test_v6_refuses_minted_iris_in_any_scheme_or_case(baseline, rows, candidate, iri):
    g = _sourced(candidate, URIRef(iri), FULL)
    assert any("URL" in f for f in d.evidence(baseline, g, rows))


# Fixes from the first independent review of the generalization pull request, each shown failing on a broken copy ------------------------------------
def test_v1_fails_when_a_whole_manifest_is_deleted(tmp_path):
    rel = tmp_path / "releases"
    shutil.copytree(d.RELEASES / "core" / "2.4.0", rel / "core" / "2.4.0")
    listed = {k: v for k, v in d.read_manifest_list().items() if k.startswith(("core/2.4.0/", "data-product/"))}
    assert d.baseline_untouched(rel, listed) == [
        "V1: manifest data-product/1.2.0/manifest.json is in the recorded list and missing"]


def test_v1_fails_when_a_manifest_is_edited(tmp_path):
    rel = tmp_path / "releases"
    shutil.copytree(d.RELEASES / "core" / "2.4.0", rel / "core" / "2.4.0")
    m = rel / "core" / "2.4.0" / "manifest.json"
    m.write_text(m.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    core_only = {k: v for k, v in d.read_manifest_list().items() if k.startswith("core/2.4.0/")}
    assert d.baseline_untouched(rel, core_only) == ["V1: manifest core/2.4.0/manifest.json differs from its recorded hash"]


def test_v2_fails_when_an_old_iri_stays_beside_the_new_one(baseline, rows, candidate):
    g = copy(candidate)
    g.add((URIRef(rows[3]["baseline_iri"]), SKOS.prefLabel, Literal("left behind", lang="en")))
    fails = d.nothing_lost(baseline, rows, g)
    assert len(fails) == 1 and "old IRI is still in the candidate" in fails[0]


@pytest.mark.parametrize("flag", [Literal(True), Literal("1", datatype=XSD.boolean, normalize=False)])
def test_v2_fails_when_the_map_and_owl_deprecated_disagree(baseline, rows, candidate, flag):
    g = copy(candidate)
    live = next(r for r in rows if r["status"] == "retained")
    g.add((URIRef(live["new_iri"]), OWL.deprecated, flag))
    fails = d.nothing_lost(baseline, rows, g)
    assert len(fails) == 1 and "is owl:deprecated" in fails[0]
    marked = [dict(r, status="deprecated") if r is live else r for r in rows]
    assert d.nothing_lost(baseline, marked, g) == []
    assert any("is not owl:deprecated" in f for f in d.nothing_lost(baseline, marked, candidate))


@pytest.mark.parametrize(("lexical", "missing_definition"), [("1", False), ("0", True)])
def test_v4_checks_a_definition_according_to_the_boolean_value(baseline, lexical, missing_definition):
    graph = copy(baseline)
    process = next(subject for subject in d.processes(graph) if graph.value(subject, SKOS.definition))
    graph.remove((process, SKOS.definition, None))
    graph.set((process, OWL.deprecated, Literal(lexical, datatype=XSD.boolean, normalize=False)))
    message = f"{d.local_id(str(process))} has no definition"
    assert any(message in failure for failure in d.structure(graph)) == missing_definition


def test_v3_sees_a_change_to_a_class_or_the_ontology_header(baseline, rows, candidate):
    s = sorted(x for x in set(baseline.subjects(RDF.type, OWL.Class)) if isinstance(x, URIRef))[0]
    g = copy(candidate)
    g.add((s, RDFS.comment, Literal("A new comment.", lang="en")))
    fails = d.only_approved_changed(baseline, g, rows, set())
    assert len(fails) == 1 and "is not a process" in fails[0]
    assert d.only_approved_changed(baseline, g, rows, {d.local_id(str(s))}) == []


def test_v3_treats_a_class_moved_to_the_new_namespace_as_unchanged(baseline, rows, candidate):
    def move(x):
        return URIRef(str(x).replace(str(d.CORE), str(d.DSBP), 1)) if isinstance(x, URIRef) else x
    g = rdflib.Graph()
    for s, p, o in candidate:
        g.add((move(s), move(p), move(o)))
    assert d.only_approved_changed(baseline, g, rows, set()) == []


def test_cli_ignore_leaves_notation_out_of_v3(baseline, rows, candidate, tmp_path, capsys):
    g = copy(candidate)
    g.remove((None, SKOS.notation, None))
    if len(g) == len(candidate):
        pytest.skip("the baseline has no skos:notation")
    mp, c = tmp_path / "map.csv", tmp_path / "candidate.ttl"
    with mp.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"])
        w.writeheader()
        w.writerows(rows)
    g.serialize(c, format="turtle")
    only3 = ["--skip", "V1", "V2", "V4", "V5", "V6", "V7", "V8", "V9"]
    assert d.main(["--candidate", str(c), "--map", str(mp)] + only3) == 1
    assert d.main(["--candidate", str(c), "--map", str(mp), "--ignore", "skos:notation"] + only3) == 0
    with pytest.raises(ValueError):
        d.expand("notation")


def test_v4_fails_on_a_narrower_link_that_does_not_match_broader(baseline, candidate):
    g = copy(candidate)
    child = some_process(g, 2)
    parent = g.value(child, SKOS.broader)
    g.add((parent, SKOS.narrower, child))
    fails = d.structure(g)
    assert any("does not list it as narrower" in f for f in fails)          # the other links have no inverse
    g = copy(candidate)
    g.add((parent, SKOS.narrower, some_process(g, 3)))
    assert any("which does not have it as broader" in f for f in d.structure(g))


def test_v4_fails_on_a_missing_or_doubled_preferred_label(candidate):
    base = len(d.structure(candidate))
    g = copy(candidate)
    s = some_process(g, 3)
    g.remove((s, SKOS.prefLabel, None))
    assert any("has no preferred label" in f for f in d.structure(g))
    g = copy(candidate)
    g.add((s, SKOS.prefLabel, Literal("A second English label", lang="en")))
    assert len(d.structure(g)) == base + 1


def test_v5_reads_any_property_and_the_ontology_header(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nXPIMS,yes,system,test\n", encoding="utf-8")
    onto = URIRef(d.DSBP)
    for prop in (DCTERMS.creator, URIRef("https://example.org/anyProperty"), OWL.versionInfo):
        g = rdflib.Graph()
        g.add((onto, prop, Literal("Built from XPIMS")))
        assert len(d.company_neutral(g, terms, tmp_path / "none.csv")) == 1, prop


def test_v5_treats_an_underscore_as_a_boundary(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nXPIMS,yes,system,test\n", encoding="utf-8")
    g = rdflib.Graph()
    g.add((URIRef(d.DSBP + "x"), RDFS.label, Literal("XPIMS_run_2")))
    assert len(d.company_neutral(g, terms, tmp_path / "none.csv")) == 1
    g.set((URIRef(d.DSBP + "x"), RDFS.label, Literal("XPIMSX")))      # a letter joins words: a different word
    assert d.company_neutral(g, terms, tmp_path / "none.csv") == []


def test_v5_allows_a_registered_generic_meaning_only(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nDPO,yes,system,test\n", encoding="utf-8")
    allowed = tmp_path / "allowed.csv"
    allowed.write_text("term,phrase,why\nDPO,days payable outstanding (DPO),finance measure\n", encoding="utf-8")
    g = rdflib.Graph()
    s = URIRef(d.DSBP + "measure/x")
    g.add((s, SKOS.definition, Literal("Days payable outstanding (DPO) is a working-capital measure.", lang="en")))
    assert d.company_neutral(g, terms, allowed) == []
    g.add((s, SKOS.scopeNote, Literal("Planned in DPO.", lang="en")))
    assert len(d.company_neutral(g, terms, allowed)) == 1


def test_v5_lets_a_cited_source_name_its_publisher(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nMPC,yes,company,test\n", encoding="utf-8")
    g = rdflib.Graph()
    s, src = URIRef(d.NEW_PROC + "DSBP-P-000001"), URIRef("https://example.org/10-k")
    g.add((s, DCTERMS.source, src))
    g.add((src, DCTERMS.publisher, Literal("MPC")))
    assert d.company_neutral(g, terms, tmp_path / "none.csv") == []


def test_v6_fails_when_an_internal_source_stays_beside_a_public_one(baseline, rows, candidate):
    g = _sourced(candidate, URIRef("https://example.org/standard"), FULL)
    s = some_process(g, 5)
    g.add((s, DCTERMS.source, URIRef("urn:step3c-definition-workbook")))
    fails = d.evidence(baseline, g, rows)
    assert len(fails) == 1 and "still cites an internal source" in fails[0]


def test_v6_accepts_a_urn_identifier_on_a_public_source(baseline, rows, candidate):
    g = _sourced(candidate, URIRef("https://example.org/book"), FULL + [(DCTERMS.identifier, "urn:isbn:9780000000000")])
    assert d.evidence(baseline, g, rows) == []


def test_v6_reads_definitions_of_subjects_that_are_not_processes(baseline, rows, candidate):
    g = copy(candidate)
    cls = URIRef(d.DSBP + "measure/SomeNewClass")
    g.add((cls, SKOS.definition, Literal("A new class.", lang="en")))
    assert len(d.evidence(baseline, g, rows)) == 1
    s = sorted(x for x in set(baseline.subjects(SKOS.definition, None))
               if isinstance(x, URIRef) and x not in d.processes(baseline))
    if s:  # an unchanged definition of a baseline class needs no new source
        assert d.evidence(baseline, candidate, rows) == []


def test_v7_reads_skos_related(baseline):
    procs = sorted(d.processes(baseline), key=str)
    a, b = procs[0], procs[1]
    g = copy(baseline)
    g.add((a, SKOS.related, b))
    rows = [{"baseline_iri": str(s), "new_iri": str(s), "status": "retained", "note": ""} for s in procs]
    assert d.relationships_kept(g, baseline, rows) == [
        f"V7: {d.local_id(str(a))} related {d.local_id(str(b))} is gone"]


def test_v8_ignores_owl_imports():
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    g = rdflib.Graph()
    o = URIRef("https://example.org/i")
    g.add((o, RDF.type, OWL.Ontology))
    g.add((o, OWL.imports, URIRef("https://example.invalid/never-there.ttl")))
    assert d.logic(g) == []


def test_v8_reports_a_load_failure_instead_of_crashing(monkeypatch):
    owlready2 = pytest.importorskip("owlready2")

    class Broken:
        def load(self):
            raise ValueError("cannot parse")

    monkeypatch.setattr(owlready2.World, "get_ontology", lambda self, iri: Broken())
    g = rdflib.Graph()
    g.add((URIRef("https://example.org/j"), RDF.type, OWL.Ontology))
    fails = d.logic(g)
    assert len(fails) == 1 and "could not be loaded" in fails[0]


def test_v5_catches_a_company_system_name_in_any_letter_case():
    g = rdflib.Graph()
    g.add((URIRef(d.DSBP + "x"), RDFS.label, Literal("runs in xpims")))
    assert len(d.company_neutral(g)) == 1


@pytest.mark.parametrize("text, why", [
    ("{ not json", "JSONDecodeError"),
    ("[]", "AttributeError"),
    ('{"files": null}', "files is not a map"),
    ('{"files": []}', "files is not a map"),
])
def test_v1_reports_an_unreadable_manifest_and_checks_the_rest(tmp_path, text, why):
    rel = tmp_path / "releases"
    for name in ("core", "organization"):
        src = next(p.parent for p in sorted((d.RELEASES / name).glob("*/manifest.json")))
        shutil.copytree(src, rel / name / src.name)
    bad = next((rel / "core").glob("*/manifest.json"))
    bad.write_bytes(text.encode("utf-8"))
    other = next((rel / "organization").glob("*/manifest.json")).parent
    victim = other / next(iter(json.loads((other / "manifest.json").read_text(encoding="utf-8"))["files"]))
    victim.write_bytes(victim.read_bytes() + b" ")
    fails = d.baseline_untouched(rel, {})
    assert f"V1: {bad.relative_to(rel).as_posix()} is not a readable manifest ({why})" in fails
    assert f"V1: {victim.relative_to(rel).as_posix()} differs from its manifest hash" in fails


def test_v1_reports_a_manifest_that_is_not_utf8(tmp_path):
    rel = tmp_path / "releases"
    src = next(p.parent for p in sorted((d.RELEASES / "core").glob("*/manifest.json")))
    shutil.copytree(src, rel / "core" / src.name)
    (rel / "core" / src.name / "manifest.json").write_bytes(b"\xff\xfe{")
    assert any("is not a readable manifest (UnicodeDecodeError)" in f for f in d.baseline_untouched(rel, {}))


# Follow-ups from the reviews of the first release checks --------------------------------------------------------------


def test_v3_sees_a_change_inside_a_blank_node_and_not_a_new_blank_label(baseline, rows, candidate):
    s, old = URIRef(rows[0]["new_iri"]), URIRef(rows[0]["baseline_iri"])
    note = URIRef("https://example.org/qualifiedNote")
    b1, b2 = rdflib.BNode(), rdflib.BNode()
    base, cand = copy(baseline), copy(candidate)
    base.add((old, note, b1))
    base.add((b1, RDFS.comment, Literal("same")))
    cand.add((s, note, b2))                       # another label, the same content: no change
    cand.add((b2, RDFS.comment, Literal("same")))
    assert d.only_approved_changed(base, cand, rows, set()) == []
    cand.set((b2, RDFS.comment, Literal("edited")))
    assert any(d.local_id(str(old)) in f for f in d.only_approved_changed(base, cand, rows, set()))


def test_v4_lets_one_concept_carry_one_label_in_two_languages(candidate):
    base = d.structure(candidate)
    g = copy(candidate)
    s = some_process(g, 3)
    g.add((s, SKOS.prefLabel, Literal(str(g.value(s, SKOS.prefLabel)), lang="fr")))
    assert len(d.structure(g)) == len(base)


@pytest.mark.parametrize("blank", [Literal("  "), Literal("", lang="fr"), Literal(" ", lang="en")])
def test_v4_fails_on_a_blank_label_beside_a_real_one(candidate, blank):
    g = copy(candidate)
    s = some_process(g, 3)
    g.add((s, SKOS.prefLabel, blank))
    fails = d.structure(g)
    assert any(f"{d.local_id(str(s))} has a blank preferred label" in f for f in fails)
    assert not any("is shared by" in f for f in fails)


def test_v4_counts_labels_per_language(candidate):
    g = copy(candidate)
    s = some_process(g, 3)
    g.add((s, SKOS.prefLabel, Literal("Second", lang="en")))
    g.add((s, SKOS.prefLabel, Literal("Premier", lang="fr")))
    fails = [f for f in d.structure(g) if d.local_id(str(s)) in f and "preferred labels" in f]
    assert fails == [f"V4: {d.local_id(str(s))} has 2 preferred labels in en; it needs one"]


def test_v4_reports_a_level_that_is_not_a_whole_number(candidate):
    g = copy(candidate)
    s = some_process(g, 3)
    g.set((s, d.CORE.taxonomyLevel, Literal("three")))
    fails = d.structure(g)
    assert any(f"{d.local_id(str(s))} has a level that is not a whole number (three)" in f for f in fails)


def test_indented_comment_lines_are_skipped(tmp_path):
    approved = tmp_path / "approved.txt"
    approved.write_text("CM-1-1\n   # CM-1-2 is not approved\n", encoding="utf-8")
    assert d.read_approved(approved) == {"CM-1-1"}
    removals = tmp_path / "removals.txt"
    removals.write_text("  # CM-1 related CM-2\nCM-1-1  related   CM-1-2\n", encoding="utf-8")
    assert d.read_removals(removals) == {"CM-1-1 related CM-1-2"}


def test_v5_reads_iris_but_lets_a_cited_source_keep_its_own(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nMarathon,no,company,test\nXPIMS,no,system,test\n",
                     encoding="utf-8")
    none = tmp_path / "none.csv"
    s = URIRef(d.NEW_PROC + "DSBP-P-000001")
    g = rdflib.Graph()
    g.add((s, d.DSBP.taxonomyLevel, Literal(0)))
    g.add((s, URIRef(d.DSBP + "feedsSystem"), URIRef(d.DSBP + "system/xpims-run")))
    assert any("IRI" in f and "XPIMS" in f for f in d.company_neutral(g, terms, none))
    src = URIRef("https://www.marathonpetroleum.com/Investors/")
    g = rdflib.Graph()
    g.add((s, RDFS.seeAlso, src))                                 # not a cited source: a hit
    assert any("the IRI" in f and "Marathon" in f for f in d.company_neutral(g, terms, none))
    g = rdflib.Graph()
    g.add((s, DCTERMS.source, src))
    g.add((src, DCTERMS.identifier, Literal("https://www.marathon.example/10-k.htm")))
    g.add((src, DCTERMS.identifier, URIRef("https://www.marathon.example/10-k.htm")))
    assert d.company_neutral(g, terms, none) == []
    g.add((src, DCTERMS.identifier, URIRef("https://vendor.example/xpims-guide")))  # a system, even on a source
    assert any("xpims-guide" in f for f in d.company_neutral(g, terms, none))


@pytest.mark.parametrize("iri", ["https://w3id.org/mpc/ontology/modules/core/taxonomyLevel",
                                 "https://example.org/hasXpimsId", "https://example.org/MPCProcess",
                                 "https://example.org/mpc_process"])
def test_v5_reads_an_iri_in_any_letter_case_and_word_split(tmp_path, iri):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nMPC,yes,company,test\nXPIMS,no,system,test\n", encoding="utf-8")
    g = rdflib.Graph()
    g.add((URIRef(d.NEW_PROC + "DSBP-P-000001"), URIRef(iri), Literal(1)))
    assert any("the IRI" in f for f in d.company_neutral(g, terms, tmp_path / "none.csv"))


def test_v5_does_not_read_a_short_term_inside_a_longer_word(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nMPC,yes,company,test\n", encoding="utf-8")
    g = rdflib.Graph()
    g.add((URIRef(d.NEW_PROC + "DSBP-P-000001"), URIRef("https://example.org/rmpcx"), Literal(1)))
    assert d.company_neutral(g, terms, tmp_path / "none.csv") == []


@pytest.mark.parametrize("text", ["Retired per PTC-001.", "See step3c-parked-tree-changes.md.",
                                  "From the plan.xlsx sheet", "ptc-001", "PTC-001-AB", "See PLAN.XLSX", "Notes.MD"])
def test_v5_refuses_the_predecessors_working_trace(tmp_path, text):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nXPIMS,no,system,test\n", encoding="utf-8")
    g = rdflib.Graph()
    g.add((URIRef(d.NEW_PROC + "DSBP-P-000001"), DCTERMS.provenance, Literal(text, lang="en")))
    fails = d.company_neutral(g, terms, tmp_path / "none.csv")
    assert len(fails) == 1 and "working trace" in fails[0]


def test_v5_lets_a_cited_source_name_its_own_file(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nXPIMS,no,system,test\n", encoding="utf-8")
    s, src = URIRef(d.NEW_PROC + "DSBP-P-000001"), URIRef("https://www.eia.gov/petroleum/")
    g = rdflib.Graph()
    g.add((s, DCTERMS.source, src))
    g.add((src, DCTERMS.title, Literal("Refinery capacity data, refcap.xlsx")))
    assert d.company_neutral(g, terms, tmp_path / "none.csv") == []


def test_v5_reads_web_addresses_and_examples_as_no_working_file(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nXPIMS,no,system,test\n", encoding="utf-8")
    s = URIRef(d.NEW_PROC + "DSBP-P-000001")
    g = rdflib.Graph()
    g.add((s, SKOS.scopeNote, Literal("Published at https://gov.md/energy and https://data.example/refcap.xlsx")))
    g.add((s, SKOS.example, Literal("A shipper files the nomination as nominations.csv.")))
    assert d.company_neutral(g, terms, tmp_path / "none.csv") == []
    g.add((s, SKOS.example, Literal("Parked under PTC-002.")))              # a code is never public
    assert len(d.company_neutral(g, terms, tmp_path / "none.csv")) == 1


def test_v5_refuses_a_trace_code_on_a_cited_source(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nXPIMS,no,system,test\n", encoding="utf-8")
    s, src = URIRef(d.NEW_PROC + "DSBP-P-000001"), URIRef("https://www.eia.gov/petroleum/")
    g = rdflib.Graph()
    g.add((s, DCTERMS.source, src))
    g.add((src, DCTERMS.description, Literal("Chosen under PTC-001")))
    assert len(d.company_neutral(g, terms, tmp_path / "none.csv")) == 1


def test_v3_counts_two_equal_blank_nodes_and_compares_unreferenced_ones(baseline, rows, candidate):
    s, old = URIRef(rows[0]["new_iri"]), URIRef(rows[0]["baseline_iri"])
    note = URIRef("https://example.org/qualifiedNote")
    base, cand = copy(baseline), copy(candidate)
    for g, subj in ((base, old), (cand, s)):
        b = rdflib.BNode()
        g.add((subj, note, b))
        g.add((b, RDFS.comment, Literal("same")))
    assert d.only_approved_changed(base, cand, rows, set()) == []
    b = rdflib.BNode()
    cand.add((s, note, b))                               # a second blank node with the same content
    cand.add((b, RDFS.comment, Literal("same")))
    assert any(d.local_id(str(old)) in f for f in d.only_approved_changed(base, cand, rows, set()))
    cand = copy(candidate)
    axiom = rdflib.BNode()                               # an axiom that no named subject points at
    cand.add((axiom, RDF.type, OWL.AllDisjointClasses))
    assert any("blank-nodes" in f for f in d.only_approved_changed(baseline, cand, rows, set()))


def test_v3_tells_loops_to_different_blank_nodes_apart(baseline, rows):
    def chain(back_to):
        g = rdflib.Graph()
        s = URIRef("https://example.org/thing")
        b = [rdflib.BNode() for _ in range(3)]
        g.add((s, RDFS.seeAlso, b[0]))
        g.add((b[0], RDFS.seeAlso, b[1]))
        g.add((b[1], RDFS.seeAlso, b[2]))
        g.add((b[2], RDFS.seeAlso, b[back_to]))
        return d._statements(g, s, {})
    assert chain(0) != chain(1)
    g = rdflib.Graph()
    b = rdflib.BNode()
    g.add((URIRef("https://example.org/x"), RDFS.seeAlso, b))
    g.add((b, RDFS.seeAlso, b))
    assert d._statements(g, URIRef("https://example.org/x"), {}) == {
        (RDFS.seeAlso, ("_:", frozenset({(RDFS.seeAlso, ("_:cycle", 1))})))}


@pytest.mark.parametrize("value", [Literal("3.0", datatype=rdflib.XSD.decimal), Literal("1", datatype=rdflib.XSD.boolean),
                                   Literal("3"), rdflib.BNode("123")])
def test_a_level_must_be_an_integer_literal(value):
    assert d._whole(value) is None
    assert d._whole(Literal(3)) == 3


def test_v4_takes_no_level_from_a_concept_with_a_good_and_a_bad_one(candidate):
    g = copy(candidate)
    s = some_process(g, 3)
    g.add((s, d.DSBP.taxonomyLevel, Literal("three")))
    assert d.level(g, s) is None
    assert any("not a whole number" in f for f in d.structure(g) if d.local_id(str(s)) in f)


def test_v6_needs_the_access_date_written_as_a_date(baseline, rows, candidate):
    facts = [(p, "last week" if p == d.DSBP.accessDate else o) for p, o in FULL]
    g = _sourced(candidate, URIRef("https://example.org/standard"), facts)
    assert any("access date" in f for f in d.evidence(baseline, g, rows))
    g = _sourced(candidate, URIRef("https://example.org/standard"),
                 [(p, o) for p, o in FULL if p != d.DSBP.accessDate] +
                 [(d.DSBP.accessDate, Literal("2026-11-27", datatype=rdflib.XSD.date))])
    assert d.evidence(baseline, g, rows) == []


def test_v5_exempts_a_cited_iri_only_where_it_is_cited(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nMarathon,no,company,test\nMPC,yes,company,test\n", encoding="utf-8")
    none = tmp_path / "none.csv"
    s, src = URIRef(d.NEW_PROC + "DSBP-P-000001"), URIRef("https://www.marathonpetroleum.com/Investors/")
    g = rdflib.Graph()
    g.add((s, DCTERMS.source, src))
    g.add((src, DCTERMS.title, Literal("Investors")))
    g.add((src, RDF.type, URIRef("http://purl.org/dc/dcmitype/Text")))  # any statement about the source keeps it cited
    g.add((src, RDFS.comment, Literal("The investor page")))
    assert d.company_neutral(g, terms, none) == []
    g.add((s, RDFS.seeAlso, src))                                 # the same IRI, used outside the citation
    assert any("the IRI" in f for f in d.company_neutral(g, terms, none))
    g = rdflib.Graph()
    minted = URIRef("https://w3id.org/mpc/ontology/source/a-filing")
    g.add((s, DCTERMS.source, minted))                            # the predecessor's own name for a source
    assert any("w3id.org/mpc" in f for f in d.company_neutral(g, terms, none))


@pytest.mark.parametrize("model", [
    lambda g, x: g.add((x, RDF.type, SKOS.Concept)),
    lambda g, x: g.add((x, RDF.type, OWL.Class)),
    lambda g, x: g.add((x, RDF.type, OWL.Ontology)),
    lambda g, x: g.add((x, RDF.type, OWL.ObjectProperty)),
    lambda g, x: g.add((x, RDF.type, RDF.Property)),
    lambda g, x: g.add((x, SKOS.prefLabel, Literal("Investors", lang="en"))),
    lambda g, x: g.add((x, RDFS.subClassOf, OWL.Thing)),
])
def test_v5_does_not_exempt_an_iri_the_ontology_models_even_when_it_is_cited(tmp_path, model):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nMarathon,no,company,test\n", encoding="utf-8")
    none = tmp_path / "none.csv"
    s, x = URIRef(d.NEW_PROC + "DSBP-P-000001"), URIRef("https://example.org/marathon-investors")
    g = rdflib.Graph()
    g.add((s, DCTERMS.source, x))
    model(g, x)
    assert any("the IRI" in f for f in d.company_neutral(g, terms, none))


def test_v5_does_not_count_a_self_citation_as_a_source(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nMarathon,no,company,test\n", encoding="utf-8")
    none = tmp_path / "none.csv"
    x = URIRef("https://example.org/marathon-unit")
    g = rdflib.Graph()
    g.add((x, DCTERMS.source, x))
    g.add((x, DCTERMS.title, Literal("Marathon unit")))
    fails = d.company_neutral(g, terms, none)
    assert any("the IRI" in f for f in fails) and any("dcterms:title" in f for f in fails)


@pytest.mark.parametrize("iri", ["https://w3id.org/mpc", "https://w3id.org/mpc#marathon", "HTTP://W3ID.ORG/mpc?a=1",
                                 "ftp://w3id.org/ds-bp/x"])
def test_v5_and_v6_read_a_minted_iri_with_or_without_a_path(iri):
    assert d.MINTED.match(iri) and not d._is_url(iri)
    assert not d.MINTED.match("https://w3id.org/mpcx/") and d._is_url("https://example.org/mpc")


def test_v6_refuses_an_access_date_that_is_not_on_the_calendar(baseline, rows, candidate):
    facts = [(p, "2026-02-31" if p == d.DSBP.accessDate else o) for p, o in FULL]
    g = _sourced(candidate, URIRef("https://example.org/standard"), facts)
    assert any("access date" in f for f in d.evidence(baseline, g, rows))


def test_v3_compares_detached_blank_node_loops_and_skips_empty_ones(baseline, rows, candidate):
    def loop(g, text):
        a, b = rdflib.BNode(), rdflib.BNode()
        g.add((a, RDFS.seeAlso, b))
        g.add((b, RDFS.seeAlso, a))
        g.add((a, RDFS.comment, Literal(text)))
    base, cand = copy(baseline), copy(candidate)
    loop(base, "same")
    loop(cand, "same")
    assert d.only_approved_changed(base, cand, rows, set()) == []
    cand = copy(candidate)
    loop(cand, "edited")
    assert any("blank-nodes" in f for f in d.only_approved_changed(base, cand, rows, set()))
    cand = copy(candidate)
    note = URIRef("https://example.org/ignoredOnly")
    cand.add((rdflib.BNode(), note, Literal("x")))
    assert d.only_approved_changed(baseline, cand, rows, set(), frozenset({note})) == []


@pytest.mark.parametrize("labels", [("a", "b", "c"), ("z", "y", "a")])
def test_v3_reads_a_detached_loop_with_a_tail_as_one_group_whatever_its_labels(baseline, rows, candidate, labels):
    def loop_with_tail(g, names):
        a, b, c = (rdflib.BNode(n) for n in names)
        g.add((a, RDFS.seeAlso, b))
        g.add((b, RDFS.seeAlso, a))
        g.add((a, RDFS.seeAlso, c))
        g.add((c, RDFS.comment, Literal("x")))
    base, cand = copy(baseline), copy(candidate)
    loop_with_tail(base, ("m1", "m2", "m3"))
    loop_with_tail(cand, labels)
    assert d.only_approved_changed(base, cand, rows, set()) == []


def test_v3_skips_a_detached_loop_of_ignored_statements(baseline, rows, candidate):
    cand = copy(candidate)
    note = URIRef("https://example.org/ignoredOnly")
    a, b = rdflib.BNode(), rdflib.BNode()
    cand.add((a, note, b))
    cand.add((b, note, a))
    assert d.only_approved_changed(baseline, cand, rows, set(), frozenset({note})) == []


def test_v5_treats_a_minted_iri_in_any_scheme_as_minted(tmp_path):
    terms = tmp_path / "terms.csv"
    terms.write_text("term,case_sensitive,kind,why\nMPC,yes,company,test\n", encoding="utf-8")
    g = rdflib.Graph()
    g.add((URIRef(d.NEW_PROC + "DSBP-P-000001"), DCTERMS.source, URIRef("ftp://w3id.org/mpc/source/x")))
    assert any("w3id.org/mpc" in f for f in d.company_neutral(g, terms, tmp_path / "none.csv"))


# V2, the module terms' move (DSBP-DEC-0091) -------------------------------------------------------------------------

@pytest.fixture(scope="session")
def term_rows(baseline) -> list[dict]:
    return [{"baseline_iri": str(t), "new_iri": d.moved_iri(str(t)), "status": "retained", "note": ""}
            for t in sorted(d.module_terms(baseline), key=str)]


@pytest.fixture(scope="session")
def moved(candidate, term_rows) -> rdflib.Graph:
    """The identity candidate with every module term moved to the new namespace, and nothing else changed."""
    m = {URIRef(r["baseline_iri"]): URIRef(r["new_iri"]) for r in term_rows}
    out = rdflib.Graph()
    for s, p, o in candidate:
        out.add((m.get(s, s), m.get(p, p), m.get(o, o)))
    return out


def test_the_module_terms_are_the_typed_subjects_under_the_old_module_namespace(baseline):
    terms = d.module_terms(baseline)
    assert len(terms) == 104
    assert URIRef(str(d.CORE) + "2.4.0") not in terms           # the header's version IRI stays with the header
    assert d.CORE.holdStatus in terms and d.CORE.HoldStatus in terms
    assert d.moved_iri(str(d.CORE) + "hold-status/no-hold") == "https://w3id.org/ds-bp/ontology/hold-status/no-hold"


def test_v2_passes_on_the_terms_moved_and_the_other_checks_see_no_change(baseline, rows, term_rows, moved):
    assert d.terms_moved(baseline, term_rows, moved) == []
    assert d.nothing_lost(baseline, rows, moved) == []
    assert d.only_approved_changed(baseline, moved, rows, set()) == []
    assert d.relationships_kept(baseline, moved, rows) == []


def test_v2_fails_when_a_term_has_no_row_two_rows_or_a_row_for_something_else(baseline, term_rows):
    extra = {"baseline_iri": d.NEW_PROC + "DSBP-P-000001", "new_iri": "", "status": "retained", "note": ""}
    fails = d.terms_moved(baseline, term_rows[1:] + [term_rows[2], extra])
    assert f"V2: term {term_rows[0]['baseline_iri']} has 0 rows in the term map; it needs exactly one" in fails
    assert f"V2: term {term_rows[2]['baseline_iri']} has 2 rows in the term map; it needs exactly one" in fails
    assert any("is not a module term of the baseline" in f for f in fails)


def test_v2_fails_when_a_term_gets_another_name_or_loses_its_type(baseline, term_rows, moved):
    renamed = [dict(r) for r in term_rows]
    renamed[0]["new_iri"] = "https://w3id.org/ds-bp/ontology/DSBP-X-000001"
    assert any("(DSBP-DEC-0091)" in f for f in d.terms_moved(baseline, renamed))
    g = copy(moved)
    new = URIRef(term_rows[0]["new_iri"])
    g.remove((new, RDF.type, None))
    assert any("does not carry its types" in f for f in d.terms_moved(baseline, term_rows, g))


def test_v2_fails_when_an_old_term_iri_is_left_or_a_term_is_minted_in_the_old_namespace(baseline, term_rows, moved):
    g = copy(moved)
    s = sorted(d.processes(g), key=str)[0]
    g.add((s, URIRef(term_rows[0]["baseline_iri"]), Literal("x")))      # the old property, used again
    assert any("its old IRI is still in the candidate" in f for f in d.terms_moved(baseline, term_rows, g))
    g = copy(moved)
    g.add((d.CORE.newTerm, RDF.type, OWL.ObjectProperty))
    assert "V2: https://w3id.org/mpc/ontology/modules/core/newTerm is a term in the old module namespace, which the " \
           "term map moves" in d.terms_moved(baseline, term_rows, g)


def test_v2_fails_on_an_exclusion_with_no_reason_or_a_new_iri(baseline, term_rows):
    broken = [dict(r) for r in term_rows]
    broken[0].update(status="excluded")
    fails = d.terms_moved(baseline, broken)
    assert any("excluded with no reason" in f for f in fails)
    assert any("excluded but still has a new IRI" in f for f in fails)


def test_the_command_line_checks_the_term_map(tmp_path, baseline, rows, term_rows, moved):
    cand, mp, tm = tmp_path / "c.ttl", tmp_path / "m.csv", tmp_path / "t.csv"
    moved.serialize(cand, format="turtle")
    for path, data in ((mp, rows), (tm, term_rows[1:])):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"])
            w.writeheader()
            w.writerows(data)
    args = ["--candidate", str(cand), "--map", str(mp), "--skip", "V1", "V3", "V4", "V5", "V6", "V7", "V8", "V9"]
    assert d.main(args) == 0
    assert d.main(args + ["--term-map", str(tm)]) == 1


# V2, the source records' move (DSBP-DEC-0092) -----------------------------------------------------------------------

@pytest.fixture(scope="session")
def source_rows(baseline) -> list[dict]:
    return [{"baseline_iri": str(t), "new_iri": d.moved_source_iri(str(t)), "status": "retained", "note": ""}
            for t in sorted(d.source_records(baseline), key=str)]


@pytest.fixture(scope="session")
def sources_out(candidate, source_rows) -> rdflib.Graph:
    """The identity candidate with every source record moved to the new namespace, and nothing else changed."""
    m = {URIRef(r["baseline_iri"]): URIRef(r["new_iri"]) for r in source_rows}
    out = rdflib.Graph()
    for s, p, o in candidate:
        out.add((m.get(s, s), p, m.get(o, o)))
    return out


def test_the_source_records_are_the_bibliographic_resources_under_the_old_source_namespace(baseline):
    records = d.source_records(baseline)
    assert len(records) == 302
    assert URIRef(d.OLD_SOURCE + "src-ccro-002a") in records
    assert d.moved_source_iri(d.OLD_SOURCE + "apqc-pcf-7.2.2/element/10003") == \
        "https://w3id.org/ds-bp/ontology/source/apqc-pcf-7.2.2/element/10003"


def test_v2_passes_on_the_sources_moved_and_the_other_checks_see_no_change(baseline, rows, source_rows, sources_out):
    assert d.sources_moved(baseline, source_rows, sources_out) == []
    assert d.nothing_lost(baseline, rows, sources_out) == []
    assert d.only_approved_changed(baseline, sources_out, rows, set()) == []
    assert d.relationships_kept(baseline, sources_out, rows) == []


def test_v3_accepts_an_approval_that_names_a_removed_record_by_its_old_iri(baseline, rows, source_rows, sources_out):
    # Batch B6's list names the records it re-pointed by their old IRIs (DSBP-DEC-0054).
    g = copy(sources_out)
    removed = URIRef(source_rows[0]["new_iri"])
    g.remove((removed, None, None))
    assert any("is not a process, changed" in f for f in d.only_approved_changed(baseline, g, rows, set()))
    assert d.only_approved_changed(baseline, g, rows, {source_rows[0]["baseline_iri"]}) == []


def test_v3_needs_its_own_name_for_a_record_added_or_changed_under_the_new_namespace(baseline, rows, source_rows,
                                                                                    sources_out):
    g = copy(sources_out)
    changed = URIRef(source_rows[0]["new_iri"])
    g.add((changed, DCTERMS.title, Literal("changed", lang="en")))
    added = URIRef(d.NEW_SOURCE + "a-record-the-baseline-lacks")
    g.add((added, DCTERMS.title, Literal("added", lang="en")))
    old_names = {source_rows[0]["baseline_iri"], d.OLD_SOURCE + "a-record-the-baseline-lacks"}
    fails = d.only_approved_changed(baseline, g, rows, old_names)
    assert any(str(changed) in f for f in fails) and any(str(added) in f for f in fails)
    assert d.only_approved_changed(baseline, g, rows, {str(changed), str(added)}) == []


def test_v3_fails_when_a_source_record_is_in_both_namespaces(baseline, rows, source_rows, sources_out):
    g = copy(sources_out)
    old, new = URIRef(source_rows[0]["baseline_iri"]), URIRef(source_rows[0]["new_iri"])
    for _, p, o in list(g.triples((new, None, None))):
        g.add((old, p, o))
    fails = d.only_approved_changed(baseline, g, rows, {str(old)})
    assert f"V3: the source record {d.local_id(str(old))} is in both the old and the new namespace" in fails


def test_v2_fails_when_a_source_has_no_row_two_rows_or_a_row_for_something_else(baseline, source_rows):
    extra = {"baseline_iri": d.NEW_PROC + "DSBP-P-000001", "new_iri": "", "status": "retained", "note": ""}
    fails = d.sources_moved(baseline, source_rows[1:] + [source_rows[2], extra])
    assert f"V2: source {source_rows[0]['baseline_iri']} has 0 rows in the source map; it needs exactly one" in fails
    assert f"V2: source {source_rows[2]['baseline_iri']} has 2 rows in the source map; it needs exactly one" in fails
    assert any("is not a source record of the baseline" in f for f in fails)
    assert any("is given to 2 sources" in f for f in fails)


def _ccro(source_rows) -> int:
    return next(i for i, r in enumerate(source_rows) if r["baseline_iri"].endswith("/src-ccro-002a"))


@pytest.mark.parametrize("keep", ["record", "citations"])
def test_v2_fails_when_an_excluded_source_is_under_the_new_namespace(baseline, source_rows, sources_out, keep):
    # Round 1's finding 1: the private workbook put back under the new namespace, as a record or by its citations.
    rows = [dict(r) for r in source_rows]
    i = _ccro(rows)
    rows[i].update(status="excluded", new_iri="", note="private (a test)")
    g, m = copy(sources_out), URIRef(source_rows[i]["new_iri"])
    g.remove((m, None, None) if keep == "citations" else (None, None, m))
    fails = d.sources_moved(baseline, rows, g)
    assert any("src-ccro-002a is excluded but is in the candidate under the new source namespace" in f for f in fails)
    g.remove((m, None, None))
    g.remove((None, None, m))
    assert not any("under the new source namespace" in f for f in d.sources_moved(baseline, rows, g))


def test_v2_fails_when_a_re_pointed_source_is_under_the_new_namespace(baseline, source_rows, sources_out):
    rows = [dict(r) for r in source_rows]
    i = _ccro(rows)
    address = URIRef("https://www.example.org/a-work")
    rows[i].update(status="modified", new_iri=str(address))
    g, m = copy(sources_out), URIRef(source_rows[i]["new_iri"])
    g.add((address, RDF.type, DCTERMS.BibliographicResource))
    fails = d.sources_moved(baseline, rows, g)
    assert any("src-ccro-002a is modified but is in the candidate under the new source namespace" in f for f in fails)
    for t in list(g.triples((m, None, None))) + list(g.triples((None, None, m))):
        g.remove(t)
    assert not any("under the new source namespace" in f for f in d.sources_moved(baseline, rows, g))


def test_v2_fails_when_a_source_gets_another_name_an_address_not_held_or_loses_its_type(baseline, source_rows,
                                                                                         sources_out):
    renamed = [dict(r) for r in source_rows]
    renamed[0]["new_iri"] = "https://w3id.org/ds-bp/ontology/source/DSBP-S-000001"
    assert any("(DSBP-DEC-0092)" in f for f in d.sources_moved(baseline, renamed))
    renamed[0]["new_iri"] = "https://www.example.org/a-work"
    assert any("is not a source record in the candidate" in f for f in d.sources_moved(baseline, renamed, sources_out))
    g = copy(sources_out)
    g.remove((URIRef(source_rows[0]["new_iri"]), RDF.type, None))
    assert any("does not carry its types" in f for f in d.sources_moved(baseline, source_rows, g))


def test_v2_fails_when_an_old_source_iri_is_left_or_one_is_minted_in_the_old_namespace(baseline, source_rows,
                                                                                       sources_out):
    g = copy(sources_out)
    s = sorted(d.processes(g), key=str)[0]
    g.add((s, DCTERMS.source, URIRef(source_rows[0]["baseline_iri"])))       # the old record, cited again
    assert any("its old IRI is still in the candidate" in f for f in d.sources_moved(baseline, source_rows, g))
    g = copy(sources_out)
    g.add((s, DCTERMS.source, URIRef(d.OLD_SOURCE + "a-new-work")))
    assert "V2: https://w3id.org/mpc/ontology/source/a-new-work is in the old source namespace, which the source " \
           "map empties" in d.sources_moved(baseline, source_rows, g)


def test_v2_fails_on_a_source_exclusion_with_no_reason_or_a_new_iri(baseline, source_rows):
    broken = [dict(r) for r in source_rows]
    broken[0].update(status="excluded")
    fails = d.sources_moved(baseline, broken)
    assert any("excluded with no reason" in f for f in fails)
    assert any("excluded but still has a new IRI" in f for f in fails)


def test_the_command_line_checks_the_source_map(tmp_path, baseline, rows, source_rows, sources_out):
    cand, mp, sm = tmp_path / "c.ttl", tmp_path / "m.csv", tmp_path / "s.csv"
    sources_out.serialize(cand, format="turtle")
    for path, data in ((mp, rows), (sm, source_rows[1:])):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"])
            w.writeheader()
            w.writerows(data)
    args = ["--candidate", str(cand), "--map", str(mp), "--skip", "V1", "V3", "V4", "V5", "V6", "V7", "V8", "V9"]
    assert d.main(args) == 0
    assert d.main(args + ["--source-map", str(sm)]) == 1


# V2, the canonical facts' and scoped sequences' dispositions (DSBP-DEC-0093) ---------------------------------------

def _without_facts(g: rdflib.Graph) -> rdflib.Graph:
    """The graph with every relationship record and every fact's direct triple removed, and nothing else changed."""
    out = copy(g)
    for r in d.relationship_records(g):
        direct = d._direct(g, r)
        if direct is not None:
            out.remove(direct)
        out.remove((r, None, None))
        out.remove((None, None, r))
    return out


@pytest.fixture(scope="session")
def fact_rows(baseline) -> list[dict]:
    return [{"baseline_iri": str(t), "new_iri": "", "status": "excluded", "note": "held: test"}
            for t in sorted(d.relationship_records(baseline), key=str)]


@pytest.fixture(scope="session")
def facts_out(candidate) -> rdflib.Graph:
    return _without_facts(candidate)


def a_fact(baseline) -> URIRef:
    return sorted(x for x in d.relationship_records(baseline) if str(x).startswith(d.OLD_FACT))[0]


def test_the_relationship_records_are_the_facts_and_sequences_under_the_old_namespace(baseline):
    records = d.relationship_records(baseline)
    assert len(records) == 657
    assert sum(1 for r in records if str(r).startswith(d.OLD_FACT)) == 640
    assert sum(1 for r in records if str(r).startswith(d.OLD_SEQUENCE)) == 17
    s, p, o = d._direct(baseline, a_fact(baseline))
    assert (s, p, o) in baseline and p == d.CORE.precedes


def test_v2_passes_when_every_fact_is_excluded_with_its_direct_triple(baseline, rows, fact_rows, facts_out):
    assert d.facts_dispositioned(baseline, fact_rows, facts_out, rows) == []
    assert d.nothing_lost(baseline, rows, facts_out) == []


def test_v2_fails_when_an_excluded_facts_direct_triple_stays(baseline, rows, candidate, fact_rows):
    g = copy(candidate)
    for r in d.relationship_records(candidate):
        g.remove((r, None, None))
    fails = d.facts_dispositioned(baseline, fact_rows, g, rows)
    assert any("is excluded but its direct triple is still in the candidate" in f for f in fails)
    assert not any("old IRI is still in the candidate" in f for f in fails)


def test_v2_checks_the_ends_and_the_direct_triple_of_a_kept_fact(baseline, rows, candidate, fact_rows, facts_out):
    fact = a_fact(baseline)
    new = URIRef("https://w3id.org/ds-bp/ontology/fact/F-000001")
    kept = [dict(r) for r in fact_rows]
    i = next(k for k, r in enumerate(kept) if r["baseline_iri"] == str(fact))
    kept[i].update(status="retained", new_iri=str(new), note="promoted: test")
    old_fact = next(x for x in d.relationship_records(candidate) if x == fact)
    g = copy(facts_out)
    for p, o in candidate.predicate_objects(old_fact):
        g.add((new, d._same_predicate(p), o))
    g.add(d._direct(candidate, old_fact))
    assert d.facts_dispositioned(baseline, kept, g, rows) == []
    wrong = copy(g)
    wrong.remove((new, d.DSBP.factObject, None))
    wrong.add((new, d.DSBP.factObject, URIRef(d.NEW_PROC + "DSBP-P-999999")))
    assert any("its factObject is not the new IRI" in f for f in d.facts_dispositioned(baseline, kept, wrong, rows))
    gone = copy(g)
    gone.remove(d._direct(candidate, old_fact))
    assert any("its direct triple is gone" in f for f in d.facts_dispositioned(baseline, kept, gone, rows))
    kept[i]["new_iri"] = d.OLD_FACT + "elsewhere"
    assert any("is not in the new namespace" in f for f in d.facts_dispositioned(baseline, kept))


def test_v2_fails_when_a_fact_has_no_row_two_rows_a_row_for_something_else_or_a_bad_status(baseline, fact_rows):
    extra = {"baseline_iri": d.NEW_PROC + "DSBP-P-000001", "new_iri": "", "status": "excluded", "note": "x"}
    odd = dict(fact_rows[3], status="modified")
    fails = d.facts_dispositioned(baseline, fact_rows[1:3] + [fact_rows[2], odd, extra] + fact_rows[4:])
    assert f"V2: fact {fact_rows[0]['baseline_iri']} has 0 rows in the fact map; it needs exactly one" in fails
    assert f"V2: fact {fact_rows[2]['baseline_iri']} has 2 rows in the fact map; it needs exactly one" in fails
    assert any("is not a canonical fact or scoped sequence of the baseline" in f for f in fails)
    assert any("a fact is retained or excluded" in f for f in fails)


def test_v2_fails_when_an_old_fact_iri_is_left_or_one_is_minted_in_the_old_namespace(baseline, rows, fact_rows,
                                                                                     facts_out):
    g = copy(facts_out)
    g.add((URIRef(fact_rows[0]["baseline_iri"]), RDFS.comment, Literal("x")))
    assert any("its old IRI is still in the candidate" in f
               for f in d.facts_dispositioned(baseline, fact_rows, g, rows))
    g = copy(facts_out)
    g.add((URIRef(d.OLD_SEQUENCE + "a-new-one"), RDFS.comment, Literal("x")))
    assert "V2: https://w3id.org/mpc/ontology/sequence/a-new-one is in the old namespace's fact or sequence path, " \
           "which the fact map empties" in d.facts_dispositioned(baseline, fact_rows, g, rows)


def test_v2_fails_on_a_fact_exclusion_with_no_reason_or_a_new_iri(baseline, fact_rows):
    broken = [dict(r) for r in fact_rows]
    broken[0].update(note="", new_iri="https://w3id.org/ds-bp/ontology/fact/x")
    fails = d.facts_dispositioned(baseline, broken)
    assert any("excluded with no reason" in f for f in fails)
    assert any("excluded but still has a new IRI" in f for f in fails)


def test_the_command_line_checks_the_fact_map(tmp_path, baseline, rows, fact_rows, facts_out):
    cand, mp, fm = tmp_path / "c.ttl", tmp_path / "m.csv", tmp_path / "f.csv"
    facts_out.serialize(cand, format="turtle")
    for path, data in ((mp, rows), (fm, fact_rows[1:])):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"])
            w.writeheader()
            w.writerows(data)
    args = ["--candidate", str(cand), "--map", str(mp), "--skip", "V1", "V3", "V4", "V5", "V6", "V7", "V8", "V9"]
    assert d.main(args) == 0
    assert d.main(args + ["--fact-map", str(fm)]) == 1


def test_v2_fails_on_a_relationship_no_fact_records(baseline, rows, fact_rows, facts_out):
    g = copy(facts_out)
    a, b = sorted(d.processes(g))[:2]
    assert d.unrecorded_relationships(baseline, g) == []
    g.add((a, d.DSBP.dependsOnOutputOf, b))
    want = f"V2: the relationship {d.local_id(str(a))} dependsOnOutputOf {d.local_id(str(b))} has no canonical fact " \
           "recording it"
    assert want in d.facts_dispositioned(baseline, fact_rows, g, rows)
    assert d.unrecorded_relationships(baseline, baseline) == []


# A module after the core (batch B29, DSBP-DEC-0102) ----------------------------------------------------------------

LANE_NS = d.module_namespace("lane")
OLD_LANE_SOURCE = URIRef(d.OLD_SOURCE + "office-lanes")


@pytest.fixture(scope="session")
def lane_baseline() -> rdflib.Graph:
    return d.load(d.MODULE_BASELINES["lane"])


@pytest.fixture(scope="session")
def core_process_rows() -> list[dict]:
    return d.read_map(Path(__file__).resolve().parents[1] / "migration" / "core-process-map.csv")


@pytest.fixture(scope="session")
def lane_rows(lane_baseline, core_process_rows) -> list[dict]:
    """The lane baseline's map built by hand: each term moved with its local path, the internal list excluded, and each
    placement on the new IRI the core's process map gives its process."""
    to_new = d.old_to_new(core_process_rows)
    out = [{"baseline_iri": str(t), "new_iri": str(d._same_predicate(t)), "status": "retained", "note": ""}
           for t in sorted(d.module_terms(lane_baseline, LANE_NS), key=str)]
    out.append({"baseline_iri": str(OLD_LANE_SOURCE), "new_iri": "", "status": "excluded", "note": "internal"})
    out += [{"baseline_iri": str(s), "new_iri": to_new[str(s)], "status": "retained", "note": ""}
            for s in sorted(lane_baseline.subjects(LANE_NS.officeLane, None), key=str)]
    return out


@pytest.fixture(scope="session")
def lane_candidate(lane_baseline, lane_rows) -> rdflib.Graph:
    """The lane baseline moved: terms and placements at their new IRIs, the header under the new namespace, the internal
    list and its citations gone, and nothing else changed."""
    moves = {r["baseline_iri"]: r["new_iri"] for r in lane_rows if r["new_iri"]}
    old_header, new_header = URIRef(str(LANE_NS).rstrip("/")), URIRef(f"{d.DSBP}modules/lane")
    out = rdflib.Graph()
    for s, p, o in lane_baseline:
        if s == OLD_LANE_SOURCE or o == OLD_LANE_SOURCE:
            continue
        if s == old_header:
            if p in (RDF.type, DCTERMS.description):
                out.add((new_header, p, o))
            continue
        out.add(tuple(URIRef(moves.get(str(x), str(d._same_predicate(x)))) if isinstance(x, URIRef) else x
                      for x in (s, p, o)))
    return out


def test_a_lane_term_moves_like_a_core_term():
    assert d._same_predicate(LANE_NS.officeLane) == d.DSBP.officeLane
    assert d._same_predicate(URIRef(f"{LANE_NS}lane/front-office")) == URIRef(f"{d.DSBP}lane/front-office")
    assert d._same_predicate(d.CORE.holdStatus) == d.DSBP.holdStatus
    assert d.module_terms(d.load(d.MODULE_BASELINES["lane"]), LANE_NS)
    assert d._same_predicate(URIRef(str(LANE_NS).rstrip("/"))) == URIRef(str(LANE_NS).rstrip("/"))


def test_a_renamed_path_takes_its_new_prefix():
    system = d.module_namespace("system")
    assert d._same_predicate(URIRef(f"{system}kind/office-tool")) == URIRef(f"{d.DSBP}system-kind/office-tool")
    assert d._same_predicate(system.systemKind) == d.DSBP.systemKind
    assert d._same_predicate(URIRef(f"{LANE_NS}kind/x")) == URIRef(f"{d.DSBP}kind/x")
    assert d._unmoved(f"{d.DSBP}system-kind/office-tool", system) == f"{system}kind/office-tool"
    assert d._unmoved(f"{d.DSBP}lane/front-office", LANE_NS) == f"{LANE_NS}lane/front-office"


def test_v2_passes_on_the_moved_lane_module(lane_baseline, lane_rows, lane_candidate, core_process_rows):
    assert d.module_moved(lane_baseline, lane_rows, lane_candidate, core_process_rows, LANE_NS) == []


def test_v2_fails_when_an_excluded_term_comes_back_or_has_no_reason(lane_baseline, lane_rows, lane_candidate,
                                                                    core_process_rows):
    """An excluded term or source record carried over whole under the new namespace passes V3, so V2 fails it; and an
    excluded row needs a note, since V3 approves the removal by that row alone (batch B32's quick check, findings 1
    and 2; decision pack 8, Part 8, under DSBP-DEC-0104)."""
    back = copy(lane_candidate)
    for p, o in lane_baseline.predicate_objects(OLD_LANE_SOURCE):
        back.add((d._same_predicate(OLD_LANE_SOURCE), p, o))
    assert any("is excluded, but its new IRI" in f
               for f in d.module_moved(lane_baseline, lane_rows, back, core_process_rows, LANE_NS))
    silent = [dict(r, note="") if r["status"] == "excluded" else r for r in lane_rows]
    assert any("is excluded with no note saying why" in f
               for f in d.module_moved(lane_baseline, silent, lane_candidate, core_process_rows, LANE_NS))
    flipped = [dict(r, status="excluded", new_iri="") if r["baseline_iri"] == str(LANE_NS.OfficeLane) else r
               for r in lane_rows]
    fails = d.module_moved(lane_baseline, flipped, lane_candidate, core_process_rows, LANE_NS)
    assert any("is excluded with no note saying why" in f for f in fails)
    assert any("is excluded, but its new IRI" in f for f in fails)


def test_v2_fails_when_a_lane_term_has_no_row_or_an_extra_row(lane_baseline, lane_rows, lane_candidate,
                                                             core_process_rows):
    fails = d.module_moved(lane_baseline, lane_rows[1:], lane_candidate, core_process_rows, LANE_NS)
    assert any("has 0 rows in the term map" in f for f in fails)
    extra = lane_rows + [{"baseline_iri": "https://example.org/x", "new_iri": "", "status": "excluded", "note": "x"}]
    fails = d.module_moved(lane_baseline, extra, lane_candidate, core_process_rows, LANE_NS)
    assert any("neither a term, a source record nor a placed process" in f for f in fails)


def test_v2_fails_when_a_placement_goes_to_another_process(lane_baseline, lane_rows, lane_candidate,
                                                          core_process_rows):
    rows = [dict(r) for r in lane_rows]
    placement = next(r for r in rows if r["baseline_iri"].startswith(d.OLD_PROC))
    placement["new_iri"] = f"{d.NEW_PROC}DSBP-P-000001"
    fails = d.module_moved(lane_baseline, rows, lane_candidate, core_process_rows, LANE_NS)
    assert any("not to" in f and "the new IRI the core's process map gives it" in f for f in fails)


def test_v2_fails_when_a_placement_is_dropped_moved_to_another_lane_or_added(lane_baseline, lane_rows, lane_candidate,
                                                                            core_process_rows):
    placement = next(r for r in lane_rows if r["baseline_iri"].startswith(d.OLD_PROC))
    new = URIRef(placement["new_iri"])
    dropped = copy(lane_candidate)
    dropped.remove((new, None, None))
    assert any("does not carry the baseline's statements" in f
               for f in d.module_moved(lane_baseline, lane_rows, dropped, core_process_rows, LANE_NS))
    other = copy(lane_candidate)
    other.set((new, d.DSBP.officeLane, URIRef(f"{d.DSBP}lane/operations")))
    if (new, d.DSBP.officeLane, URIRef(f"{d.DSBP}lane/operations")) in lane_candidate:
        other.set((new, d.DSBP.officeLane, URIRef(f"{d.DSBP}lane/back-office")))
    assert any("does not carry the baseline's statements" in f
               for f in d.module_moved(lane_baseline, lane_rows, other, core_process_rows, LANE_NS))
    added = copy(lane_candidate)
    added.add((URIRef(f"{d.NEW_PROC}DSBP-P-000001"), d.DSBP.officeLane, URIRef(f"{d.DSBP}lane/operations")))
    assert any("which no row of the module map pairs" in f
               for f in d.module_moved(lane_baseline, lane_rows, added, core_process_rows, LANE_NS))


def test_v2_fails_when_an_old_placement_term_source_or_header_is_left(lane_baseline, lane_rows, lane_candidate,
                                                                     core_process_rows):
    old_proc = next(r["baseline_iri"] for r in lane_rows if r["baseline_iri"].startswith(d.OLD_PROC))
    for extra, want in (((URIRef(old_proc), d.DSBP.officeLane, URIRef(f"{d.DSBP}lane/operations")),
                         "its old IRI is still in the candidate"),
                        ((LANE_NS.officeLane, RDF.type, OWL.ObjectProperty), "its old IRI is still in the candidate"),
                        ((OLD_LANE_SOURCE, RDF.type, DCTERMS.BibliographicResource), "old IRI is still in the candidate"),
                        ((URIRef(str(LANE_NS).rstrip("/")), RDF.type, OWL.Ontology), "under an old module namespace")):
        bad = copy(lane_candidate)
        bad.add(extra)
        fails = d.module_moved(lane_baseline, lane_rows, bad, core_process_rows, LANE_NS)
        assert any(want in f for f in fails), extra


def test_v3_in_module_mode_passes_a_move_and_fails_an_unapproved_change(lane_baseline, lane_rows, lane_candidate):
    placements = d.split_module_rows(lane_rows, LANE_NS)[2]
    header = {str(LANE_NS).rstrip("/"), f"{d.DSBP}modules/lane", str(OLD_LANE_SOURCE)}
    lanes = {str(d._same_predicate(t)) for t in d.module_terms(lane_baseline, LANE_NS)}
    assert d.only_approved_changed(lane_baseline, lane_candidate, placements, header | lanes, module=True) == []
    assert d.only_approved_changed(lane_baseline, lane_candidate, placements, header, module=True)  # lanes lost a source
    bad = copy(lane_candidate)
    bad.set((d.DSBP.OfficeLane, RDFS.label, Literal("changed", lang="en")))
    fails = d.only_approved_changed(lane_baseline, bad, placements, header | (lanes - {str(d.DSBP.OfficeLane)}),
                                    module=True)
    assert any("OfficeLane" in f for f in fails)


def test_v3_in_module_mode_approves_a_removed_term_by_its_map_row(lane_baseline, lane_rows, lane_candidate):
    """A term or source record the module's map excludes, and the candidate removes, needs no line on the approved
    list (decision pack 8, Part 8, under DSBP-DEC-0104); a removed one the map keeps still fails."""
    placements = d.split_module_rows(lane_rows, LANE_NS)[2]
    header = {str(LANE_NS).rstrip("/"), f"{d.DSBP}modules/lane"}
    lanes = {str(d._same_predicate(t)) for t in d.module_terms(lane_baseline, LANE_NS)}
    excluded = frozenset(r["baseline_iri"] for r in lane_rows if r["status"] == "excluded")
    assert str(OLD_LANE_SOURCE) in excluded
    assert any("office-lanes" in f for f in d.only_approved_changed(lane_baseline, lane_candidate, placements,
                                                                    header | lanes, module=True))
    assert d.only_approved_changed(lane_baseline, lane_candidate, placements, header | lanes, module=True,
                                   excluded=excluded) == []
    bad = copy(lane_candidate)
    bad.remove((d.DSBP.OfficeLanes, None, None))
    fails = d.only_approved_changed(lane_baseline, bad, placements, header | (lanes - {str(d.DSBP.OfficeLanes)}),
                                    module=True, excluded=excluded)
    assert any("OfficeLanes" in f for f in fails)


def test_no_approved_list_names_an_excluded_term_under_the_new_namespace():
    """An approved list that named an excluded 1.2 term under the new namespace would read as if the reference held
    it (decision pack 8, Part 8, under DSBP-DEC-0104). Every module's approved list is read: each module that
    MODULE_BASELINES names."""
    migration = Path(d.__file__).resolve().parents[1] / "migration"
    checked = []
    for name in sorted(d.MODULE_BASELINES):
        path, term_map = migration / f"{name}-approved.txt", migration / f"{name}-term-map.csv"
        moved = {d.moved_iri(r["baseline_iri"]) for r in d.read_map(term_map) if r["status"] == "excluded"}
        moved = {x for x in moved if x.startswith(str(d.DSBP))}
        assert d.read_approved(path) & moved == set(), path.name
        checked.append(name)
    assert {"lane", "party"} <= set(checked)


def test_the_system_and_party_lists_hold_no_old_iri_and_no_vendor_path():
    """V3 approves by the map each removal map_approved_removals names (excluded rows, source records re-pointed to
    another IRI, the 1.2 header), so the system and party approved lists hold no 1.2 IRI and no vendor path, and V3
    still passes on both modules (batch B32's stack check, minor 2)."""
    migration = Path(d.__file__).resolve().parents[1] / "migration"
    for name in ("system", "party"):
        lines = sorted(d.read_approved(migration / f"{name}-approved.txt"))
        assert not [x for x in lines if x.startswith("https://w3id.org/mpc/") or "vendor" in x], name
        ns = d.module_namespace(name)
        rows = d.read_map(migration / f"{name}-term-map.csv")
        removals = d.map_approved_removals(rows, ns)
        assert str(ns).rstrip("/") in removals
        baseline = d.load(d.MODULE_BASELINES[name])
        candidate = d.load(Path(d.__file__).resolve().parents[1] / "ontology" / name / f"{name}.ttl")
        placements = d.split_module_rows(rows, ns)[2]
        assert d.only_approved_changed(baseline, candidate, placements, set(lines), module=True,
                                       excluded=removals) == []
        assert d.only_approved_changed(baseline, candidate, placements, set(lines), module=True)  # the map is needed


def test_v6_in_module_mode_reads_a_lane_definition_against_its_old_iri(lane_baseline, lane_rows, lane_candidate):
    placements = d.split_module_rows(lane_rows, LANE_NS)[2]
    assert d.evidence(lane_baseline, lane_candidate, placements, LANE_NS) == []
    assert d.evidence(lane_baseline, lane_candidate, placements)  # read against the core's namespace, all look new
    bad = copy(lane_candidate)
    front = URIRef(f"{d.DSBP}lane/front-office")
    bad.set((front, SKOS.definition, Literal("Changed.", lang="en")))
    assert any("front-office" in f for f in d.evidence(lane_baseline, bad, placements, LANE_NS))


def test_v4_runs_the_module_shapes_over_the_module_and_its_closure(tmp_path, lane_candidate):
    shapes = tmp_path / "s-shapes.ttl"
    shapes.write_text("@prefix sh: <http://www.w3.org/ns/shacl#> .\n@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n"
                      f"<urn:s> a sh:NodeShape ; sh:targetSubjectsOf <{d.DSBP}officeLane> ; sh:property [ sh:path "
                      "skos:prefLabel ; sh:minCount 1 ] .\n", encoding="utf-8")
    assert d.structure(lane_candidate, shapes)  # the processes' labels are in the core, not the module
    assert d.structure(lane_candidate, shapes, d.load(d.WORKING_CORE)) == []


def _q(tmp_path: Path, query: str, answer: str | None) -> tuple[Path, Path]:
    qs, ans = tmp_path / "queries", tmp_path / "answers"
    qs.mkdir(parents=True, exist_ok=True)
    ans.mkdir(parents=True, exist_ok=True)
    (qs / "q.rq").write_text(query, encoding="utf-8")
    if answer is not None:
        (ans / "q.csv").write_text(answer, encoding="utf-8")
    return qs, ans


def test_v9_passes_when_a_query_returns_its_answer_and_fails_otherwise(tmp_path, lane_candidate):
    query = f"SELECT ?p WHERE {{ ?p <{d.DSBP}officeLane> <{d.DSBP}lane/front-office> }}"
    right = f"p\n{d.NEW_PROC}DSBP-P-000230\n"
    assert d.competency_questions(lane_candidate, *_q(tmp_path / "a", query, right)) == []
    assert any("returns 1 rows, not the 2" in f for f in d.competency_questions(
        lane_candidate, *_q(tmp_path / "b", query, right + f"{d.NEW_PROC}DSBP-P-000001\n")))
    assert any("has no answer file" in f for f in d.competency_questions(lane_candidate, *_q(tmp_path / "c", query, None)))
    assert any("records no rows" in f for f in d.competency_questions(lane_candidate, *_q(tmp_path / "d", query, "p\n")))
    assert any("does not run" in f for f in d.competency_questions(lane_candidate, *_q(tmp_path / "e", "SELECT nope",
                                                                                         right)))
    assert any("returns the variables" in f for f in d.competency_questions(
        lane_candidate, *_q(tmp_path / "f", query, f"x\n{d.NEW_PROC}DSBP-P-000230\n")))
    qs, ans = _q(tmp_path / "g", query, right)
    (ans / "orphan.csv").write_text(right, encoding="utf-8")
    assert any("has no query" in f for f in d.competency_questions(lane_candidate, qs, ans))


def test_the_command_line_needs_a_term_map_for_a_module(tmp_path):
    with pytest.raises(SystemExit):
        d.main(["--module", "lane", "--candidate", str(d.MODULE_BASELINES["lane"]), "--map", str(tmp_path / "m.csv")])


def test_v9_fails_on_the_command_line_without_queries(tmp_path, capsys, lane_rows, lane_candidate):
    c, m, t = tmp_path / "lane.ttl", tmp_path / "core-map.csv", tmp_path / "lane-map.csv"
    lane_candidate.serialize(c, format="turtle")
    shutil.copy(Path(__file__).resolve().parents[1] / "migration" / "core-process-map.csv", m)
    with t.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"])
        w.writeheader()
        w.writerows(lane_rows)
    args = ["--module", "lane", "--candidate", str(c), "--map", str(m), "--term-map", str(t)]
    assert d.main(args + ["--skip", "V1", "V3", "V4", "V5", "V6", "V7", "V8"]) == 1
    assert "V2: pass" in capsys.readouterr().out
    assert d.main(args + ["--skip", "V1", "V3", "V4", "V5", "V6", "V7", "V8", "V9"]) == 0


# Review fixes for batch B29 (DSBP-DEC-0102) ------------------------------------------------------------------------

@pytest.mark.parametrize("predicate, value", [
    (SKOS.prefLabel, Literal("Front Desk", lang="en")),
    (SKOS.definition, Literal("Changed.", lang="en")),
    (SKOS.notation, Literal("front")),
    (SKOS.inScheme, URIRef(f"{d.DSBP}OtherLanes")),
])
def test_v2_fails_when_a_retained_module_term_changes_its_label_definition_notation_or_scheme(
        lane_baseline, lane_rows, lane_candidate, core_process_rows, predicate, value):
    front = URIRef(f"{d.DSBP}lane/front-office")
    bad = copy(lane_candidate)
    bad.set((front, predicate, value))
    fails = d.module_moved(lane_baseline, lane_rows, bad, core_process_rows, LANE_NS)
    assert any("front-office" in f and "differs from the baseline" in f for f in fails), fails


@pytest.mark.parametrize("term, predicate, value", [
    ("officeLane", RDFS.label, Literal("lane of the office", lang="en")),
    ("OfficeLane", RDFS.label, Literal("Desk", lang="en")),
    ("lane/front-office", SKOS.topConceptOf, URIRef(f"{d.DSBP}OtherLanes")),
    ("officeLane", RDFS.range, URIRef(f"{d.DSBP}OtherLane")),
])
def test_v2_fails_when_a_retained_module_term_changes_its_rdfs_label_top_concept_or_range(
        lane_baseline, lane_rows, lane_candidate, core_process_rows, term, predicate, value):
    """Review round 2, N1: the property, the class and the code list carry their label in rdfs:label; a lane names its
    list in skos:topConceptOf; the property names its class in rdfs:range."""
    subject = URIRef(f"{d.DSBP}{term}")
    assert list(lane_candidate.objects(subject, predicate))
    bad = copy(lane_candidate)
    bad.set((subject, predicate, value))
    fails = d.module_moved(lane_baseline, lane_rows, bad, core_process_rows, LANE_NS)
    assert any(f"term {term.split('/')[-1]} " in f and d.local_id(str(predicate)) in f for f in fails), fails


def test_v9_runs_only_the_listed_queries(tmp_path, lane_candidate):
    query = f"SELECT ?p WHERE {{ ?p <{d.DSBP}officeLane> <{d.DSBP}lane/front-office> }}"
    qs, ans = _q(tmp_path, query, f"p\n{d.NEW_PROC}DSBP-P-000230\n")
    (qs / "other.rq").write_text("SELECT nope", encoding="utf-8")  # another module's query, not listed
    assert d.competency_questions(lane_candidate, qs, ans, only=["q"]) == []
    assert d.competency_questions(lane_candidate, qs, ans)  # unlisted, the broken query runs and fails
    assert any("is listed but has no query" in f for f in d.competency_questions(lane_candidate, qs, ans,
                                                                                    only=["q", "missing"]))


def test_the_command_line_reads_the_modules_questions_from_its_manifest(tmp_path, capsys, lane_rows, lane_candidate):
    folder = tmp_path / "lane"
    folder.mkdir()
    c, m, t = folder / "lane.ttl", tmp_path / "core-map.csv", tmp_path / "lane-map.csv"
    lane_candidate.serialize(c, format="turtle")
    shutil.copy(Path(__file__).resolve().parents[1] / "migration" / "core-process-map.csv", m)
    with t.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"])
        w.writeheader()
        w.writerows(lane_rows)
    query = f"SELECT ?p WHERE {{ ?p <{d.DSBP}officeLane> <{d.DSBP}lane/front-office> }}"
    qs, ans = _q(tmp_path / "cq", query, f"p\n{d.NEW_PROC}DSBP-P-000230\n")
    (qs / "other.rq").write_text("SELECT nope", encoding="utf-8")
    args = ["--module", "lane", "--candidate", str(c), "--map", str(m), "--term-map", str(t), "--queries", str(qs),
            "--answers", str(ans), "--skip", "V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8"]
    assert d.main(args) == 1  # no manifest: every query runs, the other module's too
    (folder / "manifest.json").write_text(json.dumps({"questions": {"9": ["q"]}}), encoding="utf-8")
    capsys.readouterr()
    assert d.main(args) == 0
    assert "V9: pass" in capsys.readouterr().out


def test_v9_checked_control_requires_a_valid_empty_result(tmp_path):
    graph = rdflib.Graph()
    query = "SELECT ?p WHERE { ?p a <urn:example:Conflict> }"
    queries, answers = _q(tmp_path, query, "p\n")
    checked = {"control_checked": frozenset({"q"})}
    assert d.competency_questions(graph, queries, answers, **checked) == []
    assert "records no rows" in d.competency_questions(graph, queries, answers)[0]

    graph.add((URIRef("urn:example:record"), RDF.type, URIRef("urn:example:Conflict")))
    assert "returns 1 rows, not the 0" in d.competency_questions(graph, queries, answers, **checked)[0]
    graph.remove((None, None, None))

    (answers / "q.csv").write_text("", encoding="utf-8")
    assert "records no rows" in d.competency_questions(graph, queries, answers, **checked)[0]
    (answers / "q.csv").write_text("wrong_header\n", encoding="utf-8")
    assert "returns the variables" in d.competency_questions(graph, queries, answers, **checked)[0]


def test_v9_empty_kpi_waiting_list_checks_the_graph_independently(tmp_path):
    graph = rdflib.Graph()
    query = (d.ROOT / "ds_business_process/regression/queries/q33c-waiting-links.rq").read_text(encoding="utf-8")
    queries, answers = _q(tmp_path, query, "notation\n")
    (queries / "q.rq").rename(queries / "q33c-waiting-links.rq")
    (answers / "q.csv").rename(answers / "q33c-waiting-links.csv")
    assert d.competency_questions(graph, queries, answers) == []

    measure = URIRef("urn:example:measure")
    graph.add((measure, SKOS.notation, Literal("DSBP-M-000001")))
    graph.add((measure, SKOS.editorialNote, Literal('Waiting link: process "Example".', lang="en")))
    assert any("returns 1 rows" in issue for issue in d.competency_questions(graph, queries, answers))

    (queries / "q33c-waiting-links.rq").write_text(query.replace("Waiting link", "Wrong prefix"), encoding="utf-8")
    assert any("the graph carries a waiting-link note" in issue
               for issue in d.competency_questions(graph, queries, answers))
    (answers / "q33c-waiting-links.csv").write_text("wrong_header\n", encoding="utf-8")
    assert any("records no rows" in issue for issue in d.competency_questions(graph, queries, answers))


def test_shared_bibliography_rejects_metadata_loss_and_preserves_citations():
    source = URIRef("https://example.org/public-definition")
    term = URIRef("https://example.org/term")
    owner = rdflib.Graph()
    owner.add((source, RDF.type, DCTERMS.BibliographicResource))
    owner.add((source, DCTERMS.title, Literal("Public definition")))
    owner.add((source, DCTERMS.publisher, Literal("Example publisher")))
    owner.add((source, DCTERMS.issued, Literal("2025-01-01", datatype=XSD.date)))
    owner.add((source, d.DSBP.accessDate, Literal("2026-11-26", datatype=XSD.date)))
    consumer = rdflib.Graph() + owner
    consumer.set((source, d.DSBP.accessDate, Literal("2026-11-27", datatype=XSD.date)))
    citation = (term, DCTERMS.source, source)
    consumer.add(citation)
    edge = (source, DCTERMS.identifier, Literal("extra-edition-record"))
    consumer.add(edge)
    with pytest.raises(ValueError, match="metadata does not agree"):
        d.reuse_public_bibliography(consumer, owner, source)
    assert edge in consumer
    consumer.remove(edge)
    d.reuse_public_bibliography(consumer, owner, source)
    assert set(consumer) == {citation}


def test_complete_package_bibliography_validates_ownership_and_declared_dependencies():
    source = URIRef("https://example.org/public-definition")
    description = (source, RDF.type, DCTERMS.BibliographicResource)
    owner = rdflib.Graph().add(description)
    consumer = rdflib.Graph().add((URIRef("https://example.org/term"), DCTERMS.source, source))
    graphs = {"owner": owner, "consumer": consumer}
    direct = {"owner": set(), "consumer": {"owner"}}
    assert d.package_bibliography(graphs, direct) == []
    assert d.package_bibliography(graphs, {"owner": set(), "consumer": set()}) == [
        f"consumer: declare owner as a direct bibliography dependency for {source}."
    ]
    consumer.add(description)
    assert d.package_bibliography(graphs, direct) == [
        f"{source}: bibliography is declared by consumer and owner."
    ]
    consumer.remove(description)
    owner.remove(description)
    assert d.package_bibliography(graphs, direct) == [f"consumer: no selected bibliography record for {source}."]


def test_packaged_core_disallows_a_skipped_gate():
    from ds_business_process.validation import dsbp_checks as checks

    with pytest.raises(SystemExit) as out:
        checks.main(["--release-tree", "/bundle", "--package-index", "/index", "--skip", "V9"])
    assert out.value.code == 2


def test_packaged_core_approves_only_bibliographic_stubs_of_mapped_excluded_sequences():
    from rdflib import Graph
    from rdflib.namespace import DCTERMS, OWL
    from ds_business_process.validation.packaged_core import archived_stubs, prune_archived_stubs

    source = URIRef("urn:example:archived-citation")
    sequence = URIRef("https://example.org/sequence/approved-removal")
    old = Graph()
    old.add((source, RDF.type, DCTERMS.BibliographicResource))
    old.add((source, DCTERMS.title, Literal("Example historical citation")))
    old.add((sequence, DCTERMS.source, source))
    rows = [{"baseline_iri": str(source), "new_iri": "", "status": "archived", "basis": "DSBP-DEC-0093"}]
    facts = [{"baseline_iri": str(sequence), "new_iri": "", "status": "excluded"}]
    assert archived_stubs(rows, facts, old, Graph()) == {str(source)}
    with pytest.raises(ValueError, match="no longer an unused"):
        archived_stubs(rows, [], old, Graph())
    with pytest.raises(ValueError, match="no longer an unused"):
        archived_stubs(rows, facts, old, old)

    active_citation = (URIRef("https://example.org/active-process"), DCTERMS.source, source)
    candidate = Graph()
    for predicate, value in old.predicate_objects(source):
        candidate.add((source, predicate, value))
    candidate.add(active_citation)
    current = set(candidate)
    with pytest.raises(ValueError, match="no longer an unused"):
        prune_archived_stubs(rows, facts, old, candidate)
    assert set(candidate) == current

    candidate.remove(active_citation)
    prune_archived_stubs(rows, facts, old, candidate)
    assert not len(candidate)

    old.add((source, RDF.type, OWL.Class))
    with pytest.raises(ValueError, match="no longer an unused"):
        archived_stubs(rows, facts, old, Graph())
