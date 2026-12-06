"""Trace predecessor source assignments through the module maps and saved Q44b answer."""

from collections import defaultdict
import csv
from pathlib import Path
import sys

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF

BATCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BATCH.parent / "B66-release-file-map"))
try:
    from build_files_map import BASELINE, PROJECT, REPO, committed_blob, verify_commit
finally:
    sys.path.pop(0)

OLD_AUTHORITY = "business_architecture/ontology/authority"
OLD = Namespace("https://w3id.org/mpc/ontology/modules/authority/")
OLD_TIERS = {
    "1": OLD["tier/process-authority"],
    "2": OLD["tier/mpc"],
    "3": OLD["tier/peers"],
    "4": OLD["tier/industry"],
    "5": OLD["tier/framework"],
}
IDENTITIES = BATCH / "source-identity-dispositions.csv"
ANSWER = PROJECT / "regression/answers/q44b-evidence-priority.csv"
FIELDS = (
    "predecessor_source", "predecessor_tier", "mapping_file", "mapping_status",
    "mapped_source", "citation_status", "recorded_tier", "recorded_rank",
)


def frozen_rows(table, graph):
    """Verify the mapping table against the actual published tier and type triples."""
    rows = list(csv.DictReader(table.splitlines()))
    sources = {row["source"] for row in rows}
    if len(sources) != len(rows):
        raise ValueError("Repeated source in the predecessor table")
    expected = Graph()
    for row in rows:
        source = URIRef(row["source"])
        expected.add((source, OLD.evidenceTier, OLD_TIERS[row["tier"]]))
        expected.add((source, RDF.type, DCTERMS.BibliographicResource))
    published = Graph().parse(data=graph, format="turtle")
    if set(published) != set(expected):
        raise ValueError("The predecessor tier graph disagrees with the source table")
    return rows


def trace(rows, maps, answer):
    citations = defaultdict(list)
    for row in answer:
        citations[row["source"]].append((row["tier"], row["rank"]))

    mappings = defaultdict(list)
    for filename, records in maps:
        for row in records:
            mappings[row["baseline_iri"]].append((filename, row["status"], row["new_iri"]))

    for row in rows:
        old_source, old_tier = row["source"], row["tier"]
        for filename, status, target in mappings.get(old_source, [("", "", "")]):
            if target in citations:
                for tier, rank in citations[target]:
                    yield old_source, old_tier, filename, status, target, "cited", tier, rank
            else:
                citation_status = "no identity mapping" if not filename else "no citation in replay"
                yield old_source, old_tier, filename, status, target, citation_status, "", ""


def input_maps():
    for path in sorted((PROJECT / "migration").glob("*-map.csv")):
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            if {"baseline_iri", "new_iri", "status"}.issubset(reader.fieldnames or ()):
                yield path.name, list(reader)
    with IDENTITIES.open(encoding="utf-8", newline="") as stream:
        yield IDENTITIES.name, list(csv.DictReader(stream))


def predecessor_rows():
    verify_commit(REPO, BASELINE)
    table = committed_blob(REPO, BASELINE, f"{OLD_AUTHORITY}/source-tiers.csv").decode("utf-8")
    graph = committed_blob(REPO, BASELINE, f"{OLD_AUTHORITY}/source-tiers.ttl")
    return frozen_rows(table, graph)


def main():
    with ANSWER.open(encoding="utf-8", newline="") as stream:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows(trace(predecessor_rows(), input_maps(), csv.DictReader(stream)))


if __name__ == "__main__":
    main()
