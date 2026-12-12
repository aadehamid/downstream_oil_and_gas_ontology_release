"""Verify the selected RDF package can round-trip through the Delta row format locally."""

import argparse
import json
from pathlib import Path

from load_fuseki import append_model_dataset, release_dataset


def rehearse(bundle, index, *, preview=False, model_dataset=None, model_sha256=None):
    dataset, commit, rdfstore = release_dataset(bundle, index, preview=preview)
    dataset = append_model_dataset(dataset, rdfstore, model_dataset, model_sha256)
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
    if model_dataset is not None:
        report["model_dataset_sha256"] = model_sha256
    return equal and len(rows) == len(dataset), report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--model-dataset", type=Path)
    parser.add_argument("--model-sha256")
    args = parser.parse_args()
    try:
        passed, report = rehearse(args.release_tree, args.index, preview=args.preview,
                                  model_dataset=args.model_dataset, model_sha256=args.model_sha256)
    except (OSError, KeyError, ValueError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(report, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
