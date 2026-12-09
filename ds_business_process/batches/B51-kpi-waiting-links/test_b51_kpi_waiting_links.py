"""Tests for batch B51, the kpi module's waiting links (DSBP-DEC-0131), written before the step was run (validation
first, DSBP-DEC-0011). The expected changes are `repoints.csv`, `held.csv` and `declined.csv`, which the owner approved
on 2026-12-02 as `proposals/kpi-waiting-links/expected-changes.csv` in the project's files.

* W-1 the three tables give each of B35's 90 waiting links exactly one decision: 80 re-points, 4 declined, and
  the rest left waiting.
* W-2 each re-point's new process carries, in the core at b047fd9, the name the link waits for, but for the 2 links
  the owner sent to Manage Legal and Regulatory Proceedings; a held row's process is not in that core yet; a declined
  row's process is in neither core.
* W-3 on the earlier Core with the target fixture from b047fd9 the step re-points 80,
  declines 4 and leaves 6 waiting, and the links and notes that change are exactly the tables' rows; each changed
  row of the links table gives the reason for its new process; a note still waiting names the measure's current
  process, not a stand-in it has left; a secondary link that lands on the primary's process folds into it.
* W-4 after the step, B35's own K-5 rule holds: each measure is a measure of one process of the core, each informs
  link points at one, and each remaining waiting note has its pending row; no informs link repeats the measure's own
  process; no waiting note names a process the core holds; the release gate lists only the held rows.
* W-5 the notes the step writes pass B35's text rule, and each declined measure says its link is intended.
* W-6 broken cases fail: a waiting link with no decision, a link in two tables, a table whose current process is not
  B35's, and a re-point to a process the core lacks (which stays waiting).
* W-7 before the B36 and B37 processes arrive, the earlier Core leaves their links waiting. Applying the step twice
  to the landing Core keeps the same links.
* W-8 `build()` brings the pending rows, the links table, the two link queries' answers, the manifest and the change
  log up to date.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import RDFS, DCTERMS, OWL, RDF, SH, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return sys.modules[name]


b51 = _load("b51_build_candidate", HERE / "build_candidate.py")
b35 = b51.b35
t35 = _load("b35_tests_for_b51", HERE.parent / "B35-kpi-module" / "test_b35_kpi_module.py")
fixture_maker = _load("b51_make_fixture", HERE / "make_fixture.py")

FIXTURE = HERE / "fixtures" / "core-targets-b047fd9.ttl"
DS = b35.DS
OWNER_738 = {"DSBP-M-000128", "DSBP-M-000129"}


def read(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def rows_of(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def historical_file(commit, path):
    try:
        return subprocess.check_output(["git", "--no-replace-objects", "show", f"{commit}:{path}"], cwd=REPO, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip(f"Local Git history does not include {commit}:{path}")


@pytest.fixture(scope="module")
def historical_links():
    source = "ds_business_process/batches/B35-kpi-module/inputs/measure-process-links.csv"
    return historical_file("e5ecd7863e987edfbcbf689b81252d8f7355327b", source).decode("utf-8")


def restrict_eia_819_to_current_core(patch):
    original_adoptions = b35.adopted_measures
    original_read = b35.read

    def historical_inputs(name):
        rows = original_read(name)
        if name == "populations.csv":
            return [row for row in rows if row["measure"] not in b51.EIA_GRAINS]
        return rows

    patch.setattr(b35, "adopted_measures",
                  lambda: [row for row in original_adoptions() if row["key"] not in b51.EIA_GRAINS])
    patch.setattr(b35, "read", historical_inputs)


@pytest.fixture(scope="module")
def candidate35(core35, historical_links):
    with pytest.MonkeyPatch.context() as patch:
        restrict_eia_819_to_current_core(patch)
        read = b35.read
        patch.setattr(b35, "read",
                      lambda name: rows_of(historical_links) if name == "measure-process-links.csv" else read(name))
        return b35.build_with_graph(core35)


@pytest.fixture(scope="module")
def outputs35(candidate35):
    return candidate35[0]


@pytest.fixture(scope="module")
def module35(candidate35):
    return candidate35[1]


@pytest.fixture(scope="module")
def pending35(outputs35):
    return rows_of(outputs35["pending"])


@pytest.fixture(scope="module")
def links35(outputs35):
    return rows_of(outputs35["links"])


@pytest.fixture(scope="module")
def core35():
    raw = historical_file("125a27306c10330dc1fed7bb6016eab5a16acfc8", fixture_maker.CORE)
    before_targets = rdflib.Graph().parse(data=raw, format="turtle")
    # B35's evidence reuses later Core bibliography. Carry only those source records into the earlier topology.
    landing_raw = historical_file(fixture_maker.COMMIT, fixture_maker.CORE)
    landing_core = rdflib.Graph().parse(data=landing_raw, format="turtle")
    for source in landing_core.subjects(RDF.type, DCTERMS.BibliographicResource):
        if (source, RDF.type, DCTERMS.BibliographicResource) not in before_targets:
            for triple in landing_core.triples((source, None, None)):
                before_targets.add(triple)
    return before_targets


@pytest.fixture(scope="module")
def targets():
    return rdflib.Graph().parse(FIXTURE, format="turtle")


@pytest.fixture(scope="module")
def landing(core35, targets):
    g = rdflib.Graph()
    for t in core35:
        g.add(t)
    for t in targets:
        g.add(t)
    return g


@pytest.fixture(scope="module")
def applied(module35, pending35, links35, landing):
    return b51.apply(module35, pending35, links35, landing)


def label(core: rdflib.Graph, notation: str) -> str | None:
    v = core.value(b35.p_iri(notation), SKOS.prefLabel)
    return None if v is None else str(v)


def link_triples(g: rdflib.Graph) -> set:
    return {t for p in (DS.isMeasureOf, DS.informsProcess) for t in g.triples((None, p, None))}


# W-1 ------------------------------------------------------------------------------------------------------------------

def test_w1_each_waiting_link_has_one_decision(pending35):
    table = b51.decisions()
    assert set(table) == {b51.key(r) for r in pending35}
    kinds = [k for k, _ in table.values()]
    assert (kinds.count("repoint"), kinds.count("held"), kinds.count("declined")) == (80, 6, 4)
    assert len(pending35) == 90


# W-2 ------------------------------------------------------------------------------------------------------------------

def test_w2_new_processes_carry_the_names_waited_for(targets, landing):
    for r in read("repoints.csv"):
        name = label(targets, r["new_process"])
        assert name is not None, f"{r['new_process']} is not in the core at b047fd9"
        if r["measure"] in OWNER_738:
            assert (r["new_process"], name) == ("DSBP-P-000738", "Manage Legal and Regulatory Proceedings")
            assert r["basis"] == "owner"
        else:
            assert name.casefold() == r["gap_process"].casefold(), r
            assert r["basis"] == "exact name"
    for r in read("held.csv"):
        assert label(targets, r["new_process"]) is None, f"{r['new_process']} is merged: re-point it"
    names = {str(o).casefold() for o in landing.objects(None, SKOS.prefLabel)}
    for r in read("declined.csv"):
        assert r["gap_process"].casefold() not in names


def test_w2_fixture_is_the_core_at_b047fd9(targets):
    try:
        text = subprocess.check_output(["git", "--no-replace-objects", "show", f"{fixture_maker.COMMIT}:{fixture_maker.CORE}"], cwd=REPO,
                                       stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("commit b047fd9 is not in this clone")
    core = rdflib.Graph().parse(data=text, format="turtle")
    fresh = fixture_maker.build(core, fixture_maker.targets())
    assert isomorphic(fresh, targets)


# W-3 ------------------------------------------------------------------------------------------------------------------

def test_w3_counts_on_the_landing_core(applied):
    _, remaining, _, report = applied
    outcomes = [r["outcome"] for r in report]
    assert (outcomes.count("re-pointed"), outcomes.count("declined"), outcomes.count("waiting")) == (80, 4, 6)
    assert {b51.key(r) for r in remaining} == {b51.key(r) for r in read("held.csv")}


def test_w3_changed_links_are_the_tables_rows(module35, applied):
    new = applied[0]
    removed = link_triples(module35) - link_triples(new)
    added = link_triples(new) - link_triples(module35)
    rep = read("repoints.csv")
    assert removed == {(b35.m_iri(r["measure"]), b51.prop(r["link"]), b35.p_iri(r["current_process"]))
                       for r in rep if r["current_process"]}
    assert added == {(b35.m_iri(r["measure"]), b51.prop(r["link"]), b35.p_iri(r["new_process"])) for r in rep}
    # The notes that change are exactly the decided rows' waiting notes and the declined rows' new notes.
    decided = [r for r in read("repoints.csv") + read("declined.csv")]
    want_removed = {(b35.m_iri(r["measure"]), str(b51.waiting_note(module35, b35.m_iri(r["measure"]), r["gap_process"])))
                    for r in decided}
    want_added = {(b35.m_iri(r["measure"]), str(b51.intended_note(r))) for r in read("declined.csv")}
    notes = lambda g: {(s, str(o)) for s, o in g.subject_objects(SKOS.editorialNote)}
    assert notes(module35) - notes(new) == want_removed
    assert notes(new) - notes(module35) == want_added
    # Nothing but the links and their notes changes.
    others = lambda g: {t for t in g if t[1] not in (DS.isMeasureOf, DS.informsProcess, SKOS.editorialNote)}
    assert isomorphic(rdflib.Graph().__iadd__(others(module35)), rdflib.Graph().__iadd__(others(new)))


# W-4 ------------------------------------------------------------------------------------------------------------------

def test_w4_b35_rule_k5_holds(applied, landing):
    new, remaining, _, _ = applied
    assert t35.k5(new, landing, remaining) == []


def test_w4_no_informs_link_repeats_the_primary(applied):
    new = applied[0]
    assert [(m, p) for m, p in new.subject_objects(DS.isMeasureOf) if (m, DS.informsProcess, p) in new] == []


def test_w4_no_waiting_note_names_a_process_the_core_holds(applied, landing):
    new = applied[0]
    names = {str(o) for o in landing.objects(None, SKOS.prefLabel)}
    for m, n in new.subject_objects(SKOS.editorialNote):
        if str(n).startswith("Waiting link"):
            assert not any(f'"{x}"' in str(n) for x in names), str(n)


def test_w4_release_gate_lists_only_the_held_rows(applied):
    remaining = applied[1]
    blocked = t35.release_blocked(remaining)
    assert len(blocked) == 6
    assert {r["gap_process"] for r in remaining} == {r["gap_process"] for r in read("held.csv")}


# W-5 ------------------------------------------------------------------------------------------------------------------

def test_w5_new_notes_pass_the_text_rule_and_declined_say_intended(module35, applied):
    new = applied[0]
    added = {(s, str(o)) for s, o in new.subject_objects(SKOS.editorialNote)} - {
        (s, str(o)) for s, o in module35.subject_objects(SKOS.editorialNote)}
    assert len(added) == 4
    for _, text in added:
        assert b35.text_problems(text) == [], text
        assert text.startswith("Intended link")
    for r in read("declined.csv"):
        notes = [str(n) for n in new.objects(b35.m_iri(r["measure"]), SKOS.editorialNote)]
        assert any(f'"{r["gap_process"]}"' in n and n.startswith("Intended link") for n in notes)
        assert (b35.m_iri(r["measure"]), b51.prop(r["link"]), b35.p_iri(r["current_process"])) in new


# W-6 ------------------------------------------------------------------------------------------------------------------

def test_w6_a_waiting_link_with_no_decision_fails(module35, pending35, links35, landing):
    extra = dict(pending35[0], gap_process="Some Process Nobody Decided")
    with pytest.raises(ValueError, match="no decision"):
        b51.apply(module35, pending35 + [extra], links35, landing)


def test_w6_a_link_in_two_tables_fails(monkeypatch):
    real = b51.read
    dup = real("held.csv")[0]
    monkeypatch.setattr(b51, "read", lambda n: real(n) + ([dict(dup, reason="x")] if n == "declined.csv" else []))
    with pytest.raises(ValueError, match="is in held and declined"):
        b51.decisions()


def test_w6_a_wrong_current_process_fails(monkeypatch, module35, pending35, links35, landing):
    real = b51.read
    def broken(n):
        rows = real(n)
        if n == "repoints.csv":
            rows[0] = dict(rows[0], current_process="DSBP-P-000001")
        return rows
    monkeypatch.setattr(b51, "read", broken)
    with pytest.raises(ValueError, match="current process"):
        b51.apply(module35, pending35, links35, landing)


def test_w6_a_repoint_to_a_process_the_core_lacks_stays_waiting(module35, pending35, links35, landing):
    lacking = rdflib.Graph()
    gone = b35.p_iri("DSBP-P-000733")
    for t in landing:
        if t[0] != gone:
            lacking.add(t)
    _, remaining, _, report = b51.apply(module35, pending35, links35, lacking)
    waits = {r["gap_process"] for r in remaining}
    assert "Operate Refinery Process Units" in waits
    assert sum(r["outcome"] == "waiting" for r in report) == 6 + 9


# W-7 ------------------------------------------------------------------------------------------------------------------

def test_w7_before_targets_arrive_repoints_stay_pending(module35, pending35, links35, core35):
    _, _, _, report = b51.apply(module35, pending35, links35, core35)
    procs = {str(p).rsplit("/", 1)[-1] for p in core35.subjects(DS.taxonomyLevel, None)}
    expect = {b51.key(r) for r in read("repoints.csv") if r["new_process"] in procs}
    got = {(r["measure"], r["link"], r["gap_process"]) for r in report if r["outcome"] == "re-pointed"}
    assert got == expect == set()
    assert sum(row["outcome"] == "waiting" for row in report) == 86


def test_w7_applying_twice_changes_nothing_more(applied, landing):
    new, remaining, links, _ = applied
    again, remaining2, links2, report2 = b51.apply(new, remaining, links, landing)
    assert isomorphic(again, new)
    assert remaining2 == remaining and links2 == links
    assert {r["outcome"] for r in report2} == {"waiting", "already re-pointed", "declined"}


# W-8 ------------------------------------------------------------------------------------------------------------------

def test_w8_build_updates_every_output(outputs35, landing, module35):
    out = b51.build(outputs35, landing, module35)
    assert {b51.key(r) for r in rows_of(out["pending"])} == {b51.key(r) for r in read("held.csv")}
    links = rows_of(out["links"])
    assert len(links) == len(rows_of(outputs35["links"]))
    assert sum(x["match"] == "gap" for x in links) == 6
    assert {x["notation"] for x in links if x["match"] == "gap"} == {r["measure"] for r in read("held.csv")}
    assert [r["notation"] for r in rows_of(out["answer:q33c-waiting-links"])] == sorted(
        {r["measure"] for r in read("held.csv")})
    q33b = {(r["notation"], r["process"]) for r in rows_of(out["answer:q33b-measure-of-process"])}
    for r in read("repoints.csv"):
        if r["link"] == "isMeasureOf":
            assert (r["measure"], str(b35.p_iri(r["new_process"]))) in q33b
    m = json.loads(out["manifest"])
    assert m["measures"]["waiting_links"] == 6 and m["measures"]["measures_waiting"] == 6
    assert b51.DECISION in m["decisions"]
    assert b51.DECISION in out["changelog"] and "80 approved links" in out["changelog"]


def test_w8_build_answers_come_from_the_links_table_not_the_module(outputs35, landing, module35):
    out = b51.build(outputs35, landing, module35)
    from_links = sorted((x["notation"], str(b35.p_iri(x["process"])))
                        for x in rows_of(out["links"]) if x["link"] == "isMeasureOf")
    assert [tuple(r.values()) for r in rows_of(out["answer:q33b-measure-of-process"])] == from_links


def test_w3_a_note_still_waiting_names_the_current_primary(module35, pending35, links35, landing):
    """With Audit Process Safety Compliance (000728) missing, M-000085's primary moves from 000678 to 000716, and the
    note that still waits for 000728 must name 000716, not the stand-in it left."""
    lacking = rdflib.Graph()
    gone = b35.p_iri("DSBP-P-000728")
    for t in landing:
        if t[0] != gone:
            lacking.add(t)
    new, remaining, _, _ = b51.apply(module35, pending35, links35, lacking)
    m = b35.m_iri("DSBP-M-000085")
    assert (m, DS.isMeasureOf, b35.p_iri("DSBP-P-000716")) in new
    waiting = [str(n) for n in new.objects(m, SKOS.editorialNote) if str(n).startswith("Waiting link")]
    assert len(waiting) == 1 and '"Audit Process Safety Compliance"' in waiting[0]
    assert "DSBP-P-000716" in waiting[0] and "DSBP-P-000678" not in waiting[0], waiting[0]
    assert b35.text_problems(waiting[0]) == []
    assert t35.k5(new, lacking, remaining) == []


def test_w3_changed_rows_give_the_reason_for_the_new_process(outputs35, landing, module35):
    out = b51.build(outputs35, landing, module35)
    before = {(x["notation"], x["link"], x["waits_for"]): x for x in rows_of(outputs35["links"]) if x["match"] == "gap"}
    after = rows_of(out["links"])
    for r in read("repoints.csv"):
        row = next(x for x in after if (x["notation"], x["link"], x["process"]) == (r["measure"], r["link"],
                                                                                   r["new_process"]))
        assert row["reason"] == b51.repoint_reason(r), row
        assert row["reason"] != before[b51.key(r)]["reason"]
    for r in read("declined.csv"):
        row = next(x for x in after if (x["notation"], x["link"], x["process"]) == (r["measure"], r["link"],
                                                                                   r["current_process"])
                   and x["match"] == "parent-rollup")
        assert row["reason"] == b51.declined_reason(r), row


def test_w3_a_secondary_link_on_the_new_primary_folds(module35, pending35, links35, landing):
    """M-000003's primary waits for Operate Refinery Process Units (000733). Give it a secondary link to 000733 too:
    after the step the secondary link and its links row are gone, and the primary stays."""
    m = b35.m_iri("DSBP-M-000003")
    target = b35.p_iri("DSBP-P-000733")
    broken = rdflib.Graph()
    for t in module35:
        broken.add(t)
    broken.add((m, DS.informsProcess, target))
    extra = {"notation": "DSBP-M-000003", "measure_key": "crude-unit-utilization", "link": "informsProcess",
             "process": "DSBP-P-000733", "match": "exact", "reason": "test", "waits_for": ""}
    new, _, links, _ = b51.apply(broken, pending35, links35 + [extra], landing)
    assert (m, DS.isMeasureOf, target) in new
    assert (m, DS.informsProcess, target) not in new
    assert extra not in links and not [x for x in links if (x["notation"], x["link"], x["process"]) == (
        "DSBP-M-000003", "informsProcess", "DSBP-P-000733")]


def test_w5_no_count_stands_before_the_word_held_in_this_batchs_files():
    """The consistency graph reads a count before "held" as a count of held questions (dsbp_graph.CQ_HELD), so this
    batch's own files never put one there (round 1 of the review)."""
    pattern = __import__("re").compile(r"\b\d+ (?:are )?held\b")
    found = [f"{p.name}: {m.group(0)!r}" for p in sorted(HERE.rglob("*")) if p.is_file() and p.suffix in {
        ".md", ".py", ".csv", ".ttl"} for m in pattern.finditer(p.read_text(encoding="utf-8"))]
    assert found == []


