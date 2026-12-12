"""Trace predecessor source assignments through the module maps and saved Q44b answer."""

from collections import defaultdict
import csv
from io import StringIO
from pathlib import Path
import sys

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF

BATCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BATCH.parent / "B66-release-file-map"))
try:
    from build_files_map import BASELINE, PROJECT, REPO, baseline_git, committed_blob, verify_commit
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
MAP_FIELDS = ("baseline_iri", "new_iri", "status", "note")
IDENTITY_FIELDS = ("baseline_iri", "new_iri", "status", "basis")
ANSWER_FIELDS = ("source", "tier", "rank")
FIELDS = (
    "predecessor_source", "predecessor_tier", "mapping_file", "mapping_status",
    "mapped_source", "citation_status", "recorded_tier", "recorded_rank",
)


def read_rows(stream, name, schemas, key):
    reader = csv.DictReader(stream, strict=True)
    if tuple(reader.fieldnames or ()) not in schemas:
        raise ValueError(f"Unexpected columns in {name}")
    rows = []
    seen = set()
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Wrong row width in {name} at line {reader.line_num}")
        identity = tuple(row[field] for field in key)
        if not identity[0] or identity in seen:
            raise ValueError(f"Empty or repeated key in {name} at line {reader.line_num}")
        seen.add(identity)
        rows.append(row)
    if not rows:
        raise ValueError(f"No rows in {name}")
    return rows


def saved_answer(path=ANSWER):
    with path.open(encoding="utf-8", newline="") as stream:
        return read_rows(stream, path.name, (ANSWER_FIELDS,), ANSWER_FIELDS)


def supplemental_rows(path=IDENTITIES):
    with path.open(encoding="utf-8", newline="") as stream:
        return read_rows(stream, path.name, (IDENTITY_FIELDS,), ("baseline_iri",))


def frozen_rows(table, graph):
    """Verify the mapping table against the actual published tier and type triples."""
    rows = read_rows(StringIO(table, newline=""), "source-tiers.csv", (("source", "tier"),), ("source",))
    expected = Graph()
    for row in rows:
        source = URIRef(row["source"])
        if row["tier"] not in OLD_TIERS:
            raise ValueError(f"Unknown predecessor tier for {source}")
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
            if target and target in citations:
                for tier, rank in citations[target]:
                    yield old_source, old_tier, filename, status, target, "cited", tier, rank
            else:
                citation_status = "no identity mapping" if not filename else "no citation in replay"
                yield old_source, old_tier, filename, status, target, citation_status, "", ""


def input_maps():
    for path in sorted((PROJECT / "migration").glob("*-map.csv")):
        if path.name == "value-stream-flow-map.csv":
            continue
        with path.open(encoding="utf-8", newline="") as stream:
            yield path.name, read_rows(
                stream, path.name, (MAP_FIELDS, (*MAP_FIELDS, "reference_successor")), ("baseline_iri",),
            )
    yield IDENTITIES.name, supplemental_rows()


def predecessor_rows():
    verify_commit(REPO, BASELINE)
    table = committed_blob(REPO, BASELINE, f"{OLD_AUTHORITY}/source-tiers.csv").decode("utf-8")
    graph = committed_blob(REPO, BASELINE, f"{OLD_AUTHORITY}/source-tiers.ttl")
    return frozen_rows(table, graph)


def main():
    report = list(trace(predecessor_rows(), input_maps(), saved_answer()))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(report)


if __name__ == "__main__":
    main()
