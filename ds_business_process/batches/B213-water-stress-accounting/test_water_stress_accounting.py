"""Verify the water measure operands and the exact working replay."""

from hashlib import sha256
import json
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.packaged_core import kpi_catalogue_findings
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
MEASURE = Namespace(str(DS) + "measure/")
ROLE = Namespace(str(DS) + "component-role/")
ISSUED = URIRef("https://d3flraxduht3gu.cloudfront.net/latest_standards/oil-and-gas-refining-and-marketing-standard_en-gb.pdf")
GRI = URIRef("https://globalreporting.org/pdf.ashx?id=12488")


def test_water_stress_components_and_source_boundaries():
    generated = predecessor_outputs("kpi")
    previous = replay("kpi", *generated, through="B209-effluent-measures")
    rebuilt = replay("kpi", *generated, through=HERE.name)
    assert all((PROJECT / path).read_bytes() == data for path, data in rebuilt.items())
    turtle = Path("ontology/kpi/kpi.ttl")
    before = Graph().parse(data=previous[turtle], format="turtle")
    after = Graph().parse(data=rebuilt[turtle], format="turtle")
    assert not kpi_catalogue_findings(after, DS)

    withdrawn, consumed, withdrawn_share, consumed_share = (
        MEASURE[f"DSBP-M-{identifier:06d}"] for identifier in (119, 120, 121, 180)
    )
    assert set(after.objects(withdrawn, DCTERMS.source)) - set(before.objects(withdrawn, DCTERMS.source)) == {ISSUED, GRI}
    for source in (ISSUED, GRI):
        require_public_bibliography(after, source)
    assert set(after.objects(consumed, DCTERMS.source)) == set(before.objects(consumed, DCTERMS.source))
    for term in (withdrawn_share, consumed_share):
        assert set(after.objects(term, DCTERMS.source)) == {ISSUED}
        assert after.value(term, DS.isMeasureOf, any=False) == DS["process/DSBP-P-000732"]
        assert after.value(term, DS.informsProcess, any=False) == DS["process/DSBP-P-000146"]
        assert after.value(term, DS.measureNature, any=False) == DS["measure-nature/risk"]

    def operands(term, role, predicate):
        return {after.value(component, predicate, any=False)
                for component in after.objects(term, DS.hasComponent)
                if after.value(component, DS.componentRole, any=False) == role}

    assert operands(consumed, ROLE.minuend, DS.componentMeasure) == {withdrawn}
    assert operands(consumed, ROLE.subtrahend, DS.componentLabel) == {Literal("freshwater returned (Ipieca)")}
    formula = after.value(consumed, DS.publicFormula, any=False)
    assert after.value(formula, DS.expression, any=False) == Literal("water withdrawn - water returned (Ipieca)")
    assert operands(withdrawn_share, ROLE.denominator, DS.componentMeasure) == {withdrawn}
    assert operands(consumed_share, ROLE.denominator, DS.componentMeasure) == {None}
    assert operands(consumed_share, ROLE.denominator, DS.componentLabel) == {
        Literal("total water consumed under the same reporting method")
    }
    assert "or consumed" not in after.value(withdrawn_share, SKOS.definition, any=False)
    manifest = json.loads(rebuilt[turtle.with_name("manifest.json")])
    assert manifest["triples"] == len(after)
    assert manifest["files"][turtle.name] == sha256(rebuilt[turtle]).hexdigest()
