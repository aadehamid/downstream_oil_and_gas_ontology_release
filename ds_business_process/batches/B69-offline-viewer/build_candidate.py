"""Build the offline project viewer from a digest-checked source index."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("viewer_runtime", HERE / "viewer_runtime.py")
viewer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(viewer)

TERM_NAMESPACE = "https://w3id.org/ds-bp/ontology/"
LEGACY_MODULE_ROOT = "https://w3id.org/mpc/ontology/modules/"
OWL = "http://www.w3.org/2002/07/owl#"


DCTERMS = "http://purl.org/dc/terms/"
DCTERMS_REQUIRES = DCTERMS + "requires"
SUPPORT_FILES = {"shapes": "shapes.ttl", "catalog": "catalog.ttl"}


def package_index_builder():
    path = HERE.parent / "B72-release-package-inputs/build_index.py"
    if not path.is_file():
        raise ValueError("The release viewer needs the assembled B72 package index verifier.")
    spec = importlib.util.spec_from_file_location("b69_package_index", path)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    return builder


def check_release_index(index: dict, source: Path) -> dict:
    """Use the common package verifier for complete and preview indexes."""
    return package_index_builder().verify_index(source, index, allow_preview=True)["packageRecords"]

def read_manifest(source, module, version, record):
    path = source / "releases" / module / version / "manifest.json"
    if record["path"] != path.relative_to(source).as_posix() or path.resolve() != path or not path.is_file():
        raise ValueError(f"The {module} manifest must use its pinned package path.")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["sha256"]:
        raise ValueError(f"The {module} package manifest changed after verification.")
    return json.loads(raw)


def check_release_header(index, manifest, module, data, node):
    version = next(row["version"] for row in index["inputs"] if row["module"] == module)
    version_iri = TERM_NAMESPACE + "modules/" + module + "/" + version
    values = module_values(data, node, module)
    recorded_versions = [value for value in values if value["p"] == OWL + "versionIRI"]
    if len(recorded_versions) != 1 or recorded_versions[0]["literal"] or recorded_versions[0]["v"] != version_iri:
        raise ValueError(f"The {module} ontology header must name its pinned version IRI.")
    for field in ("title", "description"):
        statements = [value for value in values if value["p"] == DCTERMS + field]
        if len(statements) != 1 or not statements[0]["literal"] or not statements[0]["v"].strip():
            raise ValueError(f"The {module} ontology header needs one literal {field}.")
    dependencies = {
        TERM_NAMESPACE + "modules/" + name + "/" + pin
        for name, pin in (manifest.get("depends_on") or {}).items()
    }
    if any(value["p"] == OWL + "imports" for value in values):
        raise ValueError(f"The {module} ontology header must declare dependencies with dcterms:requires.")
    declared = [value for value in values if value["p"] == DCTERMS_REQUIRES]
    if any(value["literal"] for value in declared) or {value["v"] for value in declared} != dependencies:
        raise ValueError(f"The {module} ontology header dependencies differ from its reviewed manifest.")


def module_values(data: dict, node: dict, module: str) -> list[dict]:
    return [value for value in node["values"]
            if any(owns_header(data["inputs"][i], module) for i in value["sourceIndices"])]


def owns_header(entry, module):
    return entry["module"] == module and entry["role"] == "ontology"


def module_headers(data: dict, modules: list[str], preview: bool) -> dict:
    nodes = {node["id"]: node for node in data["nodes"]}
    headers = {}
    for module in modules:
        iri = TERM_NAMESPACE + "modules/" + module
        allowed = [iri]
        if preview and module == "core":
            allowed.append(LEGACY_MODULE_ROOT + "core")
        for iri in allowed:
            node = nodes.get(iri)
            if node and any(not value["literal"] and value["p"] == str(viewer.RDF.type)
                            and value["v"] == OWL + "Ontology" for value in module_values(data, node, module)):
                headers[module] = node["id"]
                break
        if module not in headers:
            raise ValueError(f"No candidate ontology header for {module}.")
    return headers


def inputs(index: dict, source: Path, records=None, manifests=None) -> tuple[list, dict]:
    source = source.resolve()
    rows = index["inputs"]
    modules = set(index["modules"])
    if not rows or not modules or len(modules) != len(index["modules"]):
        raise ValueError("The viewer index needs an input list and an explicit module list.")
    if not re.fullmatch(r"[0-9a-f]{40}", index["commit"]):
        raise ValueError("The viewer index needs a full Git commit SHA.")
    if not isinstance(index["release"], str) or not index["release"].strip():
        raise ValueError("The viewer index needs a release label.")
    contents = {}
    versions = {}
    sources = []
    if records is not None and (not isinstance(records, dict) or records.keys() != modules):
        raise ValueError("The viewer package records and declared module set differ.")
    selected = [(row, "ontology") for row in rows]
    if records is not None:
        for row in rows:
            module, version = row["module"], row["version"]
            record = records[module]
            for role, filename in SUPPORT_FILES.items():
                entry = record.get(role)
                expected = f"releases/{module}/{version}/{filename}"
                if not isinstance(entry, dict) or entry.get("path") != expected:
                    raise ValueError(f"The {module} {role} must use its pinned package path.")
                selected.append(({**entry, "module": module, "version": version}, role))
            folder = PurePosixPath("releases", module, version)
            known = {f"{module}.ttl", *SUPPORT_FILES.values()}
            for name, digest in sorted(manifests[module]["files"].items()):
                if name.endswith(".ttl") and name not in known:
                    selected.append(({"path": (folder / name).as_posix(), "sha256": digest,
                                      "module": module, "version": version}, "support"))
        aggregate = "releases/catalog.ttl"
        if aggregate in index.get("bundleFiles", {}):
            selected.append(({"path": aggregate, "sha256": index["bundleFiles"][aggregate],
                              "module": None, "version": index["release"]}, "catalog"))
    elif any(PurePosixPath(row["path"]).parts[:1] == ("releases",) for row in rows):
        raise ValueError("Viewer inputs under releases/ need a verified package index.")
    for row, role in selected:
        filename = row["path"]
        module = row["module"]
        version = row["version"]
        if module is not None and (not isinstance(module, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", module)):
            raise ValueError(f"Invalid module name: {module!r}")
        relative = PurePosixPath(filename)
        path = (source / filename).resolve()
        if (relative.is_absolute() or filename != relative.as_posix() or ".." in relative.parts or "\\" in filename
                or path in contents or not path.is_relative_to(source) or path.suffix != ".ttl" or not path.is_file()
                or path.relative_to(source).as_posix() != filename):
            raise ValueError(f"Invalid or duplicate viewer input: {filename}")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"Viewer input hash differs: {filename}")
        if not version.strip():
            raise ValueError(f"A module version is required for {filename}")
        if module is not None and versions.setdefault(module, version) != version:
            raise ValueError(f"Multiple viewer input versions for module {module}.")
        contents[path] = raw
        sources.append((path, module, version, role))
    if versions.keys() != modules:
        raise ValueError("The viewer inputs and declared module set differ.")
    return sorted(sources, key=lambda row: row[0]), contents


def build_data(index: dict, source: Path) -> dict:
    source = source.resolve()
    if not isinstance(index, dict):
        raise ValueError("The viewer index must be a JSON object.")
    preview = preview_marker(index)
    records = check_release_index(index, source) if not preview or "packageRecords" in index else None
    manifests = {}
    if records is not None:
        for row in index["inputs"]:
            module = row["module"]
            manifests[module] = read_manifest(source, module, row["version"], records[module]["manifest"])
    sources, contents = inputs(index, source, records, manifests)
    data = viewer.build_data(source, sources, release=index["release"], verified_contents=contents)
    data["sourceCommit"] = index["commit"]
    data["preview"] = preview
    data["termNamespace"] = TERM_NAMESPACE
    data["moduleHeaders"] = module_headers(data, index["modules"], preview and records is None)
    nodes = {node["id"]: node for node in data["nodes"]}
    versions = {row["module"]: row["version"] for row in index["inputs"]}
    data["moduleLinkIris"] = {}
    data["moduleInfo"] = []
    for module, iri in sorted(data["moduleHeaders"].items()):
        version = versions[module]
        aliases = {iri, iri + "/" + version}
        node = nodes[iri]
        if any(not owns_header(data["inputs"][i], module)
               for value in node["values"] for i in value["sourceIndices"]):
            raise ValueError(f"The {module} ontology header has metadata asserted by another module or supporting file.")
        values = module_values(data, node, module)
        if records is not None:
            check_release_header(index, manifests[module], module, data, nodes[iri])
        aliases.update(value["v"] for value in values
                       if not value["literal"] and value["p"] == OWL + "versionIRI")
        if data["preview"] and iri == LEGACY_MODULE_ROOT + "core":
            canonical = TERM_NAMESPACE + "modules/core"
            aliases.update({canonical, canonical + "/" + version.removesuffix(" candidate")})
        link_iris = sorted(aliases)
        data["moduleLinkIris"][module] = link_iris
        titles = [value["v"] for value in values if value["p"] == DCTERMS + "title" and value["literal"]]
        descriptions = [value["v"] for value in values
                        if value["p"] == DCTERMS + "description" and value["literal"]]
        requires = sorted({value["v"] for value in values if not value["literal"]
                           and value["p"] in (DCTERMS_REQUIRES, OWL + "imports")})
        node["label"] = titles[0] if titles else node["label"]
        data["moduleInfo"].append({"id": iri, "name": module, "version": version, "label": node["label"],
                                   "description": " ".join(descriptions), "requires": requires, "linkIris": link_iris})
    return data


def render(index: dict, source: Path) -> tuple[str, dict]:
    data = build_data(index, source)
    return viewer.render_data(data, index["release"]), data


def write_or_check(outputs: dict[Path, str], check: bool) -> int:
    if check:
        stale = [file for file, text in outputs.items()
                 if not file.is_file() or file.read_bytes() != text.encode("utf-8")]
        for file in stale:
            print(f"{file} differs from a fresh build", file=sys.stderr)
        if stale:
            return 1
        for file in outputs:
            print(f"{file} is current")
        return 0
    for file, text in outputs.items():
        viewer.write_page(file, text)
    return 0


def preview_marker(index):
    if "preview" in index and index["preview"] is not True:
        raise ValueError("The viewer index preview marker must be true when present.")
    return "preview" in index


def protect_outputs(paths, index_path, index, source):
    root = source.resolve()
    package_tree = root / "releases"
    protected = [index_path.resolve(), *(root / row["path"] for row in index["inputs"]),
                 root / "APQC-NOTICE.txt"]
    for path in paths:
        destination = path.resolve()
        if (path.is_symlink() or destination.is_relative_to(package_tree)
                or Path(os.path.abspath(path)).is_relative_to(package_tree)
                or any(destination == input_path or
                       (destination.is_file() and input_path.is_file() and destination.samefile(input_path))
                       for input_path in protected)):
            raise ValueError(f"Viewer output would replace a protected input: {path}")


def read_index_with_bytes(path: Path, preview: bool, source: Path | None = None) -> tuple[dict, bytes]:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular index file: {path}")
    raw = path.read_bytes()
    index = json.loads(raw)
    if not isinstance(index, dict):
        raise ValueError("The viewer index must be a JSON object.")
    if preview_marker(index) != preview:
        raise ValueError("Use --preview with a preview index and omit it for a release index.")
    if source is not None and "packageRecords" in index:
        index = package_index_builder().verify_index_bytes(source, raw, allow_preview=preview)
    return index, raw


def read_index(path: Path, preview: bool, source: Path | None = None) -> dict:
    index, _ = read_index_with_bytes(path, preview, source)
    return index


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="compare the page with a fresh build without writing")
    parser.add_argument("--preview", action="store_true", help="accept an index marked as a preview")
    args = parser.parse_args(argv)
    index = read_index(args.index, args.preview, args.source)
    page, data = render(index, args.source)
    protect_outputs([args.out], args.index, index, args.source)
    result = write_or_check({args.out: page}, args.check)
    if args.check:
        return result
    print(json.dumps({name: data[name] for name in ("release", "sourceCommit", "triples", "terms")}, indent=2))
    return result


if __name__ == "__main__":
    sys.exit(main())
