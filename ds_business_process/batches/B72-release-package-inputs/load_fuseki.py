"""Load, compare, replace or clear verified packages in a dedicated Fuseki dataset."""

import argparse
from hashlib import sha256
from http.client import HTTPException
import importlib.util
import json
from pathlib import Path, PurePosixPath
from types import ModuleType
from urllib.parse import quote, urlsplit

import pyoxigraph as ox

import build_index
from run_indexed_projection import committed_files

PROJECT = Path(__file__).resolve().parents[2]
REFERENCE_NAMESPACE = build_index.MODULE_NAMESPACE.removesuffix("modules/")
SKILL = "skills/rdf-store/scripts/rdfstore.py"
RECEIPT = "ds_business_process/migration/skills-source.json"
ACTIONS = ("load", "check", "replace", "reset")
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


def drop_graphs(dataset, rdfstore):
    return [f"DROP SILENT GRAPH {ox.NamedNode(name)}" for name in rdfstore.named_graphs(dataset)]


def update_named_graphs(store, previous, expected, rdfstore):
    # Use one update for the entire replacement. The operator holds exclusive write access.
    operations = drop_graphs(previous, rdfstore)
    for name in rdfstore.named_graphs(expected):
        graph = ox.NamedNode(name)
        triples = rdfstore.nt_bytes(expected, graph).decode("utf-8")
        operations.append(f"INSERT DATA {{ GRAPH {graph} {{\n{triples}}} }}")
    store._request(store.update_url, "POST", " ;\n".join(operations).encode("utf-8"),
                   {"Content-Type": "application/sparql-update"})


def replace_matching(store, previous, expected, actual, rdfstore):
    same, before = rdfstore.compare(previous, actual)
    if not same:
        raise ValueError("Replacement requires the dataset to match the verified previous package.")
    update_named_graphs(store, previous, expected, rdfstore)
    passed, report = rdfstore.compare(expected, store.export())
    return passed, dict(report, published=True, previous_hash=before["actual_hash"])


def operate(store, expected, action, rdfstore, *, previous=None):
    if action not in ACTIONS:
        raise ValueError(f"Unknown Fuseki action: {action!r}")
    if (action == "replace") != (previous is not None):
        raise ValueError("Supply a verified previous selection only for replacement.")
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
    if action == "replace":
        if equal:
            return True, dict(report, published=False)
        return replace_matching(store, previous, expected, actual, rdfstore)
    if len(actual) == 0:
        return True, {"emptied": True, "changed": False, "actual_quads": 0}
    if not equal:
        raise ValueError("Reset requires the dataset to match the selected package. The store was unchanged.")
    # Declarations come from the exact selection. The default graph was verified empty.
    update = " ;\n".join(drop_graphs(expected, rdfstore))
    store._request(store.update_url, "POST", update.encode(), {"Content-Type": "application/sparql-update"})
    remaining = len(store.export())
    return remaining == 0, {"emptied": remaining == 0, "changed": True, "actual_quads": remaining}


def read_model_dataset(path, expected_hash, rdfstore):
    raw = build_index.read_operator_file(path)
    if sha256(raw).hexdigest() != expected_hash:
        raise ValueError("The model dataset differs from its reviewed SHA-256.")
    dataset = ox.Dataset(ox.parse(raw, format=ox.RdfFormat.N_QUADS))
    models = {}
    for quad in dataset:
        try:
            rdfstore.check_term(quad)
        except rdfstore.BadInput as error:
            raise ValueError(str(error)) from error
        if not isinstance(quad.graph_name, ox.NamedNode):
            raise ValueError("Every model graph must have an IRI.")
        name = quad.graph_name.value
        model, _, suffix = name.rpartition("/")
        address = urlsplit(model)
        if (name.startswith(REFERENCE_NAMESPACE) or address.scheme not in {"http", "https"}
                or not address.hostname or address.username is not None or address.password is not None
                or address.query or address.fragment or suffix not in {"export", "annotations"}):
            raise ValueError("Use deployment model IRIs ending in /export and /annotations.")
        models.setdefault(model, set()).add(suffix)
    if not models or any(pair != {"export", "annotations"} for pair in models.values()):
        raise ValueError("Supply both named graphs for every model.")
    if rdfstore.shared_blank_nodes(dataset):
        raise ValueError("A model blank node may occur in only one named graph.")
    canonical = "".join(rdfstore.canonical_lines(dataset)).encode("utf-8")
    if raw != canonical:
        raise ValueError("Use the canonical named-graph dataset built by the Logical Model adapter.")
    return dataset


def with_named_overlay(reference, overlay, rdfstore, *, label):
    if set(rdfstore.named_graphs(reference)) & set(rdfstore.named_graphs(overlay)):
        raise ValueError(f"{label.capitalize()} graph names must be separate from the reference package.")
    dataset = ox.Dataset(reference)
    for quad in overlay:
        dataset.add(ox.Quad(rdfstore.apart(quad.subject, label), quad.predicate,
                            rdfstore.apart(quad.object, label), quad.graph_name))
    return dataset


