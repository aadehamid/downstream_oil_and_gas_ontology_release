#!/usr/bin/env python3
"""Select the exact release packages used by the viewers and store rehearsal."""

import argparse
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile


MODULES = frozenset({
    "core", "data-product", "integration", "kpi", "lane", "logical-model", "market-data",
    "organization", "party", "system", "technical-graph", "transport-mode", "value-stream",
})
AUTHORITY_FILES = (
    "process-authority/downstream_process_map.json",
    "process-authority/office_lanes.json",
    "process-authority/schema/value_stream.schema.json",
    "process-authority/value_stream_commercial_lifecycle.json",
    "process-authority/value_stream_order_to_cash.json",
)
MAPPING_FILE = "mappings.sssom.tsv"
BUNDLE_FILES = ("releases/catalog.ttl", "APQC-NOTICE.txt", "release-approval.json", *AUTHORITY_FILES)
MODULE_NAMESPACE = "https://w3id.org/ds-bp/ontology/modules/"
selector_path = Path(__file__).resolve().parents[3] / "skills/ontology-to-lpg/scripts/package_selection.py"
selector_spec = importlib.util.spec_from_file_location("b72_package_selection", selector_path)
selector = importlib.util.module_from_spec(selector_spec)
selector_spec.loader.exec_module(selector)


def read_pins(path, *, partial=False):
    pins = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        if len(fields) != 2 or fields[0] not in MODULES or not selector.package_version(fields[1], candidate=True):
            raise ValueError(f"{path.name}:{number}: expected a release module and version")
        module, version = fields
        if module in pins:
            raise ValueError(f"{path.name}:{number}: {module} has more than one pin")
        pins[module] = version
    missing = sorted(MODULES - pins.keys())
    if missing and not partial:
        raise ValueError(f"Package pins are missing: {', '.join(missing)}")
    if not pins:
        raise ValueError("Provide at least one package pin")
    return pins


def read_regular(path):
    path = Path(path).absolute()
    if selector.resolve_path(path) != Path(os.path.abspath(path)) or not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    return path.read_bytes()


def operator_directory(path):
    """Resolve an existing operator directory, including aliases to directories."""
    path = Path(path)
    if not path.is_dir():
        raise ValueError(f"Expected an existing directory: {path}")
    return selector.resolve_path(path)


def read_operator_file(path):
    """Allow an operator's directory alias while still refusing a file symlink."""
    path = Path(path)
    return read_regular(operator_directory(path.parent) / path.name)


def read_package_file(source, relative_path):
    relative = Path(relative_path)
    if relative.is_absolute() or ".." in relative.parts or relative.drive:
        raise ValueError(f"Expected a path within the assembled release: {relative}")
    return read_regular(selector.resolve_path(source) / relative)


def verify_file(path, source, digest):
    if hashlib.sha256(read_package_file(source, path.relative_to(source))).hexdigest() != digest:
        raise ValueError(f"Manifest hash does not match: {path.relative_to(source)}")
    return {"path": path.relative_to(source).as_posix(), "sha256": digest}


def candidate_phase(versions):
    if any(not selector.package_version(version, candidate=True) for version in versions):
        raise ValueError("The index contains an ineligible package version")
    phases = {not selector.package_version(version) for version in versions}
    if len(phases) != 1:
        raise ValueError("A package selection must have one phase. It cannot mix issued and candidate packages")
    return phases.pop()


