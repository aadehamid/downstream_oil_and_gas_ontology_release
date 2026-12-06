#!/usr/bin/env python3
"""Check the rights and attribution in an assembled package selection."""

import argparse
from datetime import date
import hashlib
import importlib.util
import json
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.exceptions import ParserError
from rdflib.namespace import DCTERMS, OWL, RDF, XSD


RIGHTS = Literal("Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).", lang="en")
PREVIEW_RIGHTS = Literal("Pre-release working copy. On release this module is licensed under CC BY 4.0.", lang="en")
CC_BY = URIRef("https://creativecommons.org/licenses/by/4.0/")
DCAT = Namespace("http://www.w3.org/ns/dcat#")
MODULE_ROOT = "https://w3id.org/ds-bp/ontology/modules/"
APQC_SOURCE = URIRef("https://w3id.org/ds-bp/ontology/source/apqc-pcf-7.2.2")
APQC_RIGHTS = Literal("Used with attribution per the APQC/IBM license.", lang="en")
CORE_REPORTS = {"canonical-facts.csv", "counts.json"}
NOTICE_NAME = "APQC-NOTICE.txt"
NOTICE = Path(__file__).with_name(NOTICE_NAME)


def verify_index(source, index, preview):
    path = NOTICE.parent.parent / "B72-release-package-inputs" / "build_index.py"
    if not path.is_file():
        raise ValueError("Stage the B72 package index verifier beside this batch")
    spec = importlib.util.spec_from_file_location("b75_package_index", path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    if isinstance(index, Path):
        verified = builder.verify_reviewed_index(source, index, allow_preview=preview)
    else:
        verified = builder.verify_index(source, index, allow_preview=preview)
    for row in verified["inputs"]:
        if builder.selector.package_version(row["version"]) == preview:
            raise ValueError(f"{row['module']}: package version must match the selected release phase")
    if {"releases/catalog.ttl", NOTICE_NAME} - verified.get("bundleFiles", {}).keys():
        raise ValueError("The reviewed index needs hashes for the combined catalog and APQC notice")
    return verified


def read_regular(source, path, digest=None):
    file = source / path
    try:
        physical = file.resolve()
    except RuntimeError as exc:
        raise ValueError(f"{path}: cannot resolve the selected path") from exc
    if not file.is_relative_to(source) or physical != file or not file.is_file():
        raise ValueError(f"{path}: expected a regular file at the selected path")
    raw = file.read_bytes()
    if digest is not None and hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{path}: file differs from the reviewed index or manifest")
    return raw


def manifest_issued(module, manifest, preview):
    if manifest.get("release_candidate") is not preview:
        raise ValueError(f"{module}: manifest phase differs from the requested phase")
    approval, issued = manifest.get("approved_by"), manifest.get("issued")
    if preview:
        if approval is not None or issued is not None:
            raise ValueError(f"{module}: a preview must have no issue date or approval")
        return set()
    if not isinstance(approval, dict) or not all(isinstance(approval.get(key), str) and approval[key].strip()
                                                for key in ("who", "words", "recorded_in")):
        raise ValueError(f"{module}: an issued package needs a recorded approval")
    try:
        if date.fromisoformat(issued).isoformat() != issued:
            raise ValueError("non-canonical issue date")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{module}: an issued package needs a valid YYYY-MM-DD issue date") from exc
    return {Literal(issued, datatype=XSD.date)}


def check_local_contexts(value, *, in_context=False):
    """Refuse JSON-LD contexts that can fetch external documents."""
    if isinstance(value, list):
        for entry in value:
            check_local_contexts(entry, in_context=in_context)
    elif isinstance(value, dict):
        if in_context and "@import" in value:
            raise ValueError("remote JSON-LD imports are not allowed")
        for key, child in value.items():
            check_local_contexts(child, in_context=key == "@context")
    elif in_context and isinstance(value, str):
        raise ValueError("remote JSON-LD contexts are not allowed")


def read_graph(source, path, digest, format):
    raw = read_regular(source, path, digest)
    try:
        if format == "json-ld":
            document = json.loads(raw)
            if not isinstance(document, dict) and not (
                isinstance(document, list) and all(isinstance(node, dict) for node in document)
            ):
                raise ValueError("expected a JSON-LD object or an array of objects")
            check_local_contexts(document)
        return Graph().parse(data=raw, format=format)
    except (AttributeError, ParserError, SyntaxError, TypeError, ValueError) as exc:
        raise ValueError(f"{path}: cannot parse {format}: {exc}") from exc


def check_statement(graph, subject, statement, where):
    def direct(field):
        return {value for value in graph.objects(subject, field)
                if not isinstance(value, BNode)}

    if direct(DCTERMS.rights) != {statement}:
        raise ValueError(f"{where}: expected the {statement}")
    licenses = direct(DCTERMS.license)
    if licenses - ({CC_BY} if statement == RIGHTS else set()):
        raise ValueError(f"{where}: license conflicts with the package rights")


def rights_graph(graph, subject):
    """Compare a rights statement and its nested blank nodes across serializations."""
    root = URIRef("urn:dsbp:rights-check:subject")
    result = Graph()
    for field in (DCTERMS.rights, DCTERMS.license):
        for value in graph.objects(subject, field):
            result.add((root, field, value))
    pending = [value for value in result.objects(root) if isinstance(value, BNode)]
    visited = set()
    while pending:
        node = pending.pop()
        if node in visited:
            continue
        visited.add(node)
        for triple in graph.triples((node, None, None)):
            result.add(triple)
            if isinstance(triple[2], BNode):
                pending.append(triple[2])
    return result


def check_other_claims(graph, statement, where, *, bibliographic=False, checked=()):
    """Permit separately attributed source rights as well as the package's own statement."""
    licensed = {CC_BY} if statement == RIGHTS else set()
    for subject in set(graph.subjects(DCTERMS.rights)) | set(graph.subjects(DCTERMS.license)):
        if subject in checked or (bibliographic and (subject, RDF.type, DCTERMS.BibliographicResource) in graph):
            continue
        claims = set(graph.objects(subject, DCTERMS.rights))
        if claims - {statement} or set(graph.objects(subject, DCTERMS.license)) - licensed:
            raise ValueError(f"{where}: rights or license conflicts with the package rights on {subject}")


def check_ontology(graph, row, issued, statement, where):
    module, version = row["module"], row["version"]
    header = URIRef(MODULE_ROOT + module)
    if set(graph.subjects(RDF.type, OWL.Ontology)) != {header}:
        raise ValueError(f"{where}: expected one neutral ontology header")
    if (set(graph.objects(header, OWL.versionIRI)) != {URIRef(f"{header}/{version}")}
            or set(graph.objects(header, OWL.versionInfo)) != {Literal(version)}):
        raise ValueError(f"{where}: ontology header version differs from the package pin")
    check_statement(graph, header, statement, where)
    if any(set(graph.objects(header, field)) != issued for field in (DCTERMS.issued, DCTERMS.modified)):
        raise ValueError(f"{where}: header dates differ from the package manifest")
    if module == "core" and ((APQC_SOURCE, RDF.type, DCTERMS.BibliographicResource) not in graph
                             or set(graph.objects(APQC_SOURCE, DCTERMS.rights)) != {APQC_RIGHTS}
                             or set(graph.objects(APQC_SOURCE, DCTERMS.license))):
        raise ValueError(f"{where}: the APQC source must retain its own rights statement")
    check_other_claims(graph, statement, where, bibliographic=True, checked={header})


def catalog_selection(graph, datasets, where):
    catalogs = set(graph.subjects(RDF.type, DCAT.Catalog))
    allowed = {URIRef(MODULE_ROOT + "catalog"), URIRef(MODULE_ROOT.removesuffix("modules/") + "catalog")}
    if len(catalogs) != 1 or not catalogs <= allowed:
        raise ValueError(f"{where}: expected one neutral DCAT catalog")
    catalog = next(iter(catalogs))
    if set(graph.subjects(RDF.type, DCAT.Dataset)) != datasets or set(graph.objects(catalog, DCAT.dataset)) != datasets:
        raise ValueError(f"{where}: catalog datasets differ from the selected packages")
    links = set(graph.subject_objects(DCAT.distribution))
    if any(dataset not in datasets for dataset, _ in links) or (
        set(graph.subjects(RDF.type, DCAT.Distribution)) != {distribution for _, distribution in links}
    ):
        raise ValueError(f"{where}: catalog distributions differ from the dataset links")
    return catalog


def check_catalog(graph, row, issued, expected_rights, where):
    module, version = row["module"], row["version"]
    dataset = URIRef(f"{MODULE_ROOT}{module}/{version}")
    if (dataset, RDF.type, DCAT.Dataset) not in graph:
        raise ValueError(f"{where}: missing the selected DCAT dataset")
    if set(graph.objects(dataset, DCTERMS.issued)) != issued:
        raise ValueError(f"{where}: dataset dates differ from the package manifest")
    distributions = set(graph.objects(dataset, DCAT.distribution))
    names = {f"{module}.ttl", f"{module}.jsonld", "shapes.ttl"}
    if module == "core":
        names.update(CORE_REPORTS)
    expected = {URIRef(f"{MODULE_ROOT}{module}/releases/{version}/{name}") for name in names}
    notice = URIRef(f"{MODULE_ROOT}{module}/releases/{version}/{NOTICE_NAME}")
    if distributions != expected:
        raise ValueError(f"{where}: the catalog must name the expected packaged distributions")
    for subject in sorted({dataset, *distributions}):
        if not isomorphic(rights_graph(graph, subject), expected_rights):
            raise ValueError(f"{where}: {subject} must carry the ontology header rights")
    for distribution in sorted(distributions):
        if ((distribution, RDF.type, DCAT.Distribution) not in graph
                or set(graph.objects(distribution, DCAT.downloadURL)) != {distribution}):
            raise ValueError(f"{where}: {distribution} must download its own packaged file")
        if (distribution, DCTERMS.references, notice) not in graph:
            raise ValueError(f"{where}: the catalog must link each distribution to {NOTICE_NAME}")
    return {dataset, *distributions}


def check(source, index, preview=False):
    source = source.resolve(strict=True)
    index = verify_index(source, index, preview)
    bundle = index["bundleFiles"]
    statement = PREVIEW_RIGHTS if preview else RIGHTS
    notice = NOTICE.read_bytes()
    if read_regular(source, NOTICE_NAME, bundle[NOTICE_NAME]) != notice:
        raise ValueError(f"{NOTICE_NAME} differs from the APQC/IBM notice")
    aggregate = read_graph(source, "releases/catalog.ttl", bundle["releases/catalog.ttl"], "turtle")
    datasets = {URIRef(f"{MODULE_ROOT}{row['module']}/{row['version']}") for row in index["inputs"]}
    catalog_header = catalog_selection(aggregate, datasets, "releases/catalog.ttl")
    union = Graph()
    for row in index["inputs"]:
        module, version = row["module"], row["version"]
        record = index["packageRecords"][module]
        manifest_file = record["manifest"]
        manifest = json.loads(read_regular(source, manifest_file["path"], manifest_file["sha256"]))
        issued = manifest_issued(module, manifest, preview)
        folder = Path("releases") / module / version
        files = manifest["files"]
        if module == "core":
            missing = sorted(CORE_REPORTS - files.keys())
            if missing:
                raise ValueError(f"core: the package manifest must list both Core reports: {', '.join(missing)}")
            for name in sorted(CORE_REPORTS):
                read_regular(source, folder / name, files[name])
        if NOTICE_NAME not in files or read_regular(source, folder / NOTICE_NAME, files[NOTICE_NAME]) != notice:
            raise ValueError(f"{module}: the package must carry the exact {NOTICE_NAME}")
        ontology, jsonld = f"{module}.ttl", f"{module}.jsonld"
        if jsonld not in files:
            raise ValueError(f"{module}: the package needs {jsonld}")
        turtle_graph = read_graph(source, folder / ontology, files[ontology], "turtle")
        json_graph = read_graph(source, folder / jsonld, files[jsonld], "json-ld")
        for name, graph in ((ontology, turtle_graph), (jsonld, json_graph)):
            check_ontology(graph, row, issued, statement, str(folder / name))
        if len(turtle_graph) != manifest.get("triples") or not isomorphic(turtle_graph, json_graph):
            raise ValueError(f"{module}: Turtle, JSON-LD and manifest must describe the same graph")
        shapes_path = folder / "shapes.ttl"
        shapes = read_graph(source, shapes_path, files["shapes.ttl"], "turtle")
        if any(shapes.subjects(RDF.type, OWL.Ontology)):
            raise ValueError(f"{shapes_path}: the shapes graph must not declare an ontology")
        check_other_claims(shapes, statement, str(shapes_path))
        catalog_path = folder / "catalog.ttl"
        catalog = read_graph(source, catalog_path, files["catalog.ttl"], "turtle")
        dataset = URIRef(f"{MODULE_ROOT}{module}/{version}")
        if catalog_selection(catalog, {dataset}, str(catalog_path)) != catalog_header:
            raise ValueError(f"{catalog_path}: its catalog differs from the combined catalog")
        expected_rights = rights_graph(turtle_graph, URIRef(MODULE_ROOT + module))
        checked = check_catalog(catalog, row, issued, expected_rights, str(catalog_path))
        check_catalog(aggregate, row, issued, expected_rights, "releases/catalog.ttl")
        check_other_claims(catalog, statement, str(catalog_path), checked=checked)
        union += catalog
    for field in (DCTERMS.title, DCTERMS.description):
        values = set(aggregate.objects(catalog_header, field))
        if len(values) > 1 or any(not isinstance(value, Literal) for value in values):
            raise ValueError("releases/catalog.ttl needs at most one literal title and description")
        for value in values:
            if not any(union.objects(catalog_header, field)):
                union.add((catalog_header, field, value))
    if not isomorphic(aggregate, union):
        raise ValueError("releases/catalog.ttl differs from the selected package catalogs")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--preview", action="store_true", help="check pre-release rights on a preview index")
    args = parser.parse_args()
    try:
        check(args.source, args.index, preview=args.preview)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print("Package rights and APQC/IBM attribution checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
