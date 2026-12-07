"""Trace frozen label decisions to current roles without copying their label text."""

import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import runpy

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
FILES_MAP = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
REPO, BASELINE = FILES_MAP["REPO"], FILES_MAP["BASELINE"]
ORIGINAL_DIR = "business_architecture/ontology/step4/label-report/"
LABEL_FILES = (
    "label-dispositions-v1.csv", "label-dispositions-v1.1.csv",
    "label-dispositions-v1.2.csv", "new-label-review-batch.csv",
)
HISTORICAL_FILES = ("README.md", *LABEL_FILES)
OLD_PROCESSES = "https://w3id.org/mpc/ontology/process/"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
LABEL_ROLES = ((SKOS.prefLabel, "preferred"), (SKOS.altLabel, "alias"), (DS.priorPreferredLabel, "prior"))
TRACE_FIELDS = ("predecessor_path", "data_row", "row_sha256", "target_iri", "label_role")


def original(name):
    return FILES_MAP["committed_blob"](REPO, BASELINE, ORIGINAL_DIR + name)


def label_rows(name):
    blob = original(name).decode("utf-8")
    reader = csv.DictReader(StringIO(blob, newline=""))
    rows = list(reader)
    if not rows or any(
        None in row or None in row.values() or not row.get("concept_slug") or not row.get("historical_label")
        for row in rows
    ):
        raise ValueError(f"Invalid predecessor label table: {name}")
    return rows


def trace_rows(name, rows, mapping, graph):
    for ordinal, row in enumerate(rows, 1):
        payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        predecessor = OLD_PROCESSES + row["concept_slug"]
        trace = mapping[predecessor]
        target = trace["new_iri"]
        if not target:
            if trace["status"] != "excluded" or not trace["note"].strip():
                raise ValueError(f"No current process disposition in {name}, row {ordinal}.")
            role = "excluded-process"
        else:
            term = URIRef(target)
            if not (term, SKOS.prefLabel, None) in graph:
                raise ValueError(f"Missing current process in {name}, row {ordinal}.")
            roles = [role for predicate, role in LABEL_ROLES if
                     row["historical_label"] in {str(value) for value in graph.objects(term, predicate)}]
            if len(roles) != 1:
                raise ValueError(f"Expected one verified label role in {name}, row {ordinal}.")
            role, = roles
        yield (ORIGINAL_DIR + name, ordinal, sha256(payload).hexdigest(), target, role)


def build():
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    mapping = {row["baseline_iri"]: row for row in rows}
    if len(mapping) != len(rows):
        raise ValueError("Core process mapping repeats a predecessor identity.")
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(TRACE_FIELDS)
    for name in LABEL_FILES:
        writer.writerows(trace_rows(name, label_rows(name), mapping, graph))
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="Check the checked-in trace without writing it.")
    args = parser.parse_args()
    expected = build()
    path = HERE / "label-trace.csv"
    if args.verify:
        if path.read_bytes() != expected.encode("utf-8"):
            parser.exit(1, "The historical label trace differs from the current Core.\n")
        print("The historical label trace matches the current Core.")
    else:
        print(expected, end="")


if __name__ == "__main__":
    main()
