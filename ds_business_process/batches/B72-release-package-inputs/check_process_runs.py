"""Validate a selected deployment process-run graph against the indexed Core package."""

from argparse import ArgumentParser
from pathlib import Path
import sys

from rdflib import URIRef
from rdflib.namespace import PROV, RDF, SKOS

import build_index
from check_combined_shapes import check_shapes
from derived_projection_inputs import read_graph, verified_graph


PROJECT = Path(__file__).resolve().parents[2]
CORE_SCHEME = URIRef(f"{build_index.MODULE_NAMESPACE}core")
CORE_PROCESS = "https://w3id.org/ds-bp/ontology/process/"
SHAPES = PROJECT / "profiles/process-run/run-shapes.ttl"


def validation_graph(core, deployment):
    """Keep the authority for Core scheme membership and process kinds in the package."""
    members = set(core.subjects(SKOS.inScheme, CORE_SCHEME)) | {CORE_SCHEME}
    if ((None, SKOS.inScheme, CORE_SCHEME) in deployment
            or any(s in members or (isinstance(s, URIRef) and s.startswith(CORE_PROCESS))
                   for s in deployment.subjects())):
        raise ValueError("The deployment graph asserts facts about Core identifiers or Core scheme membership.")
    if not any(deployment.subjects(RDF.type, PROV.Activity)):
        raise ValueError("The selected deployment graph has no explicitly typed process-run activity.")
    return core + deployment


def check(release, index_path, runs, *, preview=False):
    release = build_index.operator_directory(release)
    index = build_index.verify_reviewed_index(release, index_path, allow_preview=preview)
    core = next((row for row in index["inputs"] if row["module"] == "core"), None)
    if core is None:
        raise ValueError("The package selection has no Core module.")
    reference, _ = verified_graph(release, core)
    runs = build_index.operator_directory(runs.parent) / runs.name
    deployment = read_graph(build_index.read_regular(runs), runs)
    shapes = read_graph(build_index.read_regular(SHAPES), SHAPES)
    findings = check_shapes.results(validation_graph(reference, deployment), shapes)
    if findings:
        raise ValueError("Process-run SHACL:\n" + "\n".join(check_shapes.describe(row) for row in findings))
    print(f"Process-run SHACL passed for {runs.name} with {SHAPES.name} against indexed Core {core['version']} on {index['commit']}.")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--runs", required=True, type=Path)
    parser.add_argument("--preview", action="store_true", help="allow an explicitly marked preview index")
    args = parser.parse_args()
    try:
        check(args.release_tree, args.index, args.runs, preview=args.preview)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
