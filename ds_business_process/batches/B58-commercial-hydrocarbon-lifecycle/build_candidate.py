"""Apply the reviewed Commercial Hydrocarbon Lifecycle annotations to B57."""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import subprocess
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, SKOS, XSD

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
DEPENDENCIES = ("core", "data-product", "kpi", "party")
PARTY_BEFORE_BIBLIOGRAPHY_MOVE = "f4083c771d1db0b1b970204032c1cfc15d3c248e"
PRODUCT_LINK_DECISION = "DSBP-DEC-0167"
PRODUCT_SOURCE = URIRef("https://www.omg.org/spec/DPROD/20260601/dprod-ontology.ttl")
PRODUCT_LINKS = {
    DSBP.produces: Literal(
        "Links a Core process or a Value Stream step to a data product that the process or step is designated to produce.",
        lang="en",
    ),
    DSBP.consumes: Literal(
        "Links a Core process or a Value Stream step to a data product declared as an input to that process or step.",
        lang="en",
    ),
}
FLOW_DECISION = "DSBP-DEC-0158"
DEFINITION_REVIEWS = {
    "DSBP-DEC-0146": (
        "stream/commercial-hydrocarbon-lifecycle", "stage/market-strategy-formation",
        "capability/market-intelligence", "capability/supply-trading-strategy", "capability/price-management",
        "capability/deal-capture-contracting", "capability/planning-optimization",
        "value-stream-process/market-intelligence-planning", "value-stream-process/supply-procurement-strategy",
        "value-stream-process/market-price-calculation-validation", "value-stream-process/deal-negotiation-capture",
    ),
    "DSBP-DEC-0147": (
        "stage/execution-operations", "capability/logistics-planning-scheduling",
        "capability/terminal-transport-execution", "capability/product-quality-loss-management",
        "capability/channel-pricing-sales", "value-stream-process/logistics-planning-scheduling",
        "value-stream-process/terminal-transport-operations", "value-stream-process/quality-assessment-blending",
        "value-stream-process/rack-price-setting", "value-stream-process/retail-sales-payment",
    ),
    "DSBP-DEC-0148": (
        "stage/risk-performance-control", "capability/commercial-risk-position-management",
        "capability/settlement-reconciliation", "capability/performance-management-backcasting",
        "value-stream-process/risk-management-position-monitoring",
        "value-stream-process/settlement-post-trade-reconciliation", "value-stream-process/performance-tracking-analysis",
    ),
}
RETAIL = DSBP["value-stream-process/retail-sales-payment"]
OTC = DSBP["stream/order-to-cash"]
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