@pytest.mark.parametrize("values, typed, expected", [
    ([], True, None),
    (["Rolling by facility"], True, None),
    ([""], True, SH.PatternConstraintComponent),
    (["   "], True, SH.PatternConstraintComponent),
    (["One", "Two"], True, SH.MaxCountConstraintComponent),
    ([1], True, SH.DatatypeConstraintComponent),
    ([rdflib.Literal("Daily", lang="en")], True, SH.DatatypeConstraintComponent),
    (["Rolling by facility"], False, SH.ClassConstraintComponent),
])
def test_grain_accepts_only_one_nonblank_string_on_a_measure_definition(values, typed, expected):
    from pyshacl import validate

    shapes = rdflib.Graph().parse(DSBP_ROOT / "ontology/kpi/kpi-shapes.ttl")
    measure = b35.m_iri("DSBP-M-000110")
    data = rdflib.Graph().parse(DSBP_ROOT / "ontology/kpi/kpi.ttl")
    data += d.load(d.WORKING_CORE)
    data.remove((measure, DS.grain, None))
    if not typed:
        data.remove((measure, rdflib.RDF.type, DS.MeasureDefinition))
    for value in values:
        data.add((measure, DS.grain, rdflib.Literal(value)))
    conforms, report, _ = validate(data, shacl_graph=shapes, inference="none", focus_nodes=[measure])
    assert conforms is (expected is None)
    assert set(report.objects(None, SH.sourceConstraintComponent)) == ({expected} if expected else set())


