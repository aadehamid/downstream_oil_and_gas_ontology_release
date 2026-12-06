"""Validate all selected module graphs together against their packaged SHACL shapes."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys

from rdflib import Graph

import build_index

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/ontology/scripts"))
import check_shapes  # noqa: E402


def check(release_tree, index_path, *, allow_preview=False):
    index = build_index.verify_reviewed_index(release_tree, index_path, allow_preview=allow_preview)
    if set(index["modules"]) != build_index.MODULES:
        raise ValueError("Combined SHACL requires the complete reference package selection.")

    data = Graph()
    shapes = Graph()
    for row in index["inputs"]:
        shape = index["packageRecords"][row["module"]]["shapes"]
        for graph, record in ((data, row), (shapes, shape)):
            content = build_index.read_package_file(release_tree, record["path"])
            if sha256(content).hexdigest() != record["sha256"]:
                raise ValueError(f"Package file changed during validation: {record['path']}")
            graph.parse(data=content, format="turtle")
    findings = check_shapes.results(data, shapes)
    if findings:
        raise ValueError("Combined SHACL:\n" + "\n".join(check_shapes.describe(row) for row in findings))
    print(f"Combined SHACL passed for {len(index['modules'])} modules on {index['commit']}.", flush=True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        check(args.release_tree.resolve(), args.index, allow_preview=args.preview)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
