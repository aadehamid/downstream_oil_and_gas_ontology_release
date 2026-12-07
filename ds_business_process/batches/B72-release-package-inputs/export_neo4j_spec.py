"""Export an advisory Neo4j Graph Specification from the verified RDF package selection."""

import argparse
from collections import namedtuple
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator, ValidationError
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDFS, SKOS

import build_index
import run_indexed_projection as indexed


SCHEMA = "ds_business_process/projection/neo4j-spec-schema-1.1.0.json"
DESTINATION = "projection/neo4j-spec.json"
TOOL = "skills/ontology-to-lpg/scripts/"
RESOURCE = "Resource"
MAPPER_FILES = {TOOL + name for name in ("build.py", "check_projection_rules.py", "package_selection.py", "shell.py")}
PropertyType = namedtuple("PropertyType", "base listed required")
MAPPER = """
import json
from pathlib import Path
import sys

from rdflib import Graph
from rdflib.compare import to_canonical_graph

root = Path(sys.argv[1])
sys.path.insert(0, str(root / sys.argv[2]))
from build import check_prefixes, element_types, load_config

settings = load_config(root / "projection-config.json")
check_prefixes(settings.prefixes, "_")
data = Graph().parse(root / "data.nt", format="nt")
shapes = to_canonical_graph(Graph().parse(root / "shapes.nt", format="nt"))
nodes, relations, omissions = element_types(settings, shapes, data, "_")
print(json.dumps([nodes, {key: sorted(pairs) for key, pairs in relations.items()}, omissions, settings.prefixes]))
"""


class SpecMismatch(ValueError):
    """The staged bytes differ from a fresh export."""


def annotations(data, term):
    info = {"reference": str(term)}
    for predicate in (SKOS.definition, RDFS.comment):
        texts = sorted((o for o in data.objects(term, predicate) if isinstance(o, Literal) and str(o).strip()),
                       key=lambda o: (o.language != "en", o.language is not None, o.language or "", str(o)))
        if texts:
            info["description"] = " ".join(str(texts[0]).split())
            break
    aliases = sorted({" ".join(str(o).split()) for o in data.objects(term, SKOS.altLabel)
                      if isinstance(o, Literal) and str(o).strip()})
    if aliases:
        info["aliases"] = aliases
    return info


def document(data, nodes, relations, omissions, prefixes, schema, index, provenance):
    def about(name):
        prefix, separator, local = name.partition("_")
        if not separator or prefix not in prefixes or not local:
            raise ValueError(f"No configured RDF prefix for {name!r}.")
        return annotations(data, URIRef(prefixes[prefix] + local))

    iri_key = {"type": "STRING", "description": "The resource IRI recorded by n10s."}
    graph_key = {"type": "STRING", "description": "The package version IRI added by the projection tag step."}
    spec_nodes = {
        RESOURCE: {"labels": {"identifier": RESOURCE}, "properties": {"uri": dict(iri_key, unique=True), "graph": graph_key}},
    }
    endpoint_labels = {label for ends in relations.values() for pair in ends for label in pair}
    for label in sorted(nodes.keys() | endpoint_labels):
        properties = {"uri": iri_key, "graph": graph_key}
        for name, typed in sorted(nodes.get(label, {}).items()):
            item = {"type": f"LIST<{typed.base}>" if typed.listed else typed.base, **about(name)}
            if typed.required:
                item["must_exist"] = True
            properties[name] = item
        spec_nodes[label] = {
            "labels": {"identifier": label, "implied": [RESOURCE]}, "properties": properties, **about(label),
        }
    spec_relations = {}
    for label, pairs in sorted(relations.items()):
        for source, target in sorted(pairs):
            identifier = f"{source}--{label}--{target}"
            if identifier in spec_relations:
                raise ValueError(f"Duplicate relationship identifier: {identifier}")
            spec_relations[identifier] = {
                "type": label, "from": {"node": source, "label": source}, "to": {"node": target, "label": target},
                "properties": {"graph": graph_key}, **about(label),
            }
    result = {
        "schema": schema["$id"],
        "version": ", ".join(f"{item['module']} {item['version']}" for item in index["inputs"]),
        "id": "downstream-business-process",
        "name": "Downstream business process reference projection",
        "description": "Advisory design derived from the indexed reference graphs and their SHACL shapes.",
        "nodes": spec_nodes,
        "relationships": spec_relations,
        "extensions": {"custom": {"rdfProjection": {**provenance, "left_out": sorted(set(omissions))}}},
    }
    Draft202012Validator(schema).validate(result)
    return result


def verified_graph(bundle, index, *, shapes=False):
    graph = Graph()
    for row in index["inputs"]:
        record = index["packageRecords"][row["module"]]["shapes"] if shapes else row
        contents = build_index.read_package_file(bundle, record["path"])
        if sha256(contents).hexdigest() != record["sha256"]:
            raise ValueError(f"Indexed bytes changed: {record['path']}")
        version = f"{build_index.MODULE_NAMESPACE}{row['module']}/{row['version']}"
        base = f"{version}/shapes.ttl" if shapes else version
        graph.parse(data=contents, publicID=base, format="turtle")
    return graph


def export(bundle, index_path, *, preview=False):
    selection = build_index.read_operator_file(index_path)
    return design(bundle, selection, preview=preview)