def test_grain_alone_targets_an_untyped_subject():
    from pyshacl import validate

    shapes = rdflib.Graph().parse(DSBP_ROOT / "ontology/kpi/kpi-shapes.ttl")
    subject = URIRef("https://example.org/grain-only")
    data = rdflib.Graph()
    data.add((subject, DS.grain, rdflib.Literal("Daily")))
    measure_shape = URIRef("https://w3id.org/ds-bp/ontology/modules/kpi/shapes/Measure")
    _, report, _ = validate(data, shacl_graph=shapes, inference="none", focus_nodes=[subject])
    assert any((result, SH.focusNode, subject) in report and (result, SH.sourceShape, measure_shape) in report
               for result in report.subjects(SH.sourceConstraintComponent, SH.ClassConstraintComponent))


@pytest.mark.parametrize("field, value", [
    ("url", "https://example.org/different-regulation"),
    ("verdict", "unverified"),
    ("access_date", "unknown"),
    ("version", ""),
    ("id", "B51-G2"),
])
def test_grain_evidence_refuses_unverified_or_mismatched_passages(tmp_path, field, value):
    source = HERE / "grain-quotes.csv"
    rows = rows_of(source.read_text(encoding="utf-8"))
    rows[0][field] = value
    path = tmp_path / source.name
    path.write_text(b35.dict_csv(list(rows[0]), rows), encoding="utf-8")
    with pytest.raises(ValueError, match="Benzene grain needs|expected a dated, verified passage"):
        b51.verify_grain_evidence(path)


