"""Check the Q66 fixture against the register and active Core hierarchy."""

import csv
from datetime import date
import json
from pathlib import Path
import re
import runpy
from urllib.parse import urlsplit

import pytest
from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_fixture.py"))
PROJECT = BUILDER["PROJECT"]
REVIEW = BUILDER["REVIEW"]
AUTHORITY = runpy.run_path(str(PROJECT / "process-authority/authority_graph.py"))
STAGE_CORE = runpy.run_path(str(PROJECT / "batches/B70-core-release-shapes/stage_core.py"))["prepare_core"]


def test_coverage_register_fixture_matches_the_active_level_one_areas():
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    scheme = AUTHORITY["core_scheme"](core)
    expected = {
        term: AUTHORITY["literal"](core, term, SKOS.prefLabel)
        for term in AUTHORITY["core_processes"](core, scheme)
        if AUTHORITY["process_identity"](core, term, scheme)[1] == 1
        and not AUTHORITY["deprecated"](core, term)
    }
    fixture = BUILDER["coverage_fixture"]()
    assert isomorphic(fixture, Graph().parse(BUILDER["OUTPUT"]))
    records = {
        area: str(fixture.value(row, REVIEW.areaLabel, any=False))
        for row, area in fixture.subject_objects(DCTERMS.subject)
    }
    assert records == expected



def test_hierarchy_evidence_register_matches_the_active_level_zero_to_two_processes():
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    scheme = AUTHORITY["core_scheme"](core)
    identities = {
        term: AUTHORITY["process_identity"](core, term, scheme)
        for term in AUTHORITY["core_processes"](core, scheme)
        if not AUTHORITY["deprecated"](core, term)
    }
    parents = AUTHORITY["core_parents"](
        core, scheme, {term: level for term, (_, level) in identities.items()},
    )
    expected = {
        ident: (
            level,
            AUTHORITY["literal"](core, term, SKOS.prefLabel),
            identities[parents[term]][0] if parents[term] else "",
        )
        for term, (ident, level) in identities.items()
        if level <= 2
    }

    decision_file = PROJECT / "registers/decision-register.md"
    decisions = set(re.findall(r"^\| (DSBP-DEC-\d{4}) \|", decision_file.read_text(encoding="utf-8"), re.MULTILINE))
    register = PROJECT / "research/peer-hierarchy-evidence.csv"
    with register.open(encoding="utf-8", newline="") as stream:
        records = list(csv.DictReader(stream))
    actual = {}
    for row in records:
        ident = row["process_id"]
        assert ident not in actual, f"Duplicate hierarchy evidence row for {ident}"
        actual[ident] = (int(row["level"]), row["preferred_label"], row["parent_id"])

        references = {ref.strip() for ref in row["placement_decision"].split("|")}
        assert references <= decisions, (ident, references - decisions)
        for url in row["primary_urls"].split(" | "):
            address = urlsplit(url)
            assert address.scheme == "https" and address.hostname, (ident, url)
        date.fromisoformat(row["verified_date"])
        assert row["supported_claim"].strip(), ident

    assert actual == expected


def test_registered_q66_replay_checks_neutrality_shapes_and_expected_answers(monkeypatch):
    replay_dir = PROJECT / "batches/B72-release-package-inputs"
    with monkeypatch.context() as context:
        context.syspath_prepend(str(replay_dir))
        replay = runpy.run_path(str(replay_dir / "replay_questions.py"))
    regression = PROJECT / "regression"
    cases = json.loads((regression / "cases.json").read_text(encoding="utf-8"))
    core = STAGE_CORE(Graph().parse(PROJECT / "ontology/core/core.ttl"))
    shapes = Graph().parse(PROJECT / "ontology/core/core-shapes.ttl")
    findings = replay["case_findings"](cases["area-coverage"], {"core": core}, regression, shapes={"core": shapes})
    assert findings == []


@pytest.mark.parametrize(("change", "message"), [
    ("| Pending | Model | [Guide](../../README.md) |", "Invalid coverage row"),
    ("| Open | Model | no evidence links |", "one coverage row with evidence"),
    ("| Open | Model | [Guide](missing.md) |", "must name a project file"),
])
def test_malformed_coverage_row_fails(tmp_path, change, message):
    register = tmp_path / "coverage.md"
    register.write_text("| Area (`DSBP-P-000001`) " + change + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        BUILDER["coverage_fixture"](register)


def test_q66_leaves_status_blank_when_area_evidence_is_missing():
    replay = PROJECT / "regression/queries/q66-area-coverage.rq"
    graph = Graph().parse(BUILDER["OUTPUT"])
    row = REVIEW["DSBP-P-000679"]
    area = graph.value(row, DCTERMS.subject, any=False)
    ontology = AUTHORITY["DS"]
    graph.add((area, RDF.type, SKOS.Concept))
    graph.add((area, SKOS.inScheme, ontology["modules/core"]))
    graph.add((area, ontology.taxonomyLevel, Literal(1)))
    graph.add((area, SKOS.prefLabel, Literal("Finance", lang="en")))
    answers = list(graph.query(replay.read_text(encoding="utf-8")))
    assert answers and all(record.status == Literal("Complete") for record in answers)
    graph.remove((row, REVIEW.evidenceReference, None))
    (uncovered,) = graph.query(replay.read_text(encoding="utf-8"))
    assert uncovered.area == area
    assert uncovered.status is None
    assert uncovered.evidence is None