def release_index(source, pins, commit):
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Provide the full Git commit used to assemble the packages")
    if set(pins) - MODULES:
        raise ValueError("Each pin must name a release module")
    candidate_phase(pins.values())
    source = selector.resolve_path(source)
    releases = source / "releases"
    if selector.resolve_path(releases) != releases or not releases.is_dir():
        raise ValueError("The assembled release needs a local releases directory")
    extra = []
    for entry in releases.iterdir():
        if entry.name == "catalog.ttl":
            continue  # Verified against the catalog input below.
        if entry.name not in pins or entry.is_symlink() or not entry.is_dir():
            extra.append(entry.relative_to(releases).as_posix())
            continue
        extra.extend(path.relative_to(releases).as_posix() for path in entry.iterdir()
                     if path.is_symlink() or not path.is_dir())
    if extra:
        raise ValueError(f"Release tree contains files or archive paths outside selected packages: {', '.join(sorted(extra))}.")
    selected = {(module, version) for module, version in pins.items()}
    available = {(folder.parent.name, folder.name) for folder in releases.glob("*/*") if folder.is_dir()}
    if selected != available:
        missing = sorted(selected - available)
        unexpected = sorted(available - selected)
        raise ValueError(f"Package tree does not match the pins. Missing: {missing}. Unexpected: {unexpected}.")
    inputs = []
    support = {}
    for module, version in sorted(pins.items()):
        folder = releases / module / version
        manifest_path = folder / "manifest.json"
        manifest_bytes = read_regular(manifest_path)
        manifest = json.loads(manifest_bytes)
        ontology_iri = MODULE_NAMESPACE + module
        if not isinstance(manifest, dict) or any(manifest.get(key) != value for key, value in {
            "module": module, "version": version, "ontology_iri": ontology_iri,
            "version_iri": f"{ontology_iri}/{version}",
        }.items()):
            raise ValueError(f"{module}: package identity does not match the pin")
        dependencies = manifest.get("depends_on")
        if (not isinstance(dependencies, dict) or module in dependencies
                or any(dependency not in pins or pins[dependency] != required
                       for dependency, required in dependencies.items())):
            raise ValueError(f"{module}: package dependencies do not match the selected pins")
        files = manifest.get("files")
        if not isinstance(files, dict):
            raise ValueError(f"{module}: package manifest needs a files object")
        required_files = {f"{module}.ttl", "shapes.ttl", "catalog.ttl"}
        if not required_files <= files.keys():
            raise ValueError(f"{module}: package manifest omits {sorted(required_files - files.keys())}")
        actual = {path.name for path in folder.iterdir()} - {manifest_path.name}
        if files.keys() != actual:
            raise ValueError(f"{module}: package contents do not match the manifest. "
                             f"Missing: {sorted(files.keys() - actual)}. Unexpected: {sorted(actual - files.keys())}.")
        records = {name: verify_file(folder / name, source, digest) for name, digest in sorted(files.items())}
        inputs.append({"module": module, "version": version,
                       **records[f"{module}.ttl"]})
        support[module] = {
            "manifest": {"path": manifest_path.relative_to(source).as_posix(),
                         "sha256": hashlib.sha256(manifest_bytes).hexdigest()},
            **{name: records[f"{name}.ttl"] for name in ("shapes", "catalog")},
        }
    index = {"release": "Downstream Oil and Gas Business Process Ontology 1.0", "commit": commit,
             "modules": sorted(pins), "inputs": inputs, "packageRecords": support}
    bundle_files = {
        name: hashlib.sha256(read_package_file(source, name)).hexdigest()
        for name in BUNDLE_FILES
        if (source / name).exists() or (source / name).is_symlink()
    }
    if bundle_files:
        index["bundleFiles"] = bundle_files
    return index


def verify_index(source, reviewed, *, allow_preview=False):
    """Recompute a reviewed complete index, or an explicitly allowed file preview."""
    if not isinstance(reviewed, dict):
        raise ValueError("The package index must be a JSON object")
    preview = "preview" in reviewed
    if preview and reviewed["preview"] is not True:
        raise ValueError("The preview marker must be true when present")
    if preview and not allow_preview:
        raise ValueError("Use --preview with a marked preview index")
    rows = reviewed.get("inputs")
    if not isinstance(rows, list) or not rows or any(
        not isinstance(row, dict) or not isinstance(row.get("module"), str) or not isinstance(row.get("version"), str)
        for row in rows
    ):
        raise ValueError("The package index needs one graph for each selected module")
    pins = {row["module"]: row["version"] for row in rows}
    if len(pins) != len(rows):
        raise ValueError("The package index repeats a module")
    if set(pins) - MODULES:
        raise ValueError("The package index names an unknown module")
    if not preview and set(pins) != MODULES:
        raise ValueError("An unmarked index needs the complete package selection")
    if preview and not candidate_phase(pins.values()):
        raise ValueError("A preview index needs candidate package versions")
    expected = release_index(source, pins, reviewed.get("commit"))
    if preview:
        expected["preview"] = True
    if expected != reviewed:
        raise ValueError("The assembled packages differ from the reviewed package index")
    return expected


def document_bytes(document, *, ensure_ascii=True):
    return (json.dumps(document, indent=2, ensure_ascii=ensure_ascii) + "\n").encode("utf-8")


def verify_index_bytes(source, contents, *, allow_preview=False):
    verified = verify_index(source, json.loads(contents), allow_preview=allow_preview)
    if contents != document_bytes(verified):
        raise ValueError("The package index differs from the exact bytes generated by the package builder")
    return verified


def verify_reviewed_index(source, path, *, allow_preview=False):
    return verify_index_bytes(source, read_operator_file(path), allow_preview=allow_preview)


