"""Build the offline project viewer from a digest-checked source index."""
import argparse
import hashlib
import importlib.util
import json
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
    """Recompute the reviewed index from the selected package folders."""
    builder = package_index_builder()
    modules = index.get("modules")
    if (not isinstance(modules, list) or not all(isinstance(module, str) for module in modules)
            or len(modules) != len(builder.MODULES) or set(modules) != builder.MODULES):
        raise ValueError("The release viewer requires all reviewed release modules. Mark partial builds as previews.")
    rows, commit = index.get("inputs"), index.get("commit")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("The viewer index needs a full Git commit SHA.")
    if not isinstance(rows, list) or not all(
        isinstance(row, dict) and isinstance(row.get("module"), str) and isinstance(row.get("version"), str)
        for row in rows
    ):
        raise ValueError("The release viewer index needs input module and version records.")
    pins = {}
    for row in rows:
        name, version = row["module"], row["version"]
        if pins.setdefault(name, version) != version:
            raise ValueError(f"Multiple viewer input versions for module {name}.")
    if set(pins) != builder.MODULES:
        raise ValueError("The release viewer index needs inputs for every reviewed module.")
    expected = builder.release_index(source, pins, commit)
    if (expected.get("preview", False) is not False
            or {key: value for key, value in expected.items() if key != "preview"}
            != {key: value for key, value in index.items() if key != "preview"}):
        raise ValueError("The release viewer input index differs from the selected packages.")
    return expected["packageRecords"]


def check_release_header(index, records, source, module, data, node):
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
    manifest = records[module]["manifest"]
    path = source / "releases" / module / version / "manifest.json"
    if manifest["path"] != path.relative_to(source).as_posix() or path.resolve() != path:
        raise ValueError(f"The {module} manifest must use its pinned package path.")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["sha256"]:
        raise ValueError(f"The {module} package manifest changed after verification.")
    dependencies = {
        TERM_NAMESPACE + "modules/" + name + "/" + pin
        for name, pin in (json.loads(raw).get("depends_on") or {}).items()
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


def inputs(index: dict, source: Path, records=None) -> tuple[list, dict]:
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
            if not isinstance(record, dict):
                raise ValueError(f"The {module} needs package file records.")
            for role, filename in SUPPORT_FILES.items():
                entry = record.get(role)
                expected = f"releases/{module}/{version}/{filename}"
                if not isinstance(entry, dict) or entry.get("path") != expected:
                    raise ValueError(f"The {module} {role} must use its pinned package path.")
                selected.append(({**entry, "module": module, "version": version}, role))
    for row, role in selected:
        filename = row["path"]
        module = row["module"]
        version = row["version"]
        if not isinstance(module, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", module):
            raise ValueError(f"Invalid module name: {module!r}")
        relative = PurePosixPath(filename)
        path = (source / filename).resolve()
        if (relative.is_absolute() or filename != relative.as_posix() or ".." in relative.parts or "\\" in filename
                or path in contents or not path.is_relative_to(source) or path.suffix != ".ttl"
                or path.relative_to(source).as_posix() != filename):
            raise ValueError(f"Invalid or duplicate viewer input: {filename}")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"Viewer input hash differs: {filename}")
        if not version.strip():
            raise ValueError(f"A module version is required for {filename}")
        if versions.setdefault(module, version) != version:
            raise ValueError(f"Multiple viewer input versions for module {module}.")
        contents[path] = raw
        sources.append((path, module, version, role))
    if versions.keys() != modules:
        raise ValueError("The viewer inputs and declared module set differ.")
    return sorted(sources), contents


def build_data(index: dict, source: Path) -> dict:
    source = source.resolve()
    if not isinstance(index, dict):
        raise ValueError("The viewer index must be a JSON object.")
    preview = index.get("preview", False)
    if type(preview) is not bool:
        raise ValueError("The viewer index preview flag must be true or false.")
    records = index.get("packageRecords") if preview else check_release_index(index, source)
    sources, contents = inputs(index, source, records)
    data = viewer.build_data(source, sources, release=index["release"], verified_contents=contents)
    data["sourceCommit"] = index["commit"]
    data["preview"] = preview
    data["termNamespace"] = TERM_NAMESPACE
    data["moduleHeaders"] = module_headers(data, index["modules"], data["preview"])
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
        if not preview:
            check_release_header(index, records, source, module, data, nodes[iri])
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


def read_index(path: Path, preview: bool, source: Path | None = None) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular index file: {path}")
    raw = path.read_bytes()
    index = json.loads(raw)
    if not isinstance(index, dict) or type(index.get("preview", False)) is not bool:
        raise ValueError("The viewer index must be a JSON object with a boolean preview flag.")
    if index.get("preview", False) != preview:
        raise ValueError("Use --preview with a preview index and omit it for a release index.")
    if source is not None and "packageRecords" in index:
        return package_index_builder().verify_index_bytes(source, raw, allow_preview=preview)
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
    result = write_or_check({args.out: page}, args.check)
    if args.check:
        return result
    print(json.dumps({name: data[name] for name in ("release", "sourceCommit", "triples", "terms")}, indent=2))
    return result


if __name__ == "__main__":
    sys.exit(main())
