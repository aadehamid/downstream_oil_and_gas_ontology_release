"""Verify the selected RDF package can round-trip through the Delta row format locally."""

import argparse
import json
from pathlib import Path

from load_fuseki import release_dataset


def rehearse(bundle, index, *, preview=False):
    dataset, commit, rdfstore = release_dataset(bundle, index, preview=preview)
    rows = rdfstore.to_rows(dataset)
    recovered = rdfstore.from_rows(rows)
    equal, comparison = rdfstore.compare(dataset, recovered)
    report = {
        "source_commit": commit,
        "preview": preview,
        "mode": "offline-delta-row-rehearsal",
        "columns": list(rdfstore.COLUMNS),
        "row_count": len(rows),
        "comparison": comparison,
    }
    return equal and len(rows) == len(dataset), report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        passed, report = rehearse(args.release_tree, args.index, preview=args.preview)
    except (OSError, KeyError, ValueError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(report, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