FUSEKI_KEYS = ("jena", "explore_fuseki", "triplestore_fuseki")
EXTERNAL_NEO4J = {"neo4j_env", "target_env", "plugins_dir", "replace_target"}
STORE_SETTINGS = EXTERNAL_NEO4J | set(FUSEKI_KEYS)
MANAGED_STORE_KEYS = {"neo4j", "keep_neo4j", "keep_jena"}
LOCAL_DATASET = re.compile(r"http://(?:127\.0\.0\.1|localhost|\[::1\]):([0-9]{1,5})/([A-Za-z0-9][A-Za-z0-9._-]*)/?")
PATH_SETTINGS = {"projection_config", "out", "robot_jar", "manual_cases", "queries", "rdf_store", "plugins_dir"}


def check_external_settings(settings, folder, root):
    """Check the external rehearsal profile without reading credentials."""
    missing = sorted({"neo4j_env", "target_env", *FUSEKI_KEYS} - settings.keys())
    if missing:
        raise ValueError(f"The external rehearsal profile needs: {', '.join(missing)}")
    if "replace_target" in settings and type(settings["replace_target"]) is not bool:
        raise ValueError("replace_target must be a boolean")
    environments = [outside_bundle(settings[key], folder, root, key) for key in ("neo4j_env", "target_env")]
    if any(path.exists() and not path.is_file() for path in environments):
        raise ValueError("The Neo4j environment paths must name files")
    if same_path(*environments):
        raise ValueError("Use separate env files for the two Neo4j servers")
    datasets = set()
    for key in FUSEKI_KEYS:
        value = settings[key]
        match = LOCAL_DATASET.fullmatch(value) if isinstance(value, str) else None
        if not match or not (0 < int(match[1]) <= 65535):
            raise ValueError(f"{key} must name a local Fuseki dataset on an explicit port")
        datasets.add((int(match[1]), match[2]))
    if len(datasets) != len(FUSEKI_KEYS):
        raise ValueError("Use a separate Fuseki dataset for each rehearsal step")


def valid_path(value):
    return isinstance(value, str) and bool(value.strip())


def outside_bundle(value, folder, root, key):
    if not valid_path(value):
        raise ValueError(f"{key} must be a non-empty path")
    written = (folder / Path(value).expanduser()).absolute()
    resolved = selector.resolve_path(written)
    if selector.path_uses_root(written, root):
        raise ValueError(f"Keep {key} outside the assembled release")
    return resolved


def same_path(first, second):
    first, second = selector.resolve_path(first), selector.resolve_path(second)
    return (os.path.normcase(str(first)) == os.path.normcase(str(second))
            or (first.exists() and second.exists() and first.samefile(second)))


def projection_run(index, source, template, destination, *, external_test_stores=False):
    """Fill the run's data and shapes from the same index the offline viewers read."""
    modules = [row["module"] for row in index["inputs"]]
    if "preview" in index or len(modules) != len(MODULES) or set(modules) != MODULES:
        raise ValueError("A projection run needs a complete unmarked package index")
    candidate = candidate_phase([row["version"] for row in index["inputs"]])
    folder = selector.resolve_path(destination.parent)
    template = selector.resolve_path(template)
    if template.parent != folder:
        raise ValueError("Place the projection template and generated run in the same directory")
    settings = json.loads(template.read_text(encoding="utf-8"))
    if not isinstance(settings, dict):
        raise ValueError("The projection template needs a JSON object")
    blocked = {"databricks"} | MANAGED_STORE_KEYS
    if not external_test_stores:
        blocked |= STORE_SETTINGS
    if forbidden := sorted(settings.keys() & blocked):
        raise ValueError(f"The template's profile does not allow these store settings. Remove: {', '.join(forbidden)}")
    allowed = (PATH_SETTINGS - {"plugins_dir"}) | {"rebuild", "separator"}
    if external_test_stores:
        allowed |= STORE_SETTINGS
    if extra := sorted(settings.keys() - allowed):
        raise ValueError(f"The projection template cannot set the package selection or unknown flags: {extra}")
    for key in sorted((settings.keys() & PATH_SETTINGS) | {"projection_config", "out"}):
        if not valid_path(settings.get(key)):
            raise ValueError(f"{key} must be a non-empty path")
    if "separator" in settings and (not isinstance(settings["separator"], str)
                                    or not re.fullmatch(r"_+", settings["separator"])):
        raise ValueError("separator must be a non-empty string of underscores")
    root = selector.resolve_path(source)
    if external_test_stores:
        check_external_settings(settings, folder, root)
    output_dir = outside_bundle(settings["out"], folder, root, "out")
    if "rebuild" in settings:
        rebuild = settings["rebuild"]
        if not isinstance(rebuild, dict) or set(rebuild) != {"source", "out"} or rebuild["source"] not in ("repo", "jena"):
            raise ValueError("Rebuild requires exactly source (repo or local Jena) and out")
        if rebuild["source"] == "jena" and "jena" not in settings:
            raise ValueError("A rebuild from local Jena requires the external test-store profile")
        rebuild_dir = outside_bundle(rebuild["out"], folder, root, "rebuild.out")
        if same_path(output_dir, rebuild_dir):
            raise ValueError("The projection and rebuild outputs must use different directories")

    def relative(path):
        return Path(os.path.relpath(root / path, folder)).as_posix()

    return {**settings, "mode": "releases", "candidate": candidate, "releases": relative("releases"),
            "data": [relative(row["path"]) for row in index["inputs"]],
            "shapes": [relative(index["packageRecords"][module]["shapes"]["path"]) for module in index["modules"]],
            "release_graphs": ["shapes", "catalog"]}