@pytest.mark.parametrize(("evidence_id", "field", "value", "cell"), [
    ("B35-EIA819l", "passage", "Unrelated workbook cell.", "A11"),
    ("B35-EIA819o", "read_method", "opened XLSX, Parts3-4 E15", "I15"),
    ("B35-EIA819s", "passage", "Denatured fuel ethanol | 221", "A27 and C27"),
])
def test_eia_grain_requires_its_verified_workbook_cell(evidence_id, field, value, cell):
    graph = rdflib.Graph().parse(DSBP_ROOT / "ontology/kpi/kpi.ttl")
    adopted = b35.adopted_measures()
    ids = b35.measure_ids()
    quotes = b35.read_quotes()
    quotes[evidence_id] = dict(quotes[evidence_id], **{field: value})
    with pytest.raises(ValueError, match=f"requires verified EIA-819 workbook cell {cell}"):
        b51.add_eia_grains(graph, adopted, ids, quotes)


def test_eia_queries_replay_and_preserve_product_code_scope():
    graph = rdflib.Graph().parse(DSBP_ROOT / "ontology/kpi/kpi.ttl")
    graph.parse(DSBP_ROOT / "ontology/core/core.ttl")
    regression = DSBP_ROOT / "regression"
    for stem in ("q77-fuel-ethanol-measures", "q79-fuel-ethanol-shipments"):
        query = (regression / "queries" / f"{stem}.rq").read_text(encoding="utf-8")
        expected = (regression / "answers" / f"{stem}.csv").read_text(encoding="utf-8")
        header, actual = d.answer_rows(graph, query)
        assert rows_of(b35.csv_text(header, actual)) == rows_of(expected)
    production = b35.m_iri("DSBP-M-000173")
    scope = " ".join(map(str, graph.objects(production, SKOS.scopeNote)))
    for code in ("195", "221", "197", "190"):
        assert f"code {code}" in scope
    assert "Exclude receipts, denatured fuel ethanol code 190" in scope
    shipment = b35.m_iri("DSBP-M-000175")
    shipment_scope = " ".join(map(str, graph.objects(shipment, SKOS.scopeNote)))
    for code in ("195", "221", "197", "190"):
        assert f"code {code}" in shipment_scope
    assert "Code 190 includes the denaturant" in shipment_scope
    capacity = b35.m_iri("DSBP-M-000174")
    assert any("attributable solely to fuel ethanol" in str(note)
               for note in graph.objects(capacity, SKOS.scopeNote))
    assert "does not measure unique network throughput" in shipment_scope
    assert "50 U.S. States, District of Columbia and U.S. Territories" in shipment_scope
    assert "another departure of that product" in shipment_scope
    graph.set((shipment, DS.isMeasureOf, b35.p_iri("DSBP-P-000865")))
    query = (regression / "queries/q79-fuel-ethanol-shipments.rq").read_text(encoding="utf-8")
    _, wrong = d.answer_rows(graph, query)
    assert wrong and wrong[0][1] == str(b35.p_iri("DSBP-P-000865"))
    graph.set((shipment, DS.isMeasureOf, b35.p_iri("DSBP-P-000890")))
    population = graph.value(shipment, DS.measurePopulation, any=False)
    source = (population, DCTERMS.source, b51.EIA_INSTRUCTIONS)
    graph.remove(source)
    assert not d.answer_rows(graph, query)[1]
    graph.add(source)
    retired = rdflib.Literal("1", datatype=XSD.boolean, normalize=False)
    graph.set((b35.p_iri("DSBP-P-000890"), OWL.deprecated, retired))
    assert not d.answer_rows(graph, query)[1]
    graph.set((b35.p_iri("DSBP-P-000865"), OWL.deprecated, rdflib.Literal(True)))
    production_query = (regression / "queries/q77-fuel-ethanol-measures.rq").read_text(encoding="utf-8")
    assert not d.answer_rows(graph, production_query)[1]


