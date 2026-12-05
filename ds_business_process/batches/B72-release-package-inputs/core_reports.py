"""Build and verify the neutral Core's downloadable fact and count reports."""

from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF

DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
DCAT = Namespace("http://www.w3.org/ns/dcat#")
MEDIA_TYPES = {"canonical-facts.csv": "text/csv", "counts.json": "application/json"}
COLUMNS = (
    "fact_iri", "subject_iri", "predicate_iri", "object_iri", "evidence_basis_iri",
    "evidence_source_iris", "citation_iris",
)


def fact_rows(graph):
    for fact in sorted(set(graph.subjects(RDF.type, DSBP.CanonicalFact)), key=str):
        endpoints = [graph.value(fact, predicate, any=False) for predicate in
                     (DSBP.factSubject, DSBP.factPredicate, DSBP.factObject)]
        basis = graph.value(fact, DSBP.evidenceBasis, any=False)
        if not all(isinstance(term, URIRef) for term in (fact, *endpoints, basis)):
            raise ValueError(f"{fact}: Core fact report requires IRIs for the fact, endpoints and evidence basis.")
        if tuple(endpoints) not in graph:
            raise ValueError(f"{fact}: the direct relationship recorded by the fact is missing.")
        groups = [sorted(set(graph.objects(fact, predicate)), key=str)
                  for predicate in (DSBP.evidenceSource, DCTERMS.source)]
        if any(not group or not all(isinstance(term, URIRef) for term in group) for group in groups):
            raise ValueError(f"{fact}: Core fact report requires evidence source IRIs and citation IRIs.")
        yield dict(zip(COLUMNS, (fact, *endpoints, basis, *groups)))


def report_bytes(graph):
    rows = list(fact_rows(graph))
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, **{key: json.dumps(list(map(str, row[key])), ensure_ascii=False)
                                   for key in ("evidence_source_iris", "citation_iris")}})
    processes = set(graph.subjects(DSBP.taxonomyLevel, None))
    retired = sum((process, OWL.deprecated, Literal(True)) in graph for process in processes)
    counts = {
        "process_concepts": len(processes),
        "deprecated_process_concepts": retired,
        "canonical_facts": len(rows),
        "canonical_facts_by_predicate": dict(Counter(str(row["predicate_iri"]) for row in rows)),
        "canonical_fact_evidence_sources": len({source for row in rows for source in row["evidence_source_iris"]}),
    }
    return {
        "canonical-facts.csv": output.getvalue().encode("utf-8"),
        "counts.json": (json.dumps(counts, indent=2, sort_keys=True) + "\n").encode("utf-8"),
    }


def catalog_statements(catalog, manifest):
    dataset = URIRef(manifest["version_iri"])
    if (dataset, RDF.type, DCAT.Dataset) not in catalog:
        raise ValueError("The Core catalog has no dataset matching its versioned package.")
    family = manifest["ontology_iri"]
    version = manifest["version"]
    rights = [(predicate, term) for predicate in (DCTERMS.rights, DCTERMS.license)
              for term in catalog.objects(dataset, predicate)]
    ontology_distribution = URIRef(f"{family}/releases/{version}/core.ttl")
    references = tuple(catalog.objects(ontology_distribution, DCTERMS.references))
    for name, media_type in MEDIA_TYPES.items():
        distribution = URIRef(f"{family}/releases/{version}/{name}")
        yield (dataset, DCAT.distribution, distribution)
        yield (distribution, RDF.type, DCAT.Distribution)
        yield (distribution, DCAT.downloadURL, distribution)
        yield (distribution, DCAT.mediaType, Literal(media_type))
        for predicate, term in rights:
            yield (distribution, predicate, term)
        for reference in references:
            yield (distribution, DCTERMS.references, reference)


def write_reports(folder: Path):
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    graph = Graph().parse(folder / "core.ttl")
    for name, contents in report_bytes(graph).items():
        (folder / name).write_bytes(contents)
        manifest["files"][name] = sha256(contents).hexdigest()
    catalog_path = folder / "catalog.ttl"
    catalog = Graph().parse(catalog_path)
    for triple in catalog_statements(catalog, manifest):
        catalog.add(triple)
    catalog.serialize(catalog_path, format="turtle")
    manifest["files"]["catalog.ttl"] = sha256(catalog_path.read_bytes()).hexdigest()
    manifest["files"] = dict(sorted(manifest["files"].items()))
    manifest_path.write_bytes((json.dumps(manifest, indent=2) + "\n").encode("utf-8"))


def verify_reports(graph, catalog, manifest, read_file):
    reported = MEDIA_TYPES.keys() & manifest["files"].keys()
    if not reported:
        return
    if reported != MEDIA_TYPES.keys():
        raise ValueError("The Core manifest must list both current graph-derived reports.")
    for name, expected in report_bytes(graph).items():
        if read_file(name) != expected:
            raise ValueError(f"Core report {name} differs from the packaged ontology graph.")
    for triple in catalog_statements(catalog, manifest):
        if triple not in catalog:
            raise ValueError(f"The Core catalog omits an expected report statement: {triple}.")