def with_model_graphs(reference, models, rdfstore):
    return with_named_overlay(reference, models, rdfstore, label="model")


def append_model_dataset(reference, rdfstore, model_dataset, model_sha256):
    if (model_dataset is None) != (model_sha256 is None):
        raise ValueError("Supply the model dataset and its reviewed SHA-256 together.")
    if model_dataset is None:
        return reference
    models = read_model_dataset(model_dataset, model_sha256, rdfstore)
    return with_model_graphs(reference, models, rdfstore)


def operate_overlay_graphs(store, reference, overlay, action, rdfstore, *, label, previous=None):
    if action not in ACTIONS or (action == "replace") != (previous is not None):
        raise ValueError(f"Supply a verified previous {label} dataset only for replacement.")
    with_overlay = with_named_overlay(reference, overlay, rdfstore, label=label)
    desired = reference if action == "reset" else with_overlay
    actual = store.export()
    equal, report = rdfstore.compare(desired, actual)
    if action == "check" or equal:
        return equal, dict(report, published=False)

    if action == "replace":
        before = with_named_overlay(reference, previous, rdfstore, label=label)
    else:
        before = with_overlay if action == "reset" else reference
    same, _ = rdfstore.compare(before, actual)
    if not same:
        raise ValueError(f"The dataset differs from the verified starting selection. No {label} graph changed.")

    remove, add = ox.Dataset() if previous is None else previous, overlay
    if action == "reset":
        remove, add = overlay, ox.Dataset()
    update_named_graphs(store, remove, add, rdfstore)
    passed, report = rdfstore.compare(desired, store.export())
    return passed, dict(report, published=True)


def operate_model_graphs(store, reference, models, action, rdfstore, *, previous=None):
    return operate_overlay_graphs(store, reference, models, action, rdfstore, label="model", previous=previous)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--release-tree", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--previous-release-tree", type=Path)
    parser.add_argument("--previous-index", type=Path)
    parser.add_argument("--dataset", required=True, help="URL of a dedicated local Fuseki dataset")
    parser.add_argument("--preview", action="store_true", help="use a complete marked preview for a test load")
    parser.add_argument("--model-dataset", type=Path, help="canonical, validated deployment-model N-Quads")
    parser.add_argument("--model-sha256", help="reviewed digest of the model dataset")
    parser.add_argument("--previous-model-dataset", type=Path)
    parser.add_argument("--previous-model-sha256")
    args = parser.parse_args()
    replacement = args.action == "replace"
    models_selected = args.model_dataset is not None
    if models_selected != bool(args.model_sha256):
        parser.error("Supply --model-dataset and --model-sha256 together.")
    if models_selected:
        if args.previous_release_tree is not None or args.previous_index is not None:
            parser.error("A model operation keeps the selected reference package.")
        if replacement != bool(args.previous_model_dataset) or replacement != bool(args.previous_model_sha256):
            parser.error("Supply both previous model inputs only for model replacement.")
    else:
        if args.previous_model_dataset is not None or args.previous_model_sha256 is not None:
            parser.error("Supply a model dataset before giving previous model inputs.")
        if (args.previous_release_tree is not None) != replacement or (args.previous_index is not None) != replacement:
            parser.error("Supply both --previous-release-tree and --previous-index only for replace.")
    try:
        expected, commit, rdfstore = release_dataset(args.release_tree, args.index, preview=args.preview)
        previous, previous_commit, models = None, None, None
        if models_selected:
            models = read_model_dataset(args.model_dataset, args.model_sha256, rdfstore)
            if replacement:
                previous = read_model_dataset(args.previous_model_dataset, args.previous_model_sha256, rdfstore)
        elif replacement:
            previous, previous_commit, _ = release_dataset(
                args.previous_release_tree, args.previous_index, preview=args.preview
            )
        store = local_store(args.dataset, rdfstore)
    except (OSError, ValueError, KeyError, SyntaxError) as error:
        parser.exit(2, f"{error}\n")
    try:
        if models_selected:
            passed, report = operate_model_graphs(store, expected, models, args.action, rdfstore, previous=previous)
            report["model_dataset_sha256"] = args.model_sha256
            if replacement:
                report["previous_model_dataset_sha256"] = args.previous_model_sha256
        else:
            passed, report = operate(store, expected, args.action, rdfstore, previous=previous)
    except (*STORE_ERRORS, rdfstore.BadInput) as error:
        parser.exit(1, f"{error}\n")
    if previous_commit is not None:
        report["previous_commit"] = previous_commit
    print(json.dumps(dict(report, commit=commit, action=args.action, preview=args.preview), sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
