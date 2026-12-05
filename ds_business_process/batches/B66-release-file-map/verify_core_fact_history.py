"""Verify and optionally export the internal trace from the predecessor's published Core facts."""

from argparse import ArgumentParser
from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from build_files_map import BASELINE, PROJECT, REPO, baseline_git

OLD_FACT = "https://w3id.org/mpc/ontology/fact/"
CORE_RELEASE = "business_architecture/ontology/releases/core/2.4.0"
SOURCE_TABLE = "business_architecture/ontology/step4/canonical-facts.csv"
FIELDS = ("subject", "predicate", "object", "mention_count", "row_ids", "raw_verbs", "notes")
DISPOSITION_FIELDS = ("baseline_iri", "new_iri", "status", "note")


def rows_for_history(contents, fact_map):
    reader = csv.DictReader(StringIO(contents.decode("utf-8"), newline=""))
    if reader.fieldnames != list(FIELDS):
        raise ValueError("The predecessor fact table has unexpected columns.")
    mappings = [row for row in fact_map if row["baseline_iri"].startswith(OLD_FACT)]
    counts = Counter(row["baseline_iri"] for row in mappings)
    duplicates = sorted(iri for iri, count in counts.items() if count != 1)
    if duplicates:
        raise ValueError(f"Repeated predecessor fact mappings: {', '.join(duplicates)}")
    by_iri = {row["baseline_iri"]: row for row in mappings}
    result = []
    for row in reader:
        if any(value is None for value in row.values()) or None in row:
            raise ValueError(f"Incomplete predecessor row {reader.line_num}.")
        predicate = row["predicate"].removeprefix("core:")
        iri = f"{OLD_FACT}{row['subject']}--{predicate}--{row['object']}"
        mapping = by_iri.pop(iri, None)
        if mapping is None:
            raise ValueError(f"Missing unique disposition for predecessor row {reader.line_num}: {iri}.")
        result.append({**row, **{field: mapping[field] for field in DISPOSITION_FIELDS}})
    if by_iri:
        raise ValueError(f"Dispositions with no predecessor fact row: {', '.join(sorted(by_iri))}")
    return result


def verify():
    def read(path):
        return baseline_git(REPO, "show", f"{BASELINE}:{path}")

    manifest = json.loads(read(f"{CORE_RELEASE}/manifest.json"))
    facts = read(f"{CORE_RELEASE}/canonical-facts.csv")
    counts = read(f"{CORE_RELEASE}/counts.json")
    digests = {"canonical-facts.csv": sha256(facts).hexdigest(), "counts.json": sha256(counts).hexdigest()}
    if any(manifest["files"].get(name) != digest for name, digest in digests.items()):
        raise ValueError("The predecessor fact and count files must match the published manifest.")
    if read(SOURCE_TABLE) != facts:
        raise ValueError("The predecessor's source and published fact tables differ.")
    with (PROJECT / "migration/core-fact-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = rows_for_history(facts, csv.DictReader(stream))
    if len(rows) != json.loads(counts)["canonical facts"]:
        raise ValueError("The published predecessor fact count differs from the joined row count.")
    return rows, digests


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="optional new CSV for the internal migration audit")
    args = parser.parse_args()
    try:
        rows, digests = verify()
        if args.out:
            with args.out.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=(*FIELDS, *DISPOSITION_FIELDS), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
    print(f"{len(rows)} predecessor fact rows have exactly one disposition at baseline {BASELINE}.")
    for name, digest in digests.items():
        print(f"{name}: {digest}")
