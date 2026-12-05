"""Apply the reviewed Commercial Hydrocarbon Lifecycle annotations to B57."""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location(
    "b58_b57_build_candidate", HERE.parent / "B57-order-to-cash/build_candidate.py"
)
b57 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b57)
OUT = {**b57.OUT, "flows": ROOT / "migration/value-stream-flow-map.csv"}
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
STREAM = DSBP["stream/commercial-hydrocarbon-lifecycle"]
ANNOTATIONS = {SKOS.definition, SKOS.scopeNote, DCTERMS.source}
STREAM_ANNOTATIONS = ANNOTATIONS | {SKOS.note, DSBP.trigger, DSBP.outcome}
SOURCE_PROPERTIES = {DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DSBP.accessDate}
DEPENDENCIES = ("core", "kpi", "party")
FLOW_DECISION = "DSBP-DEC-0158"
APPROVED_FLOWS = {
    (DSBP["value-stream-process/performance-tracking-analysis"], DSBP.feeds,
     DSBP["value-stream-process/market-intelligence-planning"]):
        "https://jobs.exxonmobil.com/ExxonMobil/job/Kuala-Lumpur-Hindsight-Economist-Engineer-Fede-50088/1409595400/",
    (DSBP["value-stream-process/rack-price-setting"], DSBP.informs,
     DSBP["value-stream-process/risk-management-position-monitoring"]):
        "https://careers.quiktrip.com/QuikTrip/job/Petroleum-Supply-Distribution-Specialist-II/56593-en_US/",
    (DSBP["value-stream-process/settlement-post-trade-reconciliation"], DSBP.loopsTo,
     DSBP["value-stream-process/market-intelligence-planning"]):
        "https://www.isda.org/a/d0DDE/commoditieslifecycleevents-april-25.pdf",
}


def revised_map(text, terms, flows):
    reader = csv.DictReader(io.StringIO(text))
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=reader.fieldnames, lineterminator="\n")
    writer.writeheader()
    mapped = set()
    flow_notes = {
        row["subject"]: f"Withholds the inherited {row['predicate'].rsplit('/', 1)[1]} assertion ({FLOW_DECISION})."
        for row in flows
    }
    for row in reader:
        if row["new_iri"] in terms:
            if row["status"] not in {"retained", "relabeled", "modified"}:
                raise ValueError(f"Cannot rewrite an inactive term: {row['new_iri']}")
            row["status"] = "modified"
            previous = row["note"].removeprefix("kept as 1.2 has it; ").strip()
            note = "Commercial Hydrocarbon Lifecycle public-evidence review (B58)"
            row["note"] = note if previous == "kept as 1.2 has it" else ". ".join(filter(None, (previous, note)))
            if row["new_iri"] in flow_notes:
                row["note"] += ". " + flow_notes[row["new_iri"]]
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


def withhold_unsupported_flows(graph, baseline, term_map, rows):
    mapped = {row["new_iri"]: row["baseline_iri"] for row in term_map if row["new_iri"]}
    old_ns = b57.b34.OLD_NS
    selected = set()
    for row in rows:
        triple = tuple(URIRef(row[key]) for key in ("subject", "predicate", "object"))
        s, p, o = triple
        predecessor = tuple(URIRef(row[key]) for key in ("baseline_subject", "baseline_predicate", "baseline_object"))
        expected_predecessor = mapped.get(str(s)), old_ns[str(p).removeprefix(str(DSBP))], mapped.get(str(o))
        if triple not in APPROVED_FLOWS or triple in selected:
            raise ValueError(f"Unapproved or repeated Lifecycle flow: {triple}")
        if row["primary_source"] != APPROVED_FLOWS[triple] or not row["reason"].strip():
            raise ValueError(f"Invalid Lifecycle flow evidence: {triple}")
        if row["status"] != "withheld" or row["decision"] != FLOW_DECISION:
            raise ValueError(f"Invalid Lifecycle flow disposition: {triple}")
        if tuple(map(str, predecessor)) != tuple(map(str, expected_predecessor)) or predecessor not in baseline:
            raise ValueError(f"Lifecycle flow does not trace to its predecessor: {triple}")
        if triple not in graph:
            raise ValueError(f"Lifecycle flow absent from the candidate: {triple}")
        selected.add(triple)
    if selected != APPROVED_FLOWS.keys():
        raise ValueError("Incomplete Lifecycle flow dispositions")
    for triple in selected:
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
    current_note = str(value).replace(
        "The Commercial Hydrocarbon Lifecycle review is recorded separately in DSBP-DEC-0146 to DSBP-DEC-0149.",
        "The Commercial Hydrocarbon Lifecycle definition review is recorded in DSBP-DEC-0146 to DSBP-DEC-0149. "
        "Its flow dispositions are recorded in DSBP-DEC-0158.",
    )
    graph.set((otc, SKOS.note, Literal(current_note, lang=value.language)))
    flow_text = (HERE / "flow-dispositions.csv").read_text(encoding="utf-8")
    flows = list(csv.DictReader(io.StringIO(flow_text)))
    withhold_unsupported_flows(graph, b57.b34.load_baseline(), csv.DictReader(io.StringIO(outputs["map"])), flows)
    module = graph.serialize(format="turtle")
    manifest["decisions"].extend(f"DSBP-DEC-{number:04d}" for number in range(146, 150))
    manifest["evidence"] = (
        "Evidence class I. Order to Cash and Commercial Hydrocarbon Lifecycle definitions use reviewed public evidence. "
        "Each value-stream process realizes retained core processes. Public evidence varies by target."
    )
    del manifest["owed"]["definition-review"]
    manifest["decisions"].append(FLOW_DECISION)
    manifest["triples"] = len(graph)
    manifest["files"]["value-stream.ttl"] = hashlib.sha256(module.encode("utf-8")).hexdigest()
    approved = set(outputs["approved"].splitlines()) | {str(item) for item in terms | new_sources}
    return {
        "module": module,
        "manifest": json.dumps(manifest, indent=2) + "\n",
        "map": revised_map(outputs["map"], {str(term) for term in terms}, flows),
        "flows": flow_text,
        "approved": "".join(f"{item}\n" for item in sorted(approved)),
        "changelog": outputs["changelog"] + (
            "- Batch B58: Apply the reviewed Commercial Hydrocarbon Lifecycle definitions and public sources. "
            "Withhold three unsupported inherited flow assertions under DSBP-DEC-0158. "
            "See `migration/value-stream-flow-map.csv`.\n"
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