# B178 updates these working files after the waiting-link decisions are applied.
B51_REPLAY_INPUT_HASHES = {
    "changelog": "d491b86758e51dea31614db21216320c086ac8669d4ada722c1bf9c6d27637ba",
    "module": "b657281c3522883c417f55a93d6a27d9f60ac028b3db484093134fc29331496b",
    "manifest": "ce4051606645f7b4dc6afd96ddf9127d262ae409f0b315ccdc81b5b218e299b7",
    "map": "97d13c67216ad4c8b2f67aecc81218cf6e511e0259ca7eb7bda21b87e4758814",
    "approved": "90f07fb50cc4005163d87f46190f0c138c6ba579861734143cdfe42d6cc1cc9c",
    "answer:q13c-measure-natures": "471b6c31c8c249e3ba88dff2cdada824a5fc6e1afd8d55af21181c0ec7e95bf7",
    "answer:q28-measure-population": "b1e194f4e43e36223951f8a83fb99583139a9c2359ef2caaec5fc7e6034d8255",
    "answer:q33b-measure-of-process": "5f0654d8142cce85918e475ee22c8d9c2f440b54e8e21ea6f0b18304ff44ab8d",
    "answer:q34b-measure-components": "e42527aeab3263150773db689d99a71e5ea94324d284485ecfd360ce02a064a9",
}


def test_working_core_closes_every_approved_decision(tmp_path):
    from collections import Counter
    from rdflib import Literal

    current_core = d.load(d.WORKING_CORE)
    precursor, module = b35.build_with_graph(current_core)
    output = b51.build(precursor, current_core, module)
    report = rows_of(output["report"])
    assert len(report) == 90 and set(map(b51.key, report)) == set(b51.decisions())
    assert Counter(row["outcome"] for row in report) == {"re-pointed": 85, "already re-pointed": 1, "declined": 4}
    for key, target in b35.OUT.items():
        rebuilt = output[key].encode("utf-8")
        if key in B51_REPLAY_INPUT_HASHES:
            assert hashlib.sha256(rebuilt).hexdigest() == B51_REPLAY_INPUT_HASHES[key], key
        else:
            assert target.read_bytes() == rebuilt, key
    assert (HERE / "link-results.csv").read_bytes() == output["report"].encode("utf-8")
    expected_grain = "92daa41fc2540300029fe54193dfc31235579e47ddcbbbbd46c45a54342be249"
    assert hashlib.sha256(output["answer:q29-grain"].encode("utf-8")).hexdigest() == expected_grain
    for name in b51.EIA_QUERIES.values():
        assert b51.GRAIN_ANSWER.with_name(f"{name}.csv").read_text(encoding="utf-8") == output[f"answer:{name}"]
    assert "grain-quotes.csv stays outside the package" in json.loads(output["manifest"])["quotations"]
    graph = rdflib.Graph().parse(data=output["module"], format="turtle")
    assert set(graph.objects(DS.classificationValue, RDFS.range)) == {SKOS.Concept}
    values = set(graph.objects(None, DS.classificationValue))
    assert values
    assert all((value, RDF.type, SKOS.Concept) in graph
               and any((value, SKOS.inScheme, scheme) in graph
                       for scheme in (DS.MeasureNature, DS.MeasureRole)) for value in values)
    assert not rows_of(output["pending"])
    assert t35.k5(graph, current_core, []) == []
    query_name = "q33c-waiting-links"
    query, answers = tmp_path / "queries", tmp_path / "answers"
    query.mkdir()
    answers.mkdir()
    (query / f"{query_name}.rq").write_text(output[f"query:{query_name}"])
    (answers / f"{query_name}.csv").write_text(output[f"answer:{query_name}"])
    assert not d.competency_questions(graph, query, answers, only=[query_name])
    graph.add((b35.m_iri("DSBP-M-000062"), SKOS.editorialNote, Literal("Waiting link: changed test fixture")))
    assert any("returns 1 rows" in finding for finding in d.competency_questions(graph, query, answers, only=[query_name]))


def test_missing_waiting_row_needs_a_live_approved_successor():
    current_core = d.load(d.WORKING_CORE)
    before = b35.build(current_core)
    graph = rdflib.Graph().parse(data=before["module"], format="turtle")
    graph.set((b35.m_iri("DSBP-M-000062"), DS.isMeasureOf, b35.p_iri("DSBP-P-000374")))
    with pytest.raises(ValueError, match="a decision row is absent without its approved process link"):
        b51.apply(graph, rows_of(before["pending"]), rows_of(before["links"]), current_core)