def map_elements(bundle, receipt, profile, data, shapes):
    scripts = {row["path"]: row["sha256"] for row in json.loads(receipt)["files"]}
    if missing := MAPPER_FILES - scripts.keys():
        raise ValueError(f"The staged skill recipe is missing Neo4j mapper files: {', '.join(sorted(missing))}")
    default_temp = Path.home() / "AppData/Local/Temp" if os.name == "nt" else Path("/tmp")
    parent = Path(os.getenv("TMPDIR") or os.getenv("TEMP") or os.getenv("TMP") or default_temp)
    for protected in (bundle, indexed.preflight.PROJECT.parent):
        if build_index.selector.path_uses_root(parent, protected):
            raise ValueError("The Neo4j mapper needs a temporary workspace outside the package and checkout.")
    with TemporaryDirectory(prefix="neo4j-spec-", dir=build_index.operator_directory(parent)) as directory:
        root = Path(directory)
        (root / "projection-config.json").write_bytes(profile)
        for path in sorted(MAPPER_FILES):
            indexed.checked_copy(bundle, path, scripts[path], root / path)
        data.serialize(destination=root / "data.nt", format="nt", encoding="utf-8")
        shapes.serialize(destination=root / "shapes.nt", format="nt", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", MAPPER, str(root), TOOL],
            cwd=root, capture_output=True, text=True,
        )
        if result.returncode:
            raise ValueError("The staged Neo4j mapper failed to read the projection inputs.")
    nodes, relations, omissions, prefixes = json.loads(result.stdout)
    typed_nodes = {label: {key: PropertyType(*prop) for key, prop in properties.items()}
                   for label, properties in nodes.items()}
    return typed_nodes, relations, omissions, prefixes


def design(bundle, selection, *, preview=False, require_committed_exporter=False):
    index = build_index.verify_index_bytes(bundle, selection, allow_preview=preview)
    if set(index["modules"]) != build_index.MODULES or index.get("preview", False) != preview:
        raise ValueError("Select a complete reference package and its matching preview mode.")
    profile, committed_tools, receipt = indexed.committed_projection(index)
    skill_recipe = indexed.preflight.PROJECT / indexed.SKILL_SOURCE
    if build_index.read_operator_file(skill_recipe) != receipt:
        raise ValueError("The staged skill recipe differs from the package source commit.")
    indexed.preflight.skills.verify_receipt(bundle, receipt, allow_preview=preview)
    exporter_path = Path(__file__).resolve()
    exporter_bytes = build_index.read_operator_file(exporter_path)
    schema = indexed.committed_files(index["commit"], (SCHEMA,))[SCHEMA]
    tools = indexed.operator_tools()
    if require_committed_exporter:
        relative = exporter_path.relative_to(indexed.preflight.PROJECT.parent).as_posix()
        if (indexed.committed_files(index["commit"], (relative,))[relative] != exporter_bytes
                or tools != committed_tools):
            raise ValueError("The Neo4j exporter or its projection helpers differ from the package source commit.")

    data = verified_graph(bundle, index)
    shapes = verified_graph(bundle, index, shapes=True)
    nodes, relations, omissions, prefixes = map_elements(bundle, receipt, profile, data, shapes)
    provenance = {
        "sourceCommit": index["commit"], "sourceIndexSha256": sha256(selection).hexdigest(),
        "skillReceiptSha256": sha256(receipt).hexdigest(), "schemaSha256": sha256(schema).hexdigest(),
        "profileSha256": sha256(profile).hexdigest(),
        "exporterSha256": sha256(exporter_bytes).hexdigest(),
        "operatorTools": tools,
    }
    return document(data, nodes, relations, omissions, prefixes, json.loads(schema), index, provenance)


def staged_path(bundle):
    path = build_index.operator_directory(bundle) / DESTINATION
    if path.parent.is_symlink():
        raise ValueError("The projection directory must be inside the assembled bundle.")
    return path


def verified_staged(bundle, selection, *, preview=False):
    path = staged_path(bundle)
    if not path.exists() and not path.is_symlink():
        return {}
    actual = build_index.read_package_file(bundle, DESTINATION)
    expected = build_index.document_bytes(design(bundle, selection, preview=preview, require_committed_exporter=True))
    if actual != expected:
        raise SpecMismatch("The staged Neo4j specification differs from the verified package export.")
    return {DESTINATION: DESTINATION}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-tree", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--out", type=Path)
    destination.add_argument("--stage", action="store_true", help=f"use {DESTINATION} inside the assembly")
    parser.add_argument("--verify", action="store_true", help="compare an existing specification to a fresh export")
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    try:
        if args.stage:
            target = staged_path(args.release_tree)
            if args.verify:
                if not verified_staged(args.release_tree, build_index.read_operator_file(args.index), preview=args.preview):
                    raise ValueError("The staged Neo4j specification is missing.")
                return
            build_index.protect_output_paths((target,), (args.index,), indexed.preflight.PROJECT.parent)
            selection = build_index.read_operator_file(args.index)
            content = build_index.document_bytes(
                design(args.release_tree, selection, preview=args.preview, require_committed_exporter=True))
            target.parent.mkdir(exist_ok=True)
            with target.open("xb") as stream:
                stream.write(content)
            return
        content = build_index.document_bytes(export(args.release_tree, args.index, preview=args.preview))
        if args.verify:
            if build_index.read_operator_file(args.out) != content:
                parser.exit(1, "The Neo4j specification differs from the verified package export.\n")
            return
        build_index.protect_output_paths((args.out,), (args.index,), args.release_tree)
        build_index.protect_output_paths((args.out,), (), indexed.preflight.PROJECT.parent)
        with args.out.open("xb") as stream:
            stream.write(content)
    except SpecMismatch as error:
        parser.exit(1, f"{error}\n")
    except (OSError, ValueError, KeyError, SyntaxError, ValidationError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
