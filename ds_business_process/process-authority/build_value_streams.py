"""Export the working Value Stream graph as the two process-authority JSON files."""

import argparse
import json
from pathlib import Path
import re

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from authority_graph import DS, HERE, core_scheme, deprecated, literal, process_identity, refs

DPROD_DATA_PRODUCT = URIRef("https://www.omg.org/spec/DPROD/DataProduct")
MODULE = DS["modules/value-stream"]
STREAM_FILES = {
    DS["stream/commercial-hydrocarbon-lifecycle"]: "value_stream_commercial_lifecycle.json",
    DS["stream/order-to-cash"]: "value_stream_order_to_cash.json",
}
FLOWS = {DS.feeds: "feeds", DS.informs: "informs", DS.loopsTo: "loops_to"}


def concept(graph, node, cls, id_prefix):
    ident = literal(graph, node, SKOS.notation)
    if ((node, RDF.type, cls) not in graph or deprecated(graph, node)
            or not str(node).startswith(str(DS)) or not ident.startswith(id_prefix)):
        raise ValueError(f"Unexpected Value Stream resource, type or notation: {node}, {cls}, {ident}")
    fields = {
        "id": ident,
        "iri": str(node),
        "name": literal(graph, node, SKOS.prefLabel),
        "description": literal(graph, node, SKOS.definition),
        "sources": [str(url) for url in refs(graph, node, DCTERMS.source)],
    }
    if (scope := literal(graph, node, SKOS.scopeNote, required=False)) is not None:
        fields["scopeNote"] = scope
    return fields


def core_ids(core, scheme, targets):
    result = []
    for node in targets:
        if (node, DS.taxonomyLevel, None) not in core or deprecated(core, node):
            raise ValueError(f"Unknown Core process referenced by Value Stream: {node}")
        ident, _ = process_identity(core, node, scheme)
        result.append(ident)
    return sorted(result)


def measure_links(graph, kpi, process):
    result = set()
    for link in graph.objects(process, DS.measureLink):
        if (link, RDF.type, DS.MeasureLink) not in graph or deprecated(graph, link):
            raise ValueError(f"Unknown measure link type: {link}")
        target = graph.value(link, DS.measure, any=False)
        relationship = graph.value(link, DS.relationship, any=False)
        if not isinstance(target, URIRef) or not isinstance(relationship, URIRef):
            raise ValueError(f"Incomplete measure link: {link}")
        if ((target, RDF.type, DS.MeasureDefinition) not in kpi or (target, RDF.type, SKOS.Concept) not in kpi
                or refs(kpi, target, SKOS.inScheme) != [DS.Measures] or deprecated(kpi, target)
                or (relationship, RDF.type, SKOS.Concept) not in graph
                or refs(graph, relationship, SKOS.inScheme) != [DS.MeasureRelationship]
                or deprecated(graph, relationship)):
            raise ValueError(f"Unknown KPI measure or relationship for {link}")
        ident = literal(kpi, target, SKOS.notation)
        kind = literal(graph, relationship, SKOS.notation)
        basis = literal(graph, link, DCTERMS.bibliographicCitation, required=False)
        if basis is None:
            basis = ", ".join(map(str, refs(graph, link, DCTERMS.source)))
        if (not re.fullmatch(r"DSBP-M-[0-9]{6}", ident) or target != DS[f"measure/{ident}"]
                or kind not in {"informs", "benchmarks", "measures-performance"}
                or relationship != DS[f"measure-relationship/{kind}"] or not basis):
            raise ValueError(f"Unrecognized or unsupported measure link: {link}")
        record = (ident, kind, basis)
        if record in result:
            raise ValueError(f"Duplicate measure link on {process}: {link}")
        result.add(record)
    return [{"measureId": ident, "relationship": kind, "basis": basis} for ident, kind, basis in sorted(result)]


