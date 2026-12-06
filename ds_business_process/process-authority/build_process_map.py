"""Export the reference Core hierarchy and approved Lane placements as JSON."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

from rdflib import Graph, Literal
from rdflib.namespace import OWL, RDF, SKOS

from build_value_streams import DS, HERE, literal, refs

FILENAME = "downstream_process_map.json"


def build_map(core, lane):
    """Build the hierarchy using asserted parents and explicit Core roots."""
    active = {node for node in core.subjects(DS.taxonomyLevel, None)
              if (node, OWL.deprecated, Literal(True)) not in core}
    if not active:
        raise ValueError("Core has no active concepts")

    rows = {}
    for node in sorted(active):
        ident = literal(core, node, SKOS.notation)
        value = core.value(node, DS.taxonomyLevel, any=False)
        level = value.toPython() if isinstance(value, Literal) else None
        if (not re.fullmatch(r"DSBP-P-[0-9]{6}", ident) or node != DS[f"process/{ident}"]
                or (node, RDF.type, SKOS.Concept) not in core or type(level) is not int or level < 0):
            raise ValueError(f"Invalid Core concept identity or level: {node}")
        rows[node] = {"id": ident, "iri": str(node), "level": level,
                      "name": literal(core, node, SKOS.prefLabel),
                      "description": literal(core, node, SKOS.definition)}

    for process in sorted(set(lane.subjects(DS.officeLane, None))):
        offices = refs(lane, process, DS.officeLane)
        if len(offices) != 1:
            raise ValueError(f"Expected one office lane for {process}")
        office = offices[0]
        if (process not in rows or (office, RDF.type, DS.OfficeLane) not in lane
                or (office, SKOS.inScheme, DS.OfficeLanes) not in lane):
            raise ValueError(f"Unresolved office lane placement: {process}, {office}")
        rows[process]["officeLane"] = literal(lane, office, SKOS.notation)

    children = defaultdict(list)
    roots = []
    for node, row in rows.items():
        parents = refs(core, node, SKOS.broader)
        if row["level"] == 0:
            if parents or not refs(core, node, SKOS.topConceptOf):
                raise ValueError(f"Invalid Core root: {node}")
            roots.append(row)
        elif (len(parents) != 1 or parents[0] not in rows
              or rows[parents[0]]["level"] != row["level"] - 1):
            raise ValueError(f"Core concept requires one direct parent at the preceding level: {node}")
        else:
            children[parents[0]].append(row)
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
    text = json.dumps(build_map(core, lane), ensure_ascii=False, indent=2) + "\n"
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / FILENAME).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
