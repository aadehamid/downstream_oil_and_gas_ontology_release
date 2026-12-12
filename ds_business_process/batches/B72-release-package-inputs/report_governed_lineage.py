"""Join recorded measure lineage to reviewed, dated governance evidence offline."""

from argparse import ArgumentParser
from collections import defaultdict, deque
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

import pyoxigraph as ox
from rdflib import Graph, Namespace
from rdflib.namespace import PROV

from build_index import document_bytes, read_operator_file
from load_fuseki import release_dataset
from run_indexed_projection import committed_files
from technical_rdf_stores import read_technical_dataset

PREPARATION = "ds_business_process/regression/preparations/q47a-observed-technical-impact.rq"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
GOVERNANCE_PREDICATES = (
    "http://purl.org/dc/terms/accessRights",
    "http://www.w3.org/ns/dcat#theme",
    "http://www.w3.org/ns/odrl/2/hasPolicy",
)


def calendar_date(value):
    if isinstance(value, str):
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return parsed
    raise ValueError("Use a date in YYYY-MM-DD format.")


def active_rows(document, family, fields, as_of):
    rows = document.get(family)
    if not isinstance(rows, list):
        raise ValueError(f"Supply a list of reviewed {family}.")
    for row in rows:
        if (not isinstance(row, dict) or not fields <= row.keys()
                or row.keys() - fields - {"valid_until"}):
            raise ValueError(f"Invalid fields in {family}.")
        start = calendar_date(row["valid_from"])
        end = calendar_date(row["valid_until"]) if "valid_until" in row else None
        if end is not None and start >= end:
            raise ValueError(f"The end of a {family} validity interval must follow its start.")
        for field in fields - {"valid_from"}:
            if not isinstance(row[field], str):
                raise ValueError(f"Invalid {field} in {family}.")
            # Use the RDF library's absolute IRI validation.
            ox.NamedNode(row[field])
        if start <= as_of and (end is None or as_of < end):
            yield row


def governance_records(document):
    if not isinstance(document, dict) or set(document) != {"as_of", "mappings", "statements"}:
        raise ValueError("Supply as_of, mappings and statements in the reviewed governance file.")
    as_of = calendar_date(document["as_of"])
    mappings = defaultdict(set)
    for row in active_rows(document, "mappings", {"source", "target", "valid_from"}, as_of):
        mappings[row["source"]].add(row["target"])
    statements = defaultdict(list)
    fields = {"target", "predicate", "value", "evidence", "valid_from"}
    for row in active_rows(document, "statements", fields, as_of):
        if row["predicate"] not in GOVERNANCE_PREDICATES:
            raise ValueError("Use an access-rights, theme or policy predicate.")
        statements[row["target"]].append(row)
    return mappings, statements


def paths_from(graph, output):
    """Find one shortest, reproducible witness for each reachable version."""
    paths = {output: (output,)}
    frontier = deque([output])
    while frontier:
        version = frontier.popleft()
        for source in sorted(graph.objects(version, PROV.wasDerivedFrom)):
            if source not in paths:
                paths[source] = (*paths[version], source)
                frontier.append(source)
    return paths


def source_row(report, measure, asset, source, path, mappings, statements):
    targets = sorted(mappings[str(source)])
    matched = statements[targets[0]] if len(targets) == 1 else []
    if not targets:
        status = "unmapped"
    elif len(targets) > 1:
        status = "ambiguous_mapping"
    elif not matched:
        status = "no_active_statement"
    else:
        status = "source_evidence"
    return {
        "report": str(report),
        "measure": str(measure),
        "asset": str(asset),
        "version_path": list(map(str, path)),
        "subject": str(source),
        "status": status,
        "mapped_targets": targets,
        "governance_statements": matched,
    }


def report_rows(prepared, mappings, statements):
    for report, measure in sorted(prepared.subject_objects(DS.reportsMeasure)):
        for output in sorted(prepared.objects(report, DS.reportedVersion)):
            paths = paths_from(prepared, output)
            for version in sorted(paths.keys() - {output}):
                for asset in sorted(prepared.objects(version, DS.versionOf)):
                    for source in sorted({asset, *prepared.objects(asset, DS.standsFor)}):
                        yield source_row(report, measure, asset, source, paths[version], mappings, statements)


def run(bundle, index, technical, technical_sha256, governance_file, governance_sha256, *, preview=False):
    raw = read_operator_file(governance_file)
    if sha256(raw).hexdigest() != governance_sha256:
        raise ValueError("The governance file differs from its reviewed SHA-256.")
    governance = json.loads(raw)
    mappings, statements = governance_records(governance)
    reference, commit, rdfstore = release_dataset(bundle, index, preview=preview)
    deployment = read_technical_dataset(technical, technical_sha256, reference, commit, rdfstore)
    programs = committed_files(commit, (PREPARATION,))
    triples = (ox.Triple(quad.subject, quad.predicate, quad.object) for graph in (reference, deployment)
               for quad in graph)
    data = Graph().parse(data=ox.serialize(triples, format=ox.RdfFormat.N_TRIPLES), format="nt")
    prepared = data.query(programs[PREPARATION].decode("utf-8")).graph
    return {
        "source_commit": commit,
        "reference_sha256": rdfstore.dataset_hash(reference),
        "technical_sha256": technical_sha256,
        "governance_sha256": governance_sha256,
        "as_of": governance["as_of"],
        "preview": preview,
        "rows": list(report_rows(prepared, mappings, statements)),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--technical", type=Path, required=True)
    parser.add_argument("--technical-sha256", required=True)
    parser.add_argument("--governance", type=Path, required=True)
    parser.add_argument("--governance-sha256", required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        report = run(args.release_tree, args.index, args.technical, args.technical_sha256,
                     args.governance, args.governance_sha256, preview=args.preview)
    except (OSError, ValueError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(document_bytes(report).decode("utf-8"), end="")


if __name__ == "__main__":
    main()
