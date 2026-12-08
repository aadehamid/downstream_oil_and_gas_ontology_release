"""Validate one optional effective end date for Party's dated records."""

from pathlib import Path

from pyshacl import validate
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SH, XSD

from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

PROJECT = Path(__file__).resolve().parents[2]
BUILDS_ON = ("B187-party-context-evidence",)
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
SHAPE = Namespace("https://w3id.org/ds-bp/ontology/modules/party/shapes/")
EX = Namespace("https://example.org/dsbp/party/")
SAMPLES = {
    SHAPE.Address: EX["jobber-co-office"],
    SHAPE.Agreement: EX["jobber-supply"],
    SHAPE.ContactPoint: EX["jobber-co-phone"],
    SHAPE.CustomerAccount: EX["jobber-co-account"],
    SHAPE.CustomerClass: EX["jobber-co-class"],
    SHAPE.Party: EX["carrier-co"],
    SHAPE.PartyRelationship: EX["contact-for-jobber"],
    SHAPE.PartyRole: EX["carrier-co-carrier"],
    SHAPE.SiteBrandAssignment: EX["station-1-brand"],
}


def test_each_dated_party_shape_caps_its_optional_end():
    outputs, paths = predecessor_outputs("party")
    previous = replay("party", outputs, paths, through=BUILDS_ON[0])
    current = replay("party", outputs, paths)
    assert all((PROJECT / path).read_bytes() == data for path, data in current.items())
    assert previous[paths["module"].relative_to(PROJECT)] == current[paths["module"].relative_to(PROJECT)]
    shapes = Graph().parse(paths["shapes"])
    dated = {shape for shape, prop in shapes.subject_objects(SH.property)
             if (prop, SH.path, DSBP.validFrom) in shapes}
    assert dated == SAMPLES.keys()
    affected = set(shapes.subjects(SH.property, SHAPE.OptionalEndDate))
    assert affected == dated - {SHAPE.PartyRole}
    data = Graph().parse(paths["module"]).parse(PROJECT / "ontology/core/core.ttl")
    data.parse(PROJECT / "ontology/party/examples.ttl")
    prior_shapes = Graph().parse(data=previous[paths["shapes"].relative_to(PROJECT)], format="turtle")
    end = Literal("2035-12-31", datatype=XSD.date)
    other_end = Literal("2036-01-01", datatype=XSD.date)
    for sample in SAMPLES.values():
        data.remove((sample, DSBP.validTo, None))
    assert validate(data, shacl_graph=shapes, inference="none")[0]
    for sample in SAMPLES.values():
        data.add((sample, DSBP.validTo, end))
    assert validate(data, shacl_graph=shapes, inference="none")[0]
    for sample in SAMPLES.values():
        data.add((sample, DSBP.validTo, other_end))
    old_ok, old_results, _ = validate(data, shacl_graph=prior_shapes, inference="none")
    assert not old_ok
    assert set(old_results.objects(None, SH.focusNode)) == {SAMPLES[SHAPE.PartyRole]}
    ok, results, _ = validate(data, shacl_graph=shapes, inference="none")
    assert not ok
    assert set(results.objects(None, SH.focusNode)) == set(SAMPLES.values())
