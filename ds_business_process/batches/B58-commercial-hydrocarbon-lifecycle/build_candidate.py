"""Apply the reviewed Commercial Hydrocarbon Lifecycle annotations to B57."""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path

from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location(
    "b58_b57_build_candidate", HERE.parent / "B57-order-to-cash/build_candidate.py"
)
b57 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b57)
OUT = b57.OUT
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
STREAM = DSBP["stream/commercial-hydrocarbon-lifecycle"]
ANNOTATIONS = {SKOS.definition, SKOS.scopeNote, DCTERMS.source}
STREAM_ANNOTATIONS = ANNOTATIONS | {SKOS.note, DSBP.trigger, DSBP.outcome}
SOURCE_PROPERTIES = {DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DSBP.accessDate}
DEPENDENCIES = ("core", "kpi", "party")


def revised_map(text, terms):
    reader = csv.DictReader(io.StringIO(text))
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=reader.fieldnames, lineterminator="\n")
    writer.writeheader()
    mapped = set()
    for row in reader:
        if row["new_iri"] in terms:
            if row["status"] not in {"retained", "relabeled", "modified"}:
                raise ValueError(f"Cannot rewrite an inactive term: {row['new_iri']}")
            row["status"] = "modified"
            previous = row["note"].removeprefix("kept as 1.2 has it; ").strip()
            note = "Commercial Hydrocarbon Lifecycle public-evidence review (B58)"
            row["note"] = note if previous == "kept as 1.2 has it" else ". ".join(filter(None, (previous, note)))
            mapped.add(row["new_iri"])
        writer.writerow(row)
    if mapped != terms:
        raise ValueError(f"Lifecycle terms missing from the migration map: {sorted(terms - mapped)}")
    return buffer.getvalue()


def apply_reviewed_annotations(graph, reviewed, dependencies):
    terms = {STREAM} | set(graph.objects(STREAM, DSBP.usesCapabilityInStream))
    stages = set(graph.objects(STREAM, DSBP.hasStage))
    terms.update(stages)
    terms.update(process for stage in stages for process in graph.objects(stage, DSBP.hasProcess))
    new_sources = set(reviewed.subjects(RDF.type, DCTERMS.BibliographicResource))
    if set(reviewed.subjects()) != terms | new_sources or terms & new_sources:
        raise ValueError("The reviewed input must cover exactly the inherited Lifecycle terms and its own citations")
    for term in terms:
        allowed = STREAM_ANNOTATIONS if term == STREAM else ANNOTATIONS
        if set(reviewed.predicates(term)) != allowed:
            raise ValueError(f"Unexpected or incomplete Lifecycle annotations on {term}")
        for predicate in allowed - {DCTERMS.source}:
            if len(set(reviewed.objects(term, predicate))) != 1:
                raise ValueError(f"Expected one reviewed value for {predicate} on {term}")
        for predicate in allowed:
            graph.remove((term, predicate, None))
    citations = set(reviewed.objects(None, DCTERMS.source))
    if new_sources - citations or len(citations) != 36:
        raise ValueError("The reviewed citations are incomplete or contain unused source records")
    for source in new_sources:
        if (source, None, None) in graph or (source, None, None) in dependencies:
            raise ValueError(f"Lifecycle source is already owned: {source}")
        if set(reviewed.objects(source, RDF.type)) != {DCTERMS.BibliographicResource}:
            raise ValueError(f"Unexpected source type: {source}")
        if set(reviewed.predicates(source)) - (SOURCE_PROPERTIES | {RDF.type, DCTERMS.issued}):
            raise ValueError(f"Unexpected source properties: {source}")
    closure = graph + dependencies + reviewed
    for source in citations:
        if (source, RDF.type, DCTERMS.BibliographicResource) not in closure:
            raise ValueError(f"Lifecycle citation has no bibliography record: {source}")
        for predicate in SOURCE_PROPERTIES:
            if len(set(closure.objects(source, predicate))) != 1:
                raise ValueError(f"Lifecycle citation must have one {predicate}: {source}")
    graph += reviewed
    return terms, new_sources


def withhold_unsupported_flows(graph):
    with (HERE / "flow-dispositions.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        triple = (
            DSBP[f"value-stream-process/{row['subject']}"],
            DSBP[row["predicate"]],
            DSBP[f"value-stream-process/{row['object']}"],
        )
        if row["status"] != "withheld" or row["decision"] != "DSBP-DEC-0158" or triple not in graph:
            raise ValueError(f"Unknown or already applied Lifecycle flow disposition: {row}")
        graph.remove(triple)


def build():
    outputs = b57.build()
    graph = Graph().parse(data=outputs["module"], format="turtle")
    reviewed = Graph().parse(HERE / "reviewed-lifecycle.ttl")
    closure = Graph()
    manifest = json.loads(outputs["manifest"])
    for name in DEPENDENCIES:
        path = ROOT / "ontology" / name / f"{name}.ttl"
        closure.parse(path)
        manifest["requires"].setdefault(name, {
            "path": str(path.relative_to(ROOT.parent)),
            "version": "working module; pin the exact package at release",
        })
    terms, new_sources = apply_reviewed_annotations(graph, reviewed, closure)
    otc = DSBP["stream/order-to-cash"]
    note = Graph().parse(HERE / "reviewed-order-to-cash-note.ttl")
    value = note.value(otc, SKOS.note, any=False)
    if len(note) != 1 or value is None:
        raise ValueError("Expected exactly the reviewed Order to Cash editorial note")
    graph.set((otc, SKOS.note, value))
    withhold_unsupported_flows(graph)
    module = graph.serialize(format="turtle")
    manifest["decisions"].extend(f"DSBP-DEC-{number:04d}" for number in range(146, 150))
    manifest["evidence"] = (
        "Evidence class I. Order to Cash and Commercial Hydrocarbon Lifecycle definitions use reviewed public evidence. "
        "Each value-stream process realizes retained core processes. Public evidence varies by target."
    )
    del manifest["owed"]["definition-review"]
    manifest["decisions"].append("DSBP-DEC-0158")
    manifest["triples"] = len(graph)
    manifest["files"]["value-stream.ttl"] = hashlib.sha256(module.encode("utf-8")).hexdigest()
    approved = set(outputs["approved"].splitlines()) | {str(item) for item in terms | new_sources}
    return {
        "module": module,
        "manifest": json.dumps(manifest, indent=2) + "\n",
        "map": revised_map(outputs["map"], {str(term) for term in terms}),
        "approved": "".join(f"{item}\n" for item in sorted(approved)),
        "changelog": outputs["changelog"] + (
            "- Batch B58: Apply the reviewed Commercial Hydrocarbon Lifecycle definitions and public sources. "
            "Withhold three unsupported inherited flow assertions under DSBP-DEC-0158. "
            "See `batches/B58-commercial-hydrocarbon-lifecycle/flow-dispositions.csv`.\n"
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path)
    args = parser.parse_args()
    paths = OUT if args.out_dir is None else {
        key: args.out_dir / path.relative_to(ROOT) for key, path in OUT.items()
    }
    b57.b34.write(build(), paths)
