"""Validate the approved measure-definition unit links."""

from hashlib import sha256

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import OWL, RDF, RDFS

DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
MEASURE = Namespace(str(DSBP) + "measure/")
QUDT = Namespace("http://qudt.org/schema/qudt/")
UNIT = Namespace("http://qudt.org/vocab/unit/")

PUBLISHER_COMMIT = "91870e1e281e5ce048e019eb5871832f2ee69f1d"
UNITS_SHA256 = "0fd10340a9ff300137f5619a99c648f84ac915a412243a5d40873999f3ddb7b4"
SCHEMA_SHA256 = "cdea638573c5315ef80fa0eb5cd3d0a49b0bde19f5212db0e92acd9c2113adcb"
APPROVED = {
    MEASURE["DSBP-M-000001"]: (UNIT["BBL_US-PER-DAY"], "barrels per day"),
    MEASURE["DSBP-M-000002"]: (UNIT["BBL_US-PER-DAY"], "barrels per calendar day"),
    MEASURE["DSBP-M-000003"]: (UNIT.PERCENT, "percent"),
    MEASURE["DSBP-M-000005"]: (UNIT["BBL_US-PER-DAY"], "barrels per day"),
    MEASURE["DSBP-M-000006"]: (UNIT.PERCENT, "percent"),
    MEASURE["DSBP-M-000173"]: (UNIT.GAL_US, "gallons"),
    MEASURE["DSBP-M-000175"]: (UNIT.GAL_US, "gallons"),
}


def verify(graph, units_bytes, schema_bytes):
    """Check exact links, retained text units and declarations in pinned RDF."""
    if sha256(units_bytes).hexdigest() != UNITS_SHA256:
        return ["V2: QUDT units source does not match the pinned SHA-256."]
    if sha256(schema_bytes).hexdigest() != SCHEMA_SHA256:
        return ["V2: QUDT schema source does not match the pinned SHA-256."]
    units = Graph().parse(data=units_bytes, format="turtle")
    schema = Graph().parse(data=schema_bytes, format="turtle")
    if (QUDT.hasUnit, RDF.type, OWL.ObjectProperty) not in schema or (
        QUDT.hasUnit, RDFS.range, QUDT.Unit
    ) not in schema:
        return ["V2: the pinned QUDT schema must declare hasUnit with range Unit."]
    findings = []
    for measure, (unit, unit_text) in APPROVED.items():
        if (measure, RDF.type, DSBP.MeasureDefinition) not in graph or (
            measure, OWL.deprecated, Literal(True)
        ) in graph:
            findings.append(f"V2: the QUDT unit subject must be an active measure definition: {measure}.")
        if set(graph.objects(measure, QUDT.hasUnit)) != {unit}:
            findings.append(f"V2: {measure} must carry exactly the approved QUDT unit {unit}.")
        if set(graph.objects(measure, DSBP.unitOfMeasure)) != {Literal(unit_text)}:
            findings.append(f"V2: {measure} must retain its text unit {unit_text!r}.")
        if (unit, RDF.type, QUDT.Unit) not in units:
            findings.append(f"V2: approved QUDT unit must resolve in the pinned units graph: {unit}.")
    for unexpected in sorted(set(graph.subjects(QUDT.hasUnit)) - APPROVED.keys(), key=str):
        findings.append(f"V2: unapproved QUDT unit subject: {unexpected}.")
    return findings