def test_a_pending_decision_requires_a_unique_ledger_row_and_matching_measure_key(
    module35, pending35, links35, landing
):
    gap = next(row for row in links35 if row["match"] == "gap")
    with pytest.raises(ValueError, match="duplicate waiting link"):
        b51.apply(module35, pending35, links35 + [gap], landing)
    altered = [{**row, "measure_key": "wrong"} if row is gap else row for row in links35]
    with pytest.raises(ValueError, match="measure keys disagree"):
        b51.apply(module35, pending35, altered, landing)
    with pytest.raises(ValueError, match="Unrecognized KPI process link"):
        b51.apply(module35, pending35, links35 + [{**gap, "link": "informProcess"}], landing)


def test_a_declined_decision_requires_its_retained_link_and_missing_target(module35, pending35, links35, landing):
    row = read("declined.csv")[0]
    graph = rdflib.Graph() + module35
    graph.remove((b35.m_iri(row["measure"]), b51.prop(row["link"]), b35.p_iri(row["current_process"])))
    with pytest.raises(ValueError, match="keep its live process link"):
        b51.apply(graph, pending35, links35, landing)
    core = rdflib.Graph() + landing
    candidate = b35.p_iri("DSBP-P-999999")
    core.add((candidate, DS.taxonomyLevel, rdflib.Literal(3)))
    core.add((candidate, SKOS.prefLabel, rdflib.Literal(row["gap_process"], lang="en")))
    with pytest.raises(ValueError, match="now has a process with the awaited label"):
        b51.apply(module35, pending35, links35, core)


def test_an_owner_selected_target_must_keep_its_approved_label(module35, pending35, links35, landing):
    altered = rdflib.Graph() + landing
    altered.set((b35.p_iri("DSBP-P-000738"), SKOS.prefLabel, rdflib.Literal("Unrelated work", lang="en")))
    with pytest.raises(ValueError, match="not the approved label"):
        b51.apply(module35, pending35, links35, altered)


def test_already_applied_decisions_require_correct_label_match_and_no_stand_in(applied, landing):
    module, pending, links, _ = applied
    decision = read("repoints.csv")[0]
    target = b35.p_iri(decision["new_process"])
    altered = rdflib.Graph() + landing
    altered.set((target, SKOS.prefLabel, rdflib.Literal("Wrong label", lang="en")))
    with pytest.raises(ValueError, match="not the approved label"):
        b51.apply(module, pending, links, altered)
    bad_match = [{**row, "match": "parent-rollup"} if (
        row["notation"], row["link"], row["process"]
    ) == (decision["measure"], decision["link"], decision["new_process"]) else row for row in links]
    with pytest.raises(ValueError, match="absent without its approved process link"):
        b51.apply(module, pending, bad_match, landing)
    stale = rdflib.Graph() + module
    stale.add((b35.m_iri(decision["measure"]), DS.informsProcess, b35.p_iri(decision["current_process"])))
    with pytest.raises(ValueError, match="still has its stand-in link"):
        b51.apply(stale, pending, links, landing)


def test_historical_process_answers_match_the_historical_measure_links(core35, historical_links, monkeypatch):
    restrict_eia_819_to_current_core(monkeypatch)
    read = b35.read

    def alternative_research(name):
        if name != "measure-process-links.csv":
            return read(name)
        rows = rows_of(historical_links)
        for row in rows:
            if row["measure_key"] == "minimum-operating-inventory":
                row["primary"] = "yes" if row["process_notation"] == "DSBP-P-000116" else "no"
        return rows

    monkeypatch.setattr(b35, "read", alternative_research)
    outputs35 = b35.build(core35)
    manifest = json.loads(outputs35["manifest"])
    assert b35.FUEL_ETHANOL_DECISION not in manifest["decisions"]
    assert b35.FUEL_ETHANOL_SHIPMENT_DECISION not in manifest["decisions"]
    assert "fuel ethanol" not in outputs35["changelog"]
    module35 = rdflib.Graph().parse(data=outputs35["module"], format="turtle")
    actual = {(str(module35.value(m, SKOS.notation)), str(p))
              for m, p in module35.subject_objects(DS.isMeasureOf)}
    answers = {(row["notation"], row["process"]) for row in rows_of(outputs35["answer:q33b-measure-of-process"])}
    assert actual == answers
    assert ("DSBP-M-000166", str(b35.p_iri("DSBP-P-000116"))) in answers


def test_a_repointed_secondary_can_fold_and_replay_as_the_primary(module35, pending35, links35, landing):
    decision = read("repoints.csv")[0]
    measure = b35.m_iri(decision["measure"])
    target = b35.p_iri(decision["new_process"])
    before = rdflib.Graph() + module35
    before.set((measure, DS.isMeasureOf, target))
    ledger = [{**row, "process": decision["new_process"]} if row["notation"] == decision["measure"]
              and row["link"] == "isMeasureOf" else row for row in links35]
    new, pending, links, report = b51.apply(before, pending35, ledger, landing)
    row = next(row for row in report if b51.key(row) == b51.key(decision))
    assert row["outcome"] == "folded into primary"
    assert (measure, DS.isMeasureOf, target) in new
    assert (measure, DS.informsProcess, target) not in new
    assert "Secondary links folded into their measure's primary link: 1." in b51.changelog_entry(report)
    again, pending2, links2, replay = b51.apply(new, pending, links, landing)
    assert isomorphic(new, again)
    assert pending == pending2 and links == links2
    assert next(row for row in replay if b51.key(row) == b51.key(decision)) == row



def test_b51_cli_keeps_b35_component_order_across_processes(tmp_path):
    import os

    paths = []
    for seed in ("1", "997"):
        dest = tmp_path / seed
        subprocess.run(
            [sys.executable, str(HERE / "build_candidate.py"), "--core", str(d.WORKING_CORE), "--out-dir", str(dest)],
            check=True,
            cwd=REPO,
            env={**os.environ, "PYTHONHASHSEED": seed},
        )
        paths.append(dest)
    for artifact in ("ontology/kpi/kpi.ttl", "ontology/kpi/manifest.json",
                     "batches/B51-kpi-waiting-links/link-results.csv"):
        assert (paths[0] / artifact).read_bytes() == (paths[1] / artifact).read_bytes()
    text = (paths[0] / "ontology/kpi/kpi.ttl").read_text(encoding="utf-8")
    ratio = text.split("m:DSBP-M-000006 a ", 1)[1].split("\nm:DSBP-M-000007 a ", 1)[0]
    assert ratio.index("component-role/numerator") < ratio.index("component-role/denominator")