def revised_map(text, reviews, flows, scopes):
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
        term = URIRef(row["new_iri"])
        if term in reviews:
            if row["status"] not in {"retained", "relabeled", "modified"}:
                raise ValueError(f"Cannot rewrite an inactive term: {row['new_iri']}")
            row["status"] = "modified"
            previous = row["note"].removeprefix("kept as 1.2 has it; ").strip()
            previous = previous.removeprefix("label and definition kept as 1.2 has them; ")
            note = f"Public-evidence definition, scope and provenance under {reviews[term]}."
            if term == RETAIL:
                note = f"B34 definition and scope retained under {reviews[term]}. Citation coverage reviewed."
            elif term == STREAM:
                note += " The review also covers the trigger and outcome."
            row["note"] = ". ".join(filter(None, (previous.rstrip("."), note)))
            if row["new_iri"] in flow_notes:
                row["note"] += " " + flow_notes[row["new_iri"]]
            mapped.add(term)
        elif term == OTC:
            row["note"] += " Lifecycle review references updated in its editorial note under DSBP-DEC-0149 and DSBP-DEC-0158."
        elif row["baseline_iri"] == "https://w3id.org/mpc/ontology/source/value-stream-commercial-lifecycle":
            row["note"] = ("The internal slides and taxonomy remain excluded under DSBP-DEC-0109. "
                           "The Lifecycle definitions use public evidence under DSBP-DEC-0146 to DSBP-DEC-0149.")
        if term in scopes:
            row["note"] += f" Scope qualified under {scopes[term]}."
        if term in PRODUCT_LINKS:
            row["status"] = "modified"
            row["note"] = f"Allows both process placements under {PRODUCT_LINK_DECISION}. Data Product shapes check endpoints."
        writer.writerow(row)
    if mapped != reviews.keys():
        raise ValueError(f"Lifecycle terms missing from the migration map: {sorted(reviews.keys() - mapped)}")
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
            values = set(reviewed.objects(term, predicate))
            if len(values) != 1:
                raise ValueError(f"Expected one reviewed value for {predicate} on {term}")
            value = next(iter(values))
            if not isinstance(value, Literal) or not str(value).strip():
                raise ValueError(f"Expected non-empty annotation text for {predicate} on {term}")
            if predicate in {DSBP.trigger, DSBP.outcome}:
                if value.datatype != XSD.string:
                    raise ValueError(f"Expected xsd:string for {predicate} on {term}")
            elif value.language != "en":
                raise ValueError(f"Expected English annotation text for {predicate} on {term}")
        for predicate in allowed:
            graph.remove((term, predicate, None))
    citations = set(reviewed.objects(None, DCTERMS.source))
    if new_sources - citations or len(citations) != 36:
        raise ValueError("The reviewed citations are incomplete or contain unused source records")
    for source in new_sources:
        if not isinstance(source, URIRef) or not str(source).startswith(("https://", "http://")):
            raise ValueError(f"Lifecycle source must use a public URL: {source}")
        if str(source).split("/")[2] in {"w3id.org", "apqc.org", "www.apqc.org"}:
            raise ValueError(f"Lifecycle source must cite the publisher's document: {source}")
        if (source, None, None) in graph or (source, None, None) in dependencies:
            raise ValueError(f"Lifecycle source is already owned: {source}")
        if set(reviewed.objects(source, RDF.type)) != {DCTERMS.BibliographicResource}:
            raise ValueError(f"Unexpected source type: {source}")
        if set(reviewed.predicates(source)) - (SOURCE_PROPERTIES | {RDF.type, DCTERMS.issued}):
            raise ValueError(f"Unexpected source properties: {source}")
        for predicate in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion):
            value = reviewed.value(source, predicate, any=False)
            if not isinstance(value, Literal) or value.language != "en" or not str(value).strip():
                raise ValueError(f"Lifecycle source must have English {predicate}: {source}")
        for predicate in (DSBP.accessDate, DCTERMS.issued):
            value = reviewed.value(source, predicate, any=False)
            if predicate == DCTERMS.issued and value is None:
                continue
            if not isinstance(value, Literal) or value.datatype != XSD.date or value.toPython() == value:
                raise ValueError(f"Lifecycle source must have a valid date for {predicate}: {source}")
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