def protect_output_paths(paths, protected_files, protected_tree):
    """Refuse output paths that could replace protected inputs or alias each other."""
    seen = []
    for path in paths:
        if (path.is_symlink() or selector.path_uses_root(path, protected_tree)
                or any(same_path(path, source) for source in protected_files)):
            raise ValueError(f"Output would replace a protected input: {path}")
        if any(same_path(path, other) for other in seen):
            raise ValueError(f"Output paths must be distinct: {path}")
        seen.append(path)


def write_outputs(outputs, verify, *, ensure_ascii=True):
    documents = [(selector.resolve_path(path.parent) / path.name,
                  document_bytes(document, ensure_ascii=ensure_ascii))
                 for path, document in outputs]
    for path, _ in documents:
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError(f"Expected a regular output file at {path}")
    if verify:
        for path, content in documents:
            if path.read_bytes() != content:
                raise ValueError(f"Selection changed since {path.name} was built")
        return
    staged = []
    with ExitStack() as cleanup:
        for path, content in documents:
            with NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as stream:
                temporary = Path(stream.name)
                cleanup.callback(temporary.unlink, missing_ok=True)
                stream.write(content)
            staged.append((temporary, path))
        # The index is written last. Verification checks both files against the same selection.
        for temporary, path in reversed(staged):
            temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="assembled tree containing releases/")
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--store-template", type=Path)
    parser.add_argument("--store-run", type=Path)
    parser.add_argument("--external-test-stores", action="store_true",
                        help="select the profile for separately started disposable stores")
    parser.add_argument("--preview", action="store_true", help="record a preview index for a complete or partial selection")
    parser.add_argument("--verify", action="store_true", help="compare with existing output instead of rewriting it")
    options = parser.parse_args()
    if bool(options.store_template) != bool(options.store_run):
        parser.error("pass --store-template and --store-run together")
    if options.external_test_stores and not options.store_run:
        parser.error("--external-test-stores needs --store-template and --store-run")
    try:
        paths = [p for p in (options.pins, options.store_template, options.out, options.store_run) if p is not None]
        for i, first in enumerate(paths):
            if any(same_path(first, second) for second in paths[i + 1:]):
                raise ValueError("The pin file, template, index and run must use different paths")
        pins = read_pins(selector.resolve_path(options.pins), partial=options.preview)
        index = release_index(options.source, pins, options.commit)
        if options.preview:
            if not candidate_phase(pins.values()):
                raise ValueError("A preview index needs candidate package versions")
            index["preview"] = True
        run = None
        if options.store_run:
            run = projection_run(index, options.source, options.store_template, options.store_run,
                                 external_test_stores=options.external_test_stores)
        outputs = [(options.out, index)]
        if run is not None:
            outputs.append((options.store_run, run))
        bundle = selector.resolve_path(options.source)
        protected = [options.pins, *(bundle / name for name in BUNDLE_FILES)]
        if options.store_template:
            protected.append(options.store_template)
        protect_output_paths([path for path, _ in outputs], protected, bundle / "releases")
        destinations = ("package-index.json", "projection/rehearsal.json")
        for (path, document), destination in zip(outputs, destinations):
            resolved = selector.resolve_path(path)
            if (selector.path_uses_root(path, bundle)
                    and resolved != bundle / destination
                    and resolved.exists() and not options.verify
                    and (not resolved.is_file() or resolved.read_bytes() != document_bytes(document))):
                raise ValueError(f"Output would replace a protected bundle file: {path}")
        write_outputs(outputs, options.verify)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