def test_kpi_projection_ranges_infer_the_types_of_untyped_records(monkeypatch):
    from owlrl import DeductiveClosure, RDFS_Semantics
    from rdflib import BNode
    from rdflib.namespace import OWL

    monkeypatch.syspath_prepend(str(REPO / "skills/ontology-to-lpg/scripts"))
    import check_projection_rules as rules

    module = rdflib.Graph().parse(b35.OUT["module"])
    core = d.load(d.WORKING_CORE)
    party = rdflib.Graph().parse(d.WORKING_CORE.parents[1] / "party/party.ttl")
    records = module + core + party
    expected = {
        DS.hasClassification: DS.MeasureClassification,
        DS.hasComponent: DS.MeasureComponent,
        DS.publicFormula: DS.PublicFormula,
        DS.measurePopulation: DS.MeasurePopulation,
    }
    definitions = rdflib.Graph()
    fixture = rdflib.Graph()
    instances = {}
    for property_iri, record_type in expected.items():
        assert set(module.objects(property_iri, RDFS.range)) == {record_type}
        assert (record_type, RDF.type, OWL.Class) in module
        for triple in module.triples((record_type, None, None)):
            definitions.add(triple)
        measure, record = next(module.subject_objects(property_iri))
        assert isinstance(record, BNode)
        assert not list(module.objects(record, RDF.type))
        fixture.add((measure, property_iri, record))
        fixture.add((property_iri, RDFS.range, record_type))
        instances[record] = record_type
    assert not d.evidence(rdflib.Graph(), definitions, [], records=records)
    assert len(instances) == len(expected)
    DeductiveClosure(RDFS_Semantics).expand(fixture)
    assert all((record, RDF.type, record_type) in fixture for record, record_type in instances.items())

    config = rules.Config(json.loads((d.WORKING_CORE.parents[2] / "projection/reference-profile.json").read_bytes()))
    assert not rules.check_rule_1(module, config, sorted(expected))
    for property_iri, record_type in expected.items():
        module.remove((property_iri, RDFS.range, record_type))
    assert len(rules.check_rule_1(module, config, sorted(expected))) == len(expected)


