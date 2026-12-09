"""Verify the named water-consumption denominator and its file-only replay."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.packaged_core import kpi_catalogue_findings
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
MEASURE = Namespace(str(DS) + "measure/")
ROLE = Namespace(str(DS) + "component-role/")
TURTLE = Path("ontology/kpi/kpi.ttl")
ISSUED = URIRef("https://d3flraxduht3gu.cloudfront.net/latest_standards/oil-and-gas-refining-and-marketing-standard_en-gb.pdf")


def test_named_total_uses_the_matching_reporting_basis_and_pinned_unit():
    predecessor = predecessor_outputs("kpi")
    previous = replay("kpi", *predecessor, through="B213-water-stress-accounting")
    current = replay("kpi", *predecessor, through=HERE.name)
    assert all((PROJECT / path).read_bytes() == data for path, data in replay("kpi", *predecessor).items())
    before = Graph().parse(data=previous[TURTLE], format="turtle")
    after = Graph().parse(data=current[TURTLE], format="turtle")
    assert not kpi_catalogue_findings(after, DS)

    withdrawn, freshwater, withdrawn_share, consumed_share, total = (
        MEASURE[f"DSBP-M-{identifier:06d}"] for identifier in (119, 120, 121, 180, 181)
    )
    assert (DS.Measures, SKOS.hasTopConcept, total) in after
    assert (total, SKOS.inScheme, DS.Measures) in after
    assert (total, SKOS.topConceptOf, DS.Measures) in after
    assert after.value(total, DS.isMeasureOf, any=False) == DS["process/DSBP-P-000732"]
    assert after.value(total, DS.constructionKind, any=False) == DS["construction-kind/aggregate"]
    assert after.value(total, DS.measureNature, any=False) == DS["measure-nature/operational"]
    assert after.value(total, DS.measureRole, any=False) == DS["measure-role/analysis"]
    assert set(after.objects(total, DCTERMS.source)) == {ISSUED}
    assert after.value(total, DS.grain, any=False) == Literal(
        "Reporting boundary × water accounting method × water category × reporting period"
    )
    assert after.value(total, DS.unitOfMeasure, any=False) == Literal("cubic metres")
    total_note = str(after.value(total, SKOS.scopeNote, any=False))
    assert "thousand cubic metres or megalitres by 1,000" in total_note
    assert "same catchment does not by itself satisfy the nonreturn path" in total_note
    assert "no default for unknown fate" in total_note

    for share, expected in ((withdrawn_share, withdrawn), (consumed_share, total)):
        denominator, = (
            component for component in after.objects(share, DS.hasComponent)
            if after.value(component, DS.componentRole, any=False) == ROLE.denominator
        )
        assert after.value(denominator, DS.componentMeasure, any=False) == expected
        assert after.value(denominator, DS.componentLabel) is None
        assert set(after.objects(share, DS.hasComponentMeasure)) == {expected}
        note = str(after.value(share, SKOS.scopeNote, any=False))
        assert "same accounting method" in note
        assert "same reporting boundary, water category and period" in note
        assert "same unit and scale" in note
    assert isomorphic(before.cbd(freshwater), after.cbd(freshwater))

    manifest = json.loads(current[TURTLE.with_name("manifest.json")])
    assert manifest["triples"] == len(after)
    assert manifest["files"][TURTLE.name] == sha256(current[TURTLE]).hexdigest()
    assert "DSBP-DEC-0359" in manifest["decisions"]

    measures = set(after.subjects(RDF.type, DS.MeasureDefinition))
    assert manifest["measures"]["ready"] == len(measures)
    nature_counts = Counter(
        "nature_" + str(after.value(term, DS.measureNature, any=False)).rsplit("/", 1)[-1]
        for term in measures
    )
    assert {key: value for key, value in manifest["measures"].items() if key.startswith("nature_")} == nature_counts
