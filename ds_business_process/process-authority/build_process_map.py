"""Export the reference Core hierarchy and approved Lane placements as JSON."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, SKOS, XSD

from build_value_streams import DS, HERE, literal, refs

FILENAME = "downstream_process_map.json"
CORE_SCHEMES = {DS["modules/core"], URIRef("https://w3id.org/mpc/ontology/modules/core")}


def deprecated(graph, node):
    flag = graph.value(node, OWL.deprecated, any=False)
    if flag is None:
        return False
    if (not isinstance(flag, Literal) or flag.datatype != XSD.boolean or flag.ill_typed
            or type(flag.toPython()) is not bool):
        raise ValueError(f"Invalid deprecation flag: {node}")
    return flag.toPython()


def core_scheme(core):
    schemes = [node for node in core.subjects(RDF.type, OWL.Ontology) if node in CORE_SCHEMES
               and (node, RDF.type, SKOS.ConceptScheme) in core]
    if len(schemes) != 1:
        raise ValueError("Expected one recognized Core ontology and concept scheme.")
    return schemes[0]


def lane_codes(lane, allowed):
    if ((DS["modules/lane"], RDF.type, OWL.Ontology) not in lane
            or (DS.OfficeLanes, RDF.type, SKOS.ConceptScheme) not in lane):
        raise ValueError("Expected the Lane ontology and office lane concept scheme.")
    codes = {DS[f"lane/{code.replace('_', '-')}"]: code for code in allowed}
    members = set(lane.subjects(SKOS.inScheme, DS.OfficeLanes))
    if members != codes.keys() or set(lane.objects(DS.OfficeLanes, SKOS.hasTopConcept)) != members:
        raise ValueError("The Lane scheme does not match the approved office lane list.")
    for node, code in codes.items():
        if ((node, RDF.type, DS.OfficeLane) not in lane or (node, RDF.type, SKOS.Concept) not in lane
                or refs(lane, node, SKOS.inScheme) != [DS.OfficeLanes]
                or refs(lane, node, SKOS.topConceptOf) != [DS.OfficeLanes]
                or deprecated(lane, node) or literal(lane, node, SKOS.notation) != code):
            raise ValueError(f"Invalid approved office lane or code: {node}")
    return codes


def build_map(core, lane, allowed_lanes):
    """Build the hierarchy using asserted parents and explicit Core roots."""
    scheme = core_scheme(core)
    concepts = set(core.subjects(SKOS.inScheme, scheme)) | set(core.subjects(DS.taxonomyLevel, None))
    concepts.update(node for node in core.subjects(unique=True)
                    if isinstance(node, URIRef) and node.startswith(DS["process/"]))
    active = {node for node in concepts if not deprecated(core, node)}
    if not active:
        raise ValueError("Core has no active concepts")

    rows = {}
    for node in sorted(active):
        ident = literal(core, node, SKOS.notation)
        value = core.value(node, DS.taxonomyLevel, any=False)
        level = value.toPython() if isinstance(value, Literal) else None
        if (not re.fullmatch(r"DSBP-P-[0-9]{6}", ident) or node != DS[f"process/{ident}"]
                or (node, RDF.type, SKOS.Concept) not in core or refs(core, node, SKOS.inScheme) != [scheme]
                or type(level) is not int or level < 0):
            raise ValueError(f"Invalid Core concept identity or level: {node}")
        rows[node] = {"id": ident, "iri": str(node), "level": level,
                      "name": literal(core, node, SKOS.prefLabel),
                      "description": literal(core, node, SKOS.definition)}

    offices_by_iri = lane_codes(lane, allowed_lanes)
    for process in sorted(set(lane.subjects(DS.officeLane, None))):
        offices = refs(lane, process, DS.officeLane)
        if len(offices) != 1:
            raise ValueError(f"Expected one office lane for {process}")
        office = offices[0]
        if process not in rows or office not in offices_by_iri:
            raise ValueError(f"Unresolved office lane placement: {process}, {office}")
        rows[process]["officeLane"] = offices_by_iri[office]

    children = defaultdict(list)
    roots = []
    declared_roots = set(refs(core, scheme, SKOS.hasTopConcept))
    for node, row in rows.items():
        parents = refs(core, node, SKOS.broader)
        top = refs(core, node, SKOS.topConceptOf)
        if row["level"] == 0:
            if parents or top != [scheme] or node not in declared_roots:
                raise ValueError(f"Invalid Core root: {node}")
            roots.append(row)
        elif top or node in declared_roots:
            raise ValueError(f"A non-root Core concept is declared a top concept: {node}")
        elif (len(parents) != 1 or parents[0] not in rows
              or rows[parents[0]]["level"] != row["level"] - 1):
            raise ValueError(f"Core concept requires one direct parent at the preceding level: {node}")
        else:
            children[parents[0]].append(row)
    if declared_roots != {URIRef(row["iri"]) for row in roots}:
        raise ValueError("The Core scheme names a root outside the active hierarchy.")
    for parent, group in children.items():
        rows[parent]["children"] = group
    return roots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ontology-root", type=Path, default=HERE.parent / "ontology",
                        help="folder containing core/core.ttl and lane/lane.ttl")
    parser.add_argument("--out-dir", type=Path, default=HERE)
    args = parser.parse_args()
    core, lane = (Graph().parse(args.ontology_root / name / f"{name}.ttl") for name in ("core", "lane"))
    allowed_lanes = json.loads((HERE / "office_lanes.json").read_text(encoding="utf-8"))
    text = json.dumps(build_map(core, lane, allowed_lanes), ensure_ascii=False, indent=2) + "\n"
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / FILENAME).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