def test_approved_term_changes_update_graph_and_delivery_rows(tmp_path):
    from term_changes import apply

    ds = b51.DS
    graph, core = rdflib.Graph(), rdflib.Graph()
    measure = ds["measure/DSBP-M-000101"]
    primary, old, replacement = (ds[f"process/DSBP-P-000{number}"] for number in (101, 102, 103))
    for process in (primary, old, replacement):
        core.add((process, ds.taxonomyLevel, rdflib.Literal(2)))
        core.add((process, RDF.type, SKOS.Concept))
    graph.add((measure, RDF.type, ds.MeasureDefinition))
    graph.add((measure, SKOS.notation, rdflib.Literal("DSBP-M-000101")))
    graph.add((measure, SKOS.prefLabel, rdflib.Literal("Old name", lang="en")))
    graph.add((measure, SKOS.definition, rdflib.Literal("Original definition", lang="en")))
    publication = URIRef("https://example.com/public-measure-method")
    old_publication = URIRef("https://example.com/superseded-measure-method")
    graph.add((measure, DCTERMS.source, old_publication))
    graph.add((old_publication, RDF.type, DCTERMS.BibliographicResource))
    core.add((publication, RDF.type, DCTERMS.BibliographicResource))
    core.add((publication, DCTERMS.title, rdflib.Literal("Synthetic method fixture")))
    core.add((publication, DCTERMS.publisher, rdflib.Literal("Example publisher")))
    core.add((publication, DCTERMS.hasVersion, rdflib.Literal("Example edition 1")))
    core.add((publication, ds.accessDate, rdflib.Literal("2026-12-07")))
    graph.add((measure, SKOS.altLabel, rdflib.Literal("Preferred spelling", lang="en")))
    graph.add((measure, ds.isMeasureOf, primary))
    graph.add((measure, ds.informsProcess, old))
    row = {"notation": "DSBP-M-000101", "measure_key": "sample", "match": "exact", "reason": "Example",
           "waits_for": ""}
    links = [{**row, "link": "isMeasureOf", "process": "DSBP-P-000101"},
             {**row, "link": "informsProcess", "process": "DSBP-P-000102"}]
    path = tmp_path / "changes.json"
    register = tmp_path / "decision-register.md"
    register.write_text("| DSBP-DEC-1234 | Test decision |\n", encoding="utf-8")
    record = {"proposal": "a" * 64, "approval": "b" * 64,
              "decision": "TRAINING-1", "subject": str(measure), "changes": [
        {"predicate": str(SKOS.prefLabel), "remove": ['"Old name"@en'], "add": ['"Preferred spelling"@en']},
        {"predicate": str(SKOS.altLabel), "remove": ['"Preferred spelling"@en'], "add": ['"Old name"@en']},
        {"predicate": str(ds.informsProcess), "remove": [old.n3()], "add": [replacement.n3()]},
        {"predicate": str(SKOS.definition), "remove": ['"Original definition"@en'], "add": ['"Updated definition"@en']},
        {"predicate": str(DCTERMS.source), "remove": [old_publication.n3()], "add": [publication.n3()]},
    ], "definitionEvidence": {"source": str(publication), "locator": "Section 2.",
                               "superseded": [str(old_publication)]}}
    path.write_text(json.dumps([record]), encoding="utf-8")
    with pytest.raises(ValueError, match="requires a rehearsal"):
        apply(rdflib.Graph() + graph, links, core, ds, path, register=register)
    path.write_text(json.dumps([{**record, "decision": "DSBP-DEC-9999"}]), encoding="utf-8")
    with pytest.raises(ValueError, match="absent from the register"):
        apply(rdflib.Graph() + graph, links, core, ds, path, register=register)
    path.write_text(json.dumps([record]), encoding="utf-8")
    wrong = [{**link, "waits_for": "Another process"} for link in links]
    with pytest.raises(ValueError, match="Resolve the waiting link decision"):
        apply(rdflib.Graph() + graph, wrong, core, ds, path, register=register, rehearsal=True)
    duplicated = [*links, dict(links[-1])]
    with pytest.raises(ValueError, match="unique rows"):
        apply(rdflib.Graph() + graph, duplicated, core, ds, path, register=register, rehearsal=True)

    incomplete_source = rdflib.Graph() + core
    incomplete_source.remove((publication, DCTERMS.publisher, None))
    with pytest.raises(ValueError, match="lacks publisher"):
        apply(rdflib.Graph() + graph, links, incomplete_source, ds, path, register=register, rehearsal=True)

    party = rdflib.Graph()
    process_only = rdflib.Graph() + core
    for triple in core.triples((publication, None, None)):
        party.add(triple)
        process_only.remove(triple)
    party_path = tmp_path / "party.ttl"
    party.serialize(party_path, format="turtle")
    with pytest.raises(ValueError, match="one public bibliography owner"):
        apply(rdflib.Graph() + graph, links, core, ds, path, register=register, party_path=party_path, rehearsal=True)
    missing_evidence = {field: value for field, value in record.items() if field != "definitionEvidence"}
    path.write_text(json.dumps([missing_evidence]), encoding="utf-8")
    with pytest.raises(ValueError, match="citation edits must match"):
        apply(rdflib.Graph() + graph, links, process_only, ds, path, register=register, rehearsal=True)
    unverifiable = [
        ({**record, "definitionEvidence": {**record["definitionEvidence"], "superseded": []}}, "citation edits"),
        ({**record, "changes": [edit for edit in record["changes"] if edit["predicate"] != str(DCTERMS.source)]},
         "approved public citation"),
        ({**record, "changes": [edit for edit in record["changes"] if edit["predicate"] != str(SKOS.definition)]},
         "needs a revised definition"),
    ]
    for sources in ([str(publication)], [str(old_publication), str(old_publication)]):
        unverifiable.append(({**record, "definitionEvidence": {**record["definitionEvidence"], "superseded": sources}},
                             "Superseded definition sources"))
    for broken, message in unverifiable:
        path.write_text(json.dumps([broken]), encoding="utf-8")
        with pytest.raises(ValueError, match=message):
            apply(rdflib.Graph() + graph, links, process_only, ds, path, register=register,
                  party_path=party_path, rehearsal=True)

    path.write_text(json.dumps([record]), encoding="utf-8")
    result, decisions = apply(graph, links, process_only, ds, path, register=register,
                              party_path=party_path, rehearsal=True)
    assert (measure, SKOS.definition, rdflib.Literal("Updated definition", lang="en")) in graph
    assert (measure, DCTERMS.source, publication) in graph
    assert (measure, DCTERMS.source, old_publication) not in graph
    assert (old_publication, RDF.type, DCTERMS.BibliographicResource) in graph
    assert (publication, RDF.type, DCTERMS.BibliographicResource) not in graph
    assert decisions == ["TRAINING-1"]
    assert set(graph.objects(measure, SKOS.prefLabel)) == {rdflib.Literal("Preferred spelling", lang="en")}
    assert set(graph.objects(measure, SKOS.altLabel)) == {rdflib.Literal("Old name", lang="en")}
    assert set(graph.objects(measure, ds.informsProcess)) == {replacement}
    assert result == [links[0], {**row, "link": "informsProcess", "process": "DSBP-P-000103",
                                  "reason": "Approved measure term change (TRAINING-1)."}]
    with pytest.raises(ValueError, match="does not match the current measure"):
        apply(graph, result, process_only, ds, path, register=register, party_path=party_path, rehearsal=True)


def test_new_measure_extends_placement_dependencies_and_citation_answers(outputs35):
    from rdflib import Graph, Literal, URIRef
    from rdflib.namespace import DCTERMS

    output = dict(outputs35)
    for name in b51.CATALOGUE_ANSWERS:
        output[f"answer:{name}"] = b51.GRAIN_ANSWER.with_name(f"{name}.csv").read_text(encoding="utf-8")
    source = "https://example.org/new-measure-evidence"
    population = "https://example.org/measure-population"
    kpi = Graph()
    kpi.add((URIRef(source), DCTERMS.title, Literal("Definition evidence")))
    kpi.add((URIRef(population), DCTERMS.title, Literal("Population evidence")))
    notation = "DSBP-M-900001"
    iri = str(b35.m_iri(notation))
    measured = str(b35.p_iri("DSBP-P-000217"))
    usage = str(b35.p_iri("DSBP-P-000221"))
    b51.extend_measure_answers(output, [{"notation": notation, "measure": {
        "nature": str(b51.DS["measure-nature/operational"]),
        "roles": [{"role": str(b51.DS["measure-role/typical-kpi"])}],
        "direction": str(b51.DS["direction/higher-is-better"]),
        "measuredProcess": measured, "informedProcesses": [usage], "components": [],
        "includes": "The approved reporting population.", "excludes": "",
        "populationSource": population,
        "definitionEvidence": [{"source": source, "sourceOwner": "kpi"},
                               {"source": population, "sourceOwner": "kpi"}],
    }}], {"kpi": kpi})
    assert {(row["relation"], row["process"])
            for row in rows_of(output["answer:q37a-typical-kpi-placement"]) if row["measure"] == iri} == {
        (str(b51.DS.isMeasureOf), measured), (str(b51.DS.informsProcess), usage),
    }
    assert any(row["changed"] == measured and row["dependent"] == iri
               for row in rows_of(output["answer:q39b-meaning-dependents"]))
    assert any(row["term"] == iri and row["source"] == population and row["via"] == str(b51.DS.measurePopulation)
               for row in rows_of(output["answer:q44-sources"]))
    assert {row["source"] for row in rows_of(output["answer:q44b-evidence-priority"])} >= {source, population}
    assert {"term": iri, "sources": "2", "adopted": ""} in rows_of(output["answer:q44c-multiple-cited-sources"])
