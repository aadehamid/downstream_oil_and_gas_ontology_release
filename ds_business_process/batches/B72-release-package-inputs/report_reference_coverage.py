"""Report process link coverage from the verified reference packages."""

from argparse import ArgumentParser
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, SKOS

from build_index import MODULES, MODULE_NAMESPACE, document_bytes, verify_reviewed_index
from load_fuseki import verified_bytes
from run_indexed_projection import committed_files

DS = Namespace("https://w3id.org/ds-bp/ontology/")
CORE = URIRef(f"{MODULE_NAMESPACE}core")
ANCHOR = DS["concept-kind/structural-anchor"]
QUERY_DIRECTORY = "ds_business_process/regression/queries/"
LINKS = {
    "responsibility": "q03a-raci.rq",
    "system_capability": "q06a-systems-for-process.rq",
    "data_product": "q07a-process-data-products.rq",
    "office_lane": "q09a-lane-processes.rq",
    "value_stream": "q10b-value-stream-processes.rq",
    "measure": "q33b-measure-of-process.rq",
}


def active_processes(core, branch=None):
    processes = {
        node for node in core.subjects(SKOS.inScheme, CORE)
        if (isinstance(node, URIRef) and (node, RDF.type, SKOS.Concept) in core
            and (node, DS.taxonomyLevel, None) in core
            and (node, DS.conceptKind, ANCHOR) not in core
            and (node, OWL.deprecated, Literal(True)) not in core)
    }
    if branch is not None:
        root = URIRef(branch)
        if root not in processes and (root, DS.conceptKind, ANCHOR) not in core:
            raise ValueError("Select a process or structural anchor in the indexed Core graph.")
        processes &= set(core.transitive_subjects(SKOS.broader, root))
        if not processes:
            raise ValueError("The selected branch has no active processes.")
    return processes


def coverage(core, reference, programs, branch=None):
    processes = active_processes(core, branch)
    if not processes:
        raise ValueError("The indexed Core graph has no active processes.")
    categories = {}
    with_any_link = set()
    for kind, name in LINKS.items():
        query = programs[QUERY_DIRECTORY + name].decode("utf-8")
        covered = {row.process for row in reference.query(query)} & processes
        with_any_link |= covered
        categories[kind] = {"with_link": len(covered), "without_link": sorted(map(str, processes - covered))}
    return {
        "branch": branch,
        "processes": len(processes),
        "links": categories,
        "without_any_link": sorted(map(str, processes - with_any_link)),
    }


def run(bundle, index, *, branch=None, preview=False):
    selection = verify_reviewed_index(bundle, index, allow_preview=preview)
    if set(selection["modules"]) != MODULES or ("preview" in selection) != preview:
        raise ValueError("Select a complete index and use --preview only for a marked preview.")
    reference = Graph()
    for row in selection["inputs"]:
        iri = f"{MODULE_NAMESPACE}{row['module']}/{row['version']}"
        graph = Graph().parse(data=verified_bytes(bundle, row), format="turtle", publicID=iri)
        if row["module"] == "core":
            core = graph
        reference += graph
    programs = committed_files(selection["commit"], (QUERY_DIRECTORY + name for name in LINKS.values()))
    return {
        "source_commit": selection["commit"],
        "modules": selection["modules"],
        "preview": preview,
        **coverage(core, reference, programs, branch),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--branch", metavar="PROCESS_IRI")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        result = run(args.release_tree, args.index, branch=args.branch, preview=args.preview)
    except (OSError, SyntaxError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(document_bytes(result).decode("utf-8"), end="")


if __name__ == "__main__":
    main()