def build_documents(graph, core, products, kpi):
    if (MODULE, RDF.type, OWL.Ontology) not in graph:
        raise ValueError("Expected the Value Stream ontology header")
    if set(graph.subjects(RDF.type, DS.ValueStream)) != STREAM_FILES.keys():
        raise ValueError("Value Stream must define both process-authority streams")
    scheme = core_scheme(core)
    outputs = {}
    assigned = set()
    ids = set()
    for stream, filename in STREAM_FILES.items():
        doc = concept(graph, stream, DS.ValueStream, "vs-")
        doc["meta"] = {"ontology": str(MODULE)}
        doc["trigger"] = literal(graph, stream, DS.trigger)
        doc["outcome"] = literal(graph, stream, DS.outcome)
        capabilities = {}
        for cap in refs(graph, stream, DS.usesCapabilityInStream):
            item = concept(graph, cap, DS.Capability, "cap-")
            item["alignsToProcessGroups"] = core_ids(core, scheme, refs(graph, cap, DS.alignsToProcessGroup))
            capabilities[cap] = item
        doc["capabilities"] = sorted(capabilities.values(), key=lambda item: item["id"])
        doc["stages"] = []
        process_ids = {}
        for stage in refs(graph, stream, DS.hasStage):
            item = concept(graph, stage, DS.Stage, "stg-")
            value = graph.value(stage, DS.sequence, any=False)
            seq = value.toPython() if isinstance(value, Literal) else None
            if type(seq) is not int or seq < 1:
                raise ValueError(f"Invalid stage sequence for {stage}")
            item["sequence"] = seq
            item["processes"] = []
            for process in refs(graph, stage, DS.hasProcess):
                if process in assigned:
                    raise ValueError(f"Value Stream process has multiple stages: {process}")
                assigned.add(process)
                step = concept(graph, process, DS.ValueStreamProcess, "p-")
                cap = graph.value(process, DS.usesCapability, any=False)
                if cap not in capabilities:
                    raise ValueError(f"{process} must use a capability in {stream}")
                step["capabilityId"] = capabilities[cap]["id"]
                step["linkedProcessIds"] = core_ids(core, scheme, refs(graph, process, DS.realizes))
                for predicate, key in ((DS.produces, "produces"), (DS.consumes, "consumes")):
                    targets = refs(graph, process, predicate)
                    if any((target, RDF.type, DPROD_DATA_PRODUCT) not in products
                           or deprecated(products, target) for target in targets):
                        raise ValueError(f"{process} has an unknown Data Product target for {predicate}")
                    step[key] = [str(target) for target in targets]
                step["measures"] = measure_links(graph, kpi, process)
                process_ids[process] = step["id"]
                item["processes"].append(step)
            item["processes"].sort(key=lambda step: step["id"])
            doc["stages"].append(item)
        doc["stages"].sort(key=lambda stage: stage["sequence"])
        if [stage["sequence"] for stage in doc["stages"]] != list(range(1, len(doc["stages"]) + 1)):
            raise ValueError(f"Stage sequence is not consecutive and unique: {stream}")
        doc["flows"] = []
        for predicate, kind in FLOWS.items():
            for start, end in graph.subject_objects(predicate):
                if start not in process_ids and end not in process_ids:
                    continue
                if start not in process_ids or end not in process_ids:
                    raise ValueError(f"Flow crosses a stream boundary: {start}, {predicate}, {end}")
                doc["flows"].append({"from": process_ids[start], "to": process_ids[end], "kind": kind})
        doc["flows"].sort(key=lambda row: (row["from"], row["to"], row["kind"]))
        local_ids = [doc["id"], *(item["id"] for item in doc["capabilities"]),
                     *(item["id"] for item in doc["stages"]), *process_ids.values()]
        if len(local_ids) != len(set(local_ids)) or ids.intersection(local_ids):
            raise ValueError(f"Repeated Value Stream notation: {stream}")
        ids.update(local_ids)
        outputs[filename] = doc
    if assigned != set(graph.subjects(RDF.type, DS.ValueStreamProcess)):
        raise ValueError("A Value Stream process is outside the exported stages")
    if any(start not in assigned or end not in assigned for predicate in FLOWS
           for start, end in graph.subject_objects(predicate)):
        raise ValueError("A flow names a resource outside the exported processes")
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ontology-root", type=Path, default=HERE.parent / "ontology",
                        help="folder containing each module's Turtle under its module name")
    parser.add_argument("--out-dir", type=Path, default=HERE)
    args = parser.parse_args()
    graphs = [Graph().parse(args.ontology_root / name / f"{name}.ttl")
              for name in ("value-stream", "core", "data-product", "kpi")]
    outputs = build_documents(*graphs)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for filename, document in outputs.items():
        text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
        (args.out_dir / filename).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