def apply_scope_amendments(graph):
    with (HERE / "scope-amendments.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    decisions = {}
    for row in rows:
        term = URIRef(row["term"])
        if term in decisions or row["decision"] not in {"DSBP-DEC-0159", "DSBP-DEC-0160"}:
            raise ValueError(f"Invalid scope amendment on {term}")
        before = set(graph.objects(term, SKOS.scopeNote))
        if before != {Literal(row["previous_scope"], lang="en")} or not row["scope"].strip():
            raise ValueError(f"The prior scope does not match the reviewed amendment on {term}")
        graph.set((term, SKOS.scopeNote, Literal(row["scope"], lang="en")))
        decisions[term] = row["decision"]
    if len(decisions) != 11:
        raise ValueError("The reviewed scope amendments must cover the eleven approved terms")
    graph.add((DSBP["stage/execution-operations"], DCTERMS.source,
               URIRef("https://www.ecfr.gov/current/title-40/section-1090.1310")))
    return decisions


def definition_decisions(terms):
    reviews = {DSBP[term]: decision for decision, names in DEFINITION_REVIEWS.items() for term in names}
    if reviews.keys() != terms:
        raise ValueError("Lifecycle approvals do not cover the inherited stream, stages, capabilities and processes")
    return reviews


def build():
    outputs = b57.build()
    graph = Graph().parse(data=outputs["module"], format="turtle")
    reviewed = Graph().parse(HERE / "reviewed-lifecycle.ttl")
    closure = Graph()
    manifest = json.loads(outputs["manifest"])
    for name in DEPENDENCIES:
        path = ROOT / "ontology" / name / f"{name}.ttl"
        relative_path = path.relative_to(ROOT.parent).as_posix()
        if name == "party":
            # Rebuild the historical output before Party acquired this bibliography in B225.
            historical = subprocess.check_output(
                ["git", "--no-replace-objects", "show",
                 f"{PARTY_BEFORE_BIBLIOGRAPHY_MOVE}:{relative_path}"],
                cwd=ROOT.parent,
            )
            closure.parse(data=historical, format="turtle")
        else:
            closure.parse(path)
        manifest["requires"].setdefault(name, {
            "path": relative_path,
            "version": "working module; pin the exact package at release",
            "purpose": "public source records",
        })
    terms, new_sources = apply_reviewed_annotations(graph, reviewed, closure)
    reviews = definition_decisions(terms)
    scopes = apply_scope_amendments(graph)
    otc = OTC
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
    if (PRODUCT_SOURCE, RDF.type, DCTERMS.BibliographicResource) not in closure:
        raise ValueError("Data Product must supply the DPROD bibliography record.")
    for predicate, definition in PRODUCT_LINKS.items():
        graph.remove((predicate, RDFS.domain, None))
        graph.remove((predicate, RDFS.range, None))
        graph.set((predicate, SKOS.definition, definition))
        graph.add((predicate, DCTERMS.source, PRODUCT_SOURCE))
    graph.add((DSBP.measure, RDFS.range, DSBP.MeasureDefinition))
    module = graph.serialize(format="turtle")
    manifest["decisions"].extend(f"DSBP-DEC-{number:04d}" for number in range(146, 150))
    manifest["evidence"] = (
        "Evidence class I. Order to Cash and Commercial Hydrocarbon Lifecycle definitions use reviewed public evidence. "
        "Each value-stream process realizes retained core processes. Public evidence varies by target."
    )
    del manifest["owed"]["definition-review"]
    manifest["owed"]["kpi"] = ("KPI supplies the measure range and bibliography. Reconnect eligible measure "
                                "links in the separate KPI relationship batch. Turnaround cost stays held.")
    manifest["decisions"].extend((FLOW_DECISION, "DSBP-DEC-0159", "DSBP-DEC-0160", PRODUCT_LINK_DECISION, "DSBP-DEC-0176"))
    manifest["owed"]["data-product"] = (
        "Review the inherited production and consumption assertions and the twelve scope notes that name a product."
    )
    manifest["triples"] = len(graph)
    manifest["files"]["value-stream.ttl"] = hashlib.sha256(module.encode("utf-8")).hexdigest()
    approved = set(outputs["approved"].splitlines()) | {str(item) for item in terms | new_sources | PRODUCT_LINKS.keys()}
    return {
        "module": module,
        "manifest": json.dumps(manifest, indent=2) + "\n",
        "map": revised_map(outputs["map"], reviews, flows, scopes),
        "flows": flow_text,
        "approved": "".join(f"{item}\n" for item in sorted(approved)),
        "changelog": outputs["changelog"] + (
            "- Batch B58: Apply the reviewed Commercial Hydrocarbon Lifecycle definitions and public sources. "
            "Withhold three unsupported inherited flow assertions under DSBP-DEC-0158. "
            "See `migration/value-stream-flow-map.csv`.\n"
            "- Clarify the scope of selected public citations and name the bibliography dependencies (DSBP-DEC-0159). "
            "Use neutral wording for five cited company cases (DSBP-DEC-0160).\n"
            "- Validate the two data product links by their declared endpoint shapes (DSBP-DEC-0167).\n"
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
