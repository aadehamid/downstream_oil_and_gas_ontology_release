"""Check the Q66 fixture against the register and active Core hierarchy."""

from pathlib import Path
import runpy

import pytest
from pyshacl import validate
from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import fixture_defects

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
    assert fixture_defects(fixture, core, str(REVIEW)) == []
    shapes = Graph().parse(PROJECT / "ontology/core/core-shapes.ttl")
    conforms, _, report = validate(STAGE_CORE(core) + fixture, shacl_graph=shapes, inference="none", advanced=True)
    assert conforms, report
    records = {
        area: str(fixture.value(row, REVIEW.areaLabel, any=False))
        for row, area in fixture.subject_objects(DCTERMS.subject)
    }
    assert records == expected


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
    assert answers and all(record.status == Literal("Open") for record in answers)
    graph.remove((row, REVIEW.evidenceReference, None))
    (uncovered,) = graph.query(replay.read_text(encoding="utf-8"))
    assert uncovered.area == area
    assert uncovered.status is None
    assert uncovered.evidence is None
