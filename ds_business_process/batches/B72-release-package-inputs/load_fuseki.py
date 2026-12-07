"""Load, compare or clear one verified package selection in a dedicated Fuseki dataset."""

import argparse
from hashlib import sha256
from http.client import HTTPException
import importlib.util
import json
from pathlib import Path, PurePosixPath
from types import ModuleType
from urllib.parse import quote

import pyoxigraph as ox

import build_index
from run_indexed_projection import committed_files

PROJECT = Path(__file__).resolve().parents[2]
SKILL = "skills/rdf-store/scripts/rdfstore.py"
RECEIPT = "ds_business_process/migration/skills-source.json"
ACTIONS = ("load", "check", "reset")
STORE_ERRORS = (OSError, HTTPException, ValueError, SyntaxError, RuntimeError, KeyError, TypeError)
verifier_path = PROJECT / "batches/B71-skill-bundle/stage_skills.py"
verifier_spec = importlib.util.spec_from_file_location("b72_stage_skills", verifier_path)
stage_skills = importlib.util.module_from_spec(verifier_spec)
verifier_spec.loader.exec_module(stage_skills)


def rdf_library(bundle, preview, commit):
    receipt_bytes = committed_files(commit, (RECEIPT,))[RECEIPT]
    modes = stage_skills.verify_receipt(bundle, receipt_bytes, allow_preview=preview)
    if SKILL not in modes:
        raise ValueError("The staged skills need the verified RDF-store script.")
    receipt = json.loads(receipt_bytes)
    [record] = [item for item in receipt["files"] if item["path"] == SKILL]
    content = verified_bytes(bundle, record)
    filename = str(bundle / SKILL)
    library = ModuleType("b72_staged_rdfstore")
    library.__file__ = filename
    exec(compile(content, filename, "exec"), library.__dict__)
    return library


def verified_bytes(bundle, record):
    data = build_index.read_package_file(bundle, record["path"])
    if sha256(data).hexdigest() != record["sha256"]:
        raise ValueError(f"Package file changed after index verification: {record['path']}")
    return data


def graph_files(bundle, index):
    """Keep module content at its version IRI and name the other RDF files separately."""
    for row in index["inputs"]:
        version = f"{build_index.MODULE_NAMESPACE}{row['module']}/{row['version']}"
        yield version, version, row
        record = index["packageRecords"][row["module"]]["manifest"]
        manifest = json.loads(verified_bytes(bundle, record))
        folder = PurePosixPath(record["path"]).parent
        for name, digest in sorted(manifest["files"].items()):
            if not name.endswith(".ttl") or folder / name == PurePosixPath(row["path"]):
                continue
            suffix = quote(name.removesuffix(".ttl"), safe="")
            yield f"{version}/{suffix}", f"{version}/{quote(name, safe='')}", {
                "path": (folder / name).as_posix(), "sha256": digest,
            }
    catalog = "releases/catalog.ttl"
    catalog_iri = build_index.MODULE_NAMESPACE + "catalog"
    yield catalog_iri, catalog_iri, {
        "path": catalog, "sha256": index["bundleFiles"][catalog],
    }


def release_dataset(bundle, index_path, *, preview=False):
    index = build_index.verify_reviewed_index(bundle, index_path, allow_preview=preview)
    if set(index["modules"]) != build_index.MODULES:
        raise ValueError("The store dataset requires the complete package selection.")
    if ("preview" in index) != preview:
        raise ValueError("Use --preview only with a marked preview index.")
    rdfstore = rdf_library(bundle, preview, index["commit"])
    dataset = ox.Dataset()
    identities = set()
    for scope, (iri, base, record) in enumerate(graph_files(bundle, index)):
        if iri in identities:
            raise ValueError(f"More than one package file names graph {iri}.")
        identities.add(iri)
        graph = ox.NamedNode(iri)
        content = verified_bytes(bundle, record)
        for triple in ox.parse(content, format=ox.RdfFormat.TURTLE, base_iri=base):
            quad = ox.Quad(rdfstore.apart(triple.subject, scope), triple.predicate,
                           rdfstore.apart(triple.object, scope), graph)
            try:
                rdfstore.check_term(quad)
            except rdfstore.BadInput as error:
                raise ValueError(str(error)) from error
            dataset.add(quad)
    if len(dataset) == 0:
        raise ValueError("The verified package selection contains no RDF statements.")
    return dataset, index["commit"], rdfstore


def local_store(dataset_url, rdfstore):
    match = build_index.LOCAL_DATASET.fullmatch(dataset_url)
    if not match or not 0 < int(match[1]) <= 65535:
        raise ValueError("Use a dedicated local Fuseki dataset with an explicit port.")
    url = dataset_url.rstrip("/")
    return rdfstore.FusekiStore(f"{url}/data", f"{url}/query", f"{url}/update")


def operate(store, expected, action, rdfstore):
    if action not in ACTIONS:
        raise ValueError(f"Unknown Fuseki action: {action!r}")
    actual = store.export()
    equal, report = rdfstore.compare(expected, actual)
    if action == "check":
        return equal, report
    if action == "load":
        if equal:
            return True, dict(report, published=False)
        if len(actual) != 0:
            raise ValueError("The dataset already holds a different graph selection. Check its source before replacement.")
        return rdfstore.roundtrip(store, expected)
    if len(actual) == 0:
        return True, {"emptied": True, "changed": False, "actual_quads": 0}
    if not equal:
        raise ValueError("Reset requires the dataset to match the selected package. The store was unchanged.")
    # Declarations come from the exact selection. The default graph was verified empty.
    update = " ;\n".join(f"DROP SILENT GRAPH <{name}>" for name in rdfstore.named_graphs(expected))
    store._request(store.update_url, "POST", update.encode(), {"Content-Type": "application/sparql-update"})
    remaining = len(store.export())
    return remaining == 0, {"emptied": remaining == 0, "changed": True, "actual_quads": remaining}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--dataset", required=True, help="URL of a dedicated local Fuseki dataset")
    parser.add_argument("--preview", action="store_true", help="use a complete marked preview for a test load")
    args = parser.parse_args()
    try:
        expected, commit, rdfstore = release_dataset(args.release_tree, args.index, preview=args.preview)
        store = local_store(args.dataset, rdfstore)
    except (OSError, ValueError, KeyError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    try:
        passed, report = operate(store, expected, args.action, rdfstore)
    except (*STORE_ERRORS, rdfstore.BadInput) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(dict(report, commit=commit, action=args.action, preview=args.preview), sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
