"""Verify the file migration against the frozen predecessor and the assembled release."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import importlib.util
from io import StringIO
import json
import os
import shutil
import stat
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPO = PROJECT.parent
BASELINE = "ddf6b68b614c8ae5cdaeb935fe435562bf2678d0"
APPROVED_EXCLUSIONS = "ds_business_process/migration/owner-approved-exclusions.csv"
SKILL_RECEIPT = "ds_business_process/migration/skills-source.json"
FILE_MAP = "ds_business_process/migration/files.csv"
RELEASE_INDEX = "package-index.json"
PREVIEW_INDEX = "preview-index.json"
CORE_STAGE = "ds_business_process/batches/B70-core-release-shapes/stage_core.py"
TEXT_CHECK_INPUTS = (
    "validation/migrated_text.py", "validation/dsbp_checks.py",
    "registers/company-terms.csv", "registers/company-terms-allowed.csv", "registers/company-terms-added.csv",
)
# A commit made before release 1.0.1 has no added register; its checker reads only company-terms.csv.
OPTIONAL_TEXT_CHECK_INPUTS = ("registers/company-terms-added.csv",)
AUTHORITY_MIGRATIONS = {
    f"business_architecture/business_process/{name}": f"process-authority/{name}"
    for name in (
        "downstream_process_map.json", "office_lanes.json",
        "value_stream_commercial_lifecycle.json", "value_stream_order_to_cash.json",
    )
}
AUTHORITY_MIGRATIONS["business_architecture/schema/value_stream.schema.json"] = (
    "process-authority/schema/value_stream.schema.json"
)
VALUE_STREAM_EXPORTS = {
    "process-authority/value_stream_commercial_lifecycle.json", "process-authority/value_stream_order_to_cash.json",
}
CORE_TRACE = "ds_business_process/registers/core-source-trace.csv"
CORE_TRACE_INPUTS = ("ds_business_process/ontology/core/core.ttl", "ds_business_process/registers/sources.csv")
NEO4J_SPEC = "projection/neo4j-spec.json"
AUTHORITY_GENERATOR_INPUTS = (
    "batches/B72-release-package-inputs/build_index.py",
    "batches/B72-release-package-inputs/process_authority_files.py",
    "process-authority/authority_graph.py",
    "process-authority/build_process_map.py",
    "process-authority/build_value_streams.py",
    "process-authority/office_lanes.json",
    "process-authority/schema/value_stream.schema.json",
)
REGULAR_MODES = {b"100644", b"100755"}
COLUMNS = (
    "path", "disposition", "kind", "target_path", "reason", "basis",
    "company_terms", "env_names", "old_ns_iris", "credential_like",
)
VIEWER_OUTPUTS = {
    "build_candidate.py": ("viewer/index.html", ("viewer/index.html",)),
    "build_reference.py": ("horoi_viewer", (
        "horoi_viewer/index.html", "horoi_viewer/build.json",
        "horoi_viewer/LICENSE.txt", "horoi_viewer/NOTICE.txt",
    )),
}
VIEWER_MIGRATIONS = {"viewer/index.html", "horoi_viewer/index.html", "horoi_viewer/build.json"}
INTAKE_MIGRATIONS = {
    "kpi-intake-form.html", "kpi-intake-form.xlsx", "pick-lists.json",
    "README.md", "for-the-architect.md", "what-we-will-ask-you.md",
    "examples/examples.toml",
    "examples/crack-spreads-pricing.json",
    "examples/crack-spreads-pricing.xlsx",
    "examples/rm-margin-per-barrel.json",
    "examples/rm-margin-per-barrel.xlsx",
    "examples/customer.domain-activation.json",
    "examples/sample-blend-planning.process-map-request.json",
    "examples/sample-equipment-terms.new-module.json",
    "examples/sample-pricing-coordinator.process-map-request.json",
    "examples/sample-products.new-module.json",
}
PROJECTION_MIGRATIONS = {
    "business_architecture/ontology/projection/inferred.nt": "projection/offline/inferred.nt",
    "business_architecture/ontology/projection/projection-manifest.json": "projection/offline/indexed-projection.json",
    "business_architecture/ontology/projection/neo4j-spec.json": NEO4J_SPEC,
}


def baseline_git(repo, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=repo, env=env)


def verify_commit(repo, commit):
    resolved = baseline_git(repo, "rev-parse", "--verify", "--end-of-options", f"{commit}^{{commit}}")
    if resolved.strip() != commit.encode("ascii"):
        raise ValueError(f"Selection must name a Git commit directly: {commit}")


def committed_blob(repo, commit, path):
    entry = baseline_git(repo, "--literal-pathspecs", "ls-tree", "-z", commit, "--", path)
    metadata, separator, name = entry.rstrip(b"\0").partition(b"\t")
    mode, kind, blob = metadata.split() if separator else (None, None, None)
    if name.decode("utf-8") != path or kind != b"blob" or mode not in REGULAR_MODES:
        raise ValueError(f"Expected a committed regular file: {path}")
    return baseline_git(repo, "cat-file", "blob", blob.decode("ascii"))


def tree_entries(repo, ref):
    entries = {}
    for entry in baseline_git(repo, "ls-tree", "-rz", ref).split(b"\0"):
        if entry:
            metadata, name = entry.split(b"\t", 1)
            entries[name.decode("utf-8")] = tuple(metadata.split())
    return entries


def tree_paths(repo, ref):
    return set(tree_entries(repo, ref))


def baseline_modes(repo):
    verify_commit(repo, BASELINE)
    return {path: mode for path, (mode, _, _) in tree_entries(repo, BASELINE).items()}


def baseline_paths(repo):
    return set(baseline_modes(repo))


def collect(shards, read=None):
    rows = []
    for shard in shards:
        data = shard.read_bytes() if read is None else read(shard)
        reader = csv.DictReader(StringIO(data.decode("utf-8"), newline=""))
        if reader.fieldnames != list(COLUMNS):
            raise ValueError(f"Unexpected file map columns: {shard}")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Incomplete file map row: {shard}:{reader.line_num}")
            rows.append(row)
    return sorted(rows, key=lambda row: row["path"])


def safe_relative(name):
    relative = PurePosixPath(name)
    if (not name or relative.is_absolute() or relative.as_posix() != name
            or ".." in relative.parts or ":" in name or chr(92) in name):
        return None
    return relative


def regular_target(root, name):
    relative = safe_relative(name)
    if relative is None:
        return None
    path = root.joinpath(*relative.parts)
    return path if path.resolve() == path and path.is_file() else None


def indexed_core_stage(repo, source_commit):
    """Load the committed staging transform when the operator checkout uses those same bytes."""
    operator_commit = baseline_git(repo, "rev-parse", "--verify", "HEAD").decode("ascii").strip()
    operator_bytes = committed_blob(repo, operator_commit, CORE_STAGE)
    source_bytes = committed_blob(repo, source_commit, CORE_STAGE)
    if operator_bytes != source_bytes:
        raise ValueError(
            f"Core staging differs between the audit checkout ({operator_commit}) and package source "
            f"({source_commit}). Run the audit from a checkout of the package source commit."
        )
    scope = {"__name__": "migration_core_stage", "__file__": str(repo / CORE_STAGE)}
    exec(compile(operator_bytes, f"{operator_commit}:{CORE_STAGE}", "exec"), scope)
    return scope["prepare_core"]


def verify_package_artifacts(root, index, index_builder):
    """Compare indexed graphs to their source commit and rebuild the collection catalog."""
    from rdflib import Graph, Literal, URIRef
    from rdflib.compare import isomorphic
    from rdflib.namespace import DCAT, DCTERMS, OWL, RDF

    scripts = [str(REPO / "skills/ontology/scripts"), str(HERE.parent / "B72-release-package-inputs")]
    sys.path[:0] = scripts
    try:
        import build_catalog
        import build_package
        from core_reports import verify_reports
    finally:
        del sys.path[:len(scripts)]

    commit = index["commit"]
    verify_commit(REPO, commit)
    stage_core = indexed_core_stage(REPO, commit) if any(row["module"] == "core" for row in index["inputs"]) else None
    source_paths = set(baseline_git(
        REPO, "--literal-pathspecs", "ls-tree", "-r", "--name-only", "-z", commit, "--",
        "ds_business_process/ontology",
    ).decode("utf-8").split("\0"))

    def source(relative):
        return committed_blob(REPO, commit, f"ds_business_process/ontology/{relative}")

    def turtle(payload):
        return Graph().parse(data=payload.decode("utf-8"), format="turtle")

    if "releases/catalog.ttl" in index.get("bundleFiles", {}):
        catalog = turtle(index_builder.read_package_file(root, "releases/catalog.ttl"))
        catalogs = set(catalog.subjects(RDF.type, DCAT.Catalog))
        if len(catalogs) != 1:
            raise ValueError("The collection catalog must describe exactly one catalog.")
        (identifier,) = catalogs
        titles = set(catalog.objects(identifier, DCTERMS.title))
        descriptions = set(catalog.objects(identifier, DCTERMS.description))
        if len(titles) != 1 or len(descriptions) != 1:
            raise ValueError("The collection catalog needs one title and description.")
        expected, problems = build_catalog.build(
            root / "releases", str(next(iter(titles))), str(next(iter(descriptions))))
        if problems:
            raise ValueError("Package catalog records: " + "; ".join(problems))
        if not isomorphic(catalog, Graph().parse(data=expected, format="turtle")):
            raise ValueError("The collection catalog does not match the selected package catalog records.")

    for row in index["inputs"]:
        module = row["module"]
        relative = PurePosixPath(row["path"])
        records = index["packageRecords"][module]
        manifest = json.loads(index_builder.read_package_file(root, records["manifest"]["path"]))
        expected_dependencies = set() if module == "core" else set(json.loads(
            source(f"{module}/manifest.json"))["requires"])
        if set(manifest["depends_on"]) != expected_dependencies:
            raise ValueError(f"{module}: manifest dependencies differ from the source commit.")
        mapping = index_builder.MAPPING_FILE
        mapping_path = f"ds_business_process/ontology/{module}/{mapping}"
        packaged_mapping = mapping in manifest["files"]
        if packaged_mapping != (mapping_path in source_paths) or (
                packaged_mapping and index_builder.read_package_file(root, relative.with_name(mapping))
                != source(f"{module}/{mapping}")):
            raise ValueError(f"{module}: packaged SSSOM mapping table differs from the source commit.")
        actual = turtle(index_builder.read_package_file(root, relative))
        expected = turtle(source(f"{module}/{module}.ttl"))
        if module == "core":
            expected = stage_core(expected)
        header = URIRef(manifest["ontology_iri"])
        expected_pins = {URIRef(f"{index_builder.MODULE_NAMESPACE}{name}/{version}")
                         for name, version in manifest["depends_on"].items()}
        if (set(actual.subjects(RDF.type, OWL.Ontology)) != {header}
                or set(actual.objects(header, OWL.versionIRI)) != {URIRef(manifest["version_iri"])}
                or set(actual.objects(header, OWL.versionInfo)) != {Literal(manifest["version"])}
                or set(actual.objects(header, DCTERMS.requires)) != expected_pins
                or len(actual) != manifest.get("triples")):
            raise ValueError(f"{module}: packaged ontology identity, pins or triple count differ from its manifest.")
        stripped = Graph() + actual
        publication = (set(build_package.HEADER_SET) | {DCTERMS.rights}) - {DCTERMS.title, DCTERMS.description}
        for predicate in publication:
            stripped.remove((header, predicate, None))
            expected.remove((header, predicate, None))
        if not isomorphic(expected, stripped):
            raise ValueError(f"{module}: packaged ontology graph differs from the source commit.")
        actual_shapes = turtle(index_builder.read_package_file(root, records["shapes"]["path"]))
        if not isomorphic(actual_shapes, turtle(source(f"{module}/{module}-shapes.ttl"))):
            raise ValueError(f"{module}: packaged shapes graph differs from the source commit.")
        jsonld = index_builder.read_package_file(root, relative.with_suffix(".jsonld"))
        if jsonld != build_package.jsonld(build_package.stable_graph(actual)).encode("utf-8"):
            raise ValueError(f"{module}: JSON-LD differs from the packaged ontology graph.")
        if module == "core":
            contents = turtle(index_builder.read_package_file(root, records["catalog"]["path"]))
            verify_reports(actual, contents, manifest,
                           lambda name: index_builder.read_package_file(root, relative.with_name(name)))


def package_index_builder():
    spec = importlib.util.spec_from_file_location(
        "migration_package_index", HERE.parent / "B72-release-package-inputs/build_index.py")
    index_builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(index_builder)
    return index_builder


def verify_authority_generator_source(commit):
    for relative in AUTHORITY_GENERATOR_INPUTS:
        path = f"ds_business_process/{relative}"
        working = regular_target(REPO, path)
        if working is None or working.read_bytes() != committed_blob(REPO, commit, path):
            raise ValueError(f"Process authority generator input differs from the indexed commit: {relative}")


def indexed_targets(root, path, *, preview=False, expected_commit=None):
    index_builder = package_index_builder()
    index_bytes = index_builder.read_operator_file(path)
    index = index_builder.verify_index_bytes(root, index_bytes, allow_preview=preview)
    if expected_commit and index["commit"] != expected_commit:
        raise ValueError("The verified package index does not describe the source checkout commit.")
    verify_package_artifacts(root, index, index_builder)
    authority_paths = set(index.get("bundleFiles", {})) & set(index_builder.AUTHORITY_FILES)
    if authority_paths:
        if authority_paths != set(index_builder.AUTHORITY_FILES):
            raise ValueError("The package index lists an incomplete process authority export.")
        verify_authority_generator_source(index["commit"])
        scripts = str(HERE.parent / "B72-release-package-inputs")
        sys.path.insert(0, scripts)
        try:
            from process_authority_files import authority_bytes
        finally:
            sys.path.remove(scripts)
        module_inputs = {row["module"]: row["path"] for row in index["inputs"]}
        for relative, expected in authority_bytes(root, module_inputs, index_builder.read_package_file).items():
            if index_builder.read_package_file(root, relative) != expected:
                raise ValueError(f"Process authority export differs from the indexed source graphs: {relative}")
    files = {name: name for name in index.get("bundleFiles", {}) if name.startswith("releases/")}
    for module, records in index["packageRecords"].items():
        manifest_path = PurePosixPath(records["manifest"]["path"])
        manifest = json.loads(index_builder.read_package_file(root, manifest_path))
        for name in (*manifest["files"], manifest_path.name):
            files[f"releases/{module}/{name}"] = manifest_path.with_name(name).as_posix()
    files.update({path: path for path in authority_paths})
    marked_preview = index.get("preview", False)
    bundled_index = PREVIEW_INDEX if marked_preview else RELEASE_INDEX
    index_copy = regular_target(root, bundled_index)
    if index_copy is not None and index_copy.read_bytes() == index_bytes:
        files[RELEASE_INDEX] = bundled_index
    return files, marked_preview, index_bytes


def verified_viewer_targets(root, index, *, preview):
    """Resolve assembled outputs only after the viewer builders verify their bytes."""
    verified = {}
    scripts = HERE.parent / "B69-offline-viewer"
    preview_flag = ["--preview"] if preview else []
    for script, (destination, outputs) in VIEWER_OUTPUTS.items():
        paths = [root / output for output in outputs]
        if not any(path.exists() or path.is_symlink() for path in paths):
            continue
        if not all(regular_target(root, output) for output in outputs):
            raise ValueError(f"Missing or unsafe viewer output under {destination}.")
        result = subprocess.run(
            [sys.executable, str(scripts / script), "--source", str(root), "--index", str(index),
             "--out", str(root / destination), "--check", *preview_flag],
            capture_output=True, text=True,
        )
        if result.returncode:
            raise ValueError(f"Assembled viewer failed verification: {destination}\n{result.stderr.strip()}")
        verified.update({output: output for output in outputs if output in VIEWER_MIGRATIONS})
    return verified


def verified_skill_targets(root, repo, commit, *, preview=False):
    assembled = root / "migration" / "skills-source.json"
    if not assembled.exists() and not assembled.is_symlink() and not (root / "skills").exists():
        return {}
    if commit is None:
        path = regular_target(repo, SKILL_RECEIPT)
        if path is None:
            raise ValueError("Skill verification needs a regular source checkout receipt.")
        receipt = path.read_bytes()
    else:
        receipt = committed_blob(repo, commit, SKILL_RECEIPT)
    spec = importlib.util.spec_from_file_location(
        "release_skills", HERE.parent / "B71-skill-bundle/stage_skills.py")
    skills = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(skills)
    return skills.verify_receipt(root, receipt, allow_preview=preview)


def verified_intake_targets(root, index, *, preview):
    output = root / "intake"
    if not output.exists() and not output.is_symlink():
        return {}
    script = PROJECT / "intake/render_pack.py"
    options = ["--preview"] if preview else []
    result = subprocess.run(
        [sys.executable, "-B", str(script), "--source", str(root), "--index", str(index),
         "--out", str(output), "--verify", *options],
        capture_output=True, text=True,
    )
    if result.returncode:
        raise ValueError(f"Assembled intake pack failed verification:\n{result.stderr.strip()}")
    return {f"kpi-intake/{name}": f"intake/{name}" for name in INTAKE_MIGRATIONS}


def verified_projection_targets(release, index_bytes, *, preview):
    scripts = str(HERE.parent / "B72-release-package-inputs")
    sys.path.insert(0, scripts)
    try:
        from retain_projection_outputs import verified_retained
        verified = verified_retained(release, index_bytes, preview=preview)
        staged = release / NEO4J_SPEC
        if staged.exists() or staged.is_symlink():
            try:
                from export_neo4j_spec import verified_staged
            except ModuleNotFoundError as error:
                if error.name != "jsonschema":
                    raise
                raise ValueError("The staged Neo4j specification requires jsonschema for verification.") from None
            verified.update(verified_staged(release, index_bytes, preview=preview))
        return verified
    finally:
        sys.path.remove(scripts)


def package_alias(row):
    """Resolve a predecessor package artifact to the corresponding assembled artifact."""
    target = row["target_path"]
    source = PurePosixPath(row["path"]).parts
    prefix = ("business_architecture", "ontology", "releases")
    expected = None
    aliases = set()
    if source == (*prefix, "catalog.ttl"):
        expected = "releases/catalog.ttl"
    if source == ("business_architecture", "ontology", "release", "core-vocabulary.ttl"):
        expected = "releases/core/core.ttl"
    if len(source) == 6 and source[:3] == prefix:
        _, _, _, module, _, name = source
        packaged = {"CHANGELOG.md", "catalog.ttl", "manifest.json", "shapes.ttl",
                    f"{module}.ttl", f"{module}.jsonld"}
        if name in packaged:
            working = f"ds_business_process/ontology/{module}/"
            aliases.add(working + name)
            if name == "shapes.ttl":
                aliases.add(working + f"{module}-shapes.ttl")
        expected = f"releases/{module}/{name}"
    if expected is None:
        if not target.removeprefix("ds_business_process/").startswith("releases/"):
            return None
        parts = PurePosixPath(target).parts
        if (row["disposition"] == "superseded" and target.startswith("releases/") and safe_relative(target) is not None
                and (target == "releases/catalog.ttl" or len(parts) == 3)):
            return target
    if row["disposition"] not in {"migrate-generalized", "superseded"}:
        raise ValueError(f"Invalid package artifact disposition: {row['path']}")
    if target not in aliases and target != expected:
        raise ValueError(f"Package artifact target does not match its predecessor: {row['path']} -> {target}")
    return expected


def source_bytes(repo, target, source_tree):
    if source_tree is not None:
        mode, kind, blob = source_tree.get(target, (None, None, None))
        if mode not in REGULAR_MODES or kind != b"blob":
            raise ValueError(f"Expected a committed regular file: {target}")
        return baseline_git(repo, "cat-file", "blob", blob.decode("ascii"))
    path = regular_target(repo, target)
    if path is None:
        raise ValueError(f"Expected a regular source file: {target}")
    return path.read_bytes()


def audit(rows, expected, repo, release=None, release_targets=None, *, source_tree=None,
          predecessor_modes=None, skill_modes=None, text_scan=None):
    counts = Counter(row["path"] for row in rows)
    missing = sorted(expected - counts.keys())
    findings = [f"Unknown predecessor path: {path}" for path in sorted(counts.keys() - expected)]
    findings += [f"Duplicate disposition: {path}" for path, count in sorted(counts.items()) if count > 1]
    resolved = []
    scanned = {}
    for row in rows:
        old, target, disposition = (row[name] for name in ("path", "target_path", "disposition"))
        migrated = disposition in ("migrate-as-is", "migrate-generalized")
        scan = text_scan is not None and migrated
        actual = None
        scan_columns = dict.fromkeys(COLUMNS[-4:], "") if text_scan is not None else {}
        if not row["reason"].strip() or not row["basis"].strip():
            findings.append(f"Missing reason or basis: {old}")
        if old in VIEWER_MIGRATIONS and (disposition, row["kind"], target) != (
                "migrate-generalized", "rebuilt", f"ds_business_process/{old}"):
            findings.append(f"Invalid assembled viewer disposition: {old}")
        release_name = target.removeprefix("ds_business_process/")
        authority = AUTHORITY_MIGRATIONS.get(old)
        if authority and (
            target != f"ds_business_process/{authority}" or disposition not in {"migrate-as-is", "migrate-generalized"}
        ):
            findings.append(f"Invalid assembled process authority disposition: {old} -> {target}")
        if release_name in AUTHORITY_MIGRATIONS.values() and release_name != authority:
            findings.append(f"Target is reserved for a verified process authority export: {old} -> {target}")
        if old == "release.json" and (disposition, row["kind"], target) != (
                "migrate-generalized", "rebuilt", RELEASE_INDEX):
            findings.append(f"Invalid assembled release index disposition: {old} -> {target}")
        if release_name in {RELEASE_INDEX, PREVIEW_INDEX} and old != "release.json":
            findings.append(f"Target is reserved for the predecessor release record: {old} -> {target}")
        projection = PROJECTION_MIGRATIONS.get(old)
        reserved_projection = (release_name.startswith("projection/offline/")
                               or release_name in PROJECTION_MIGRATIONS.values())
        if reserved_projection and projection != release_name:
            findings.append(f"Target is reserved for verified projection outputs: {old} -> {target}")
        if release_name in {f"intake/{name}" for name in INTAKE_MIGRATIONS} and old != release_name.replace(
                "intake/", "kpi-intake/", 1):
            findings.append(f"Target is reserved for verified intake outputs: {old} -> {target}")
        if projection and (disposition, row["kind"], target) != ("migrate-generalized", "rebuilt", projection):
            findings.append(f"Invalid retained projection disposition: {old}")
        intake_file = old.removeprefix("kpi-intake/")
        assembled_intake = old.startswith("kpi-intake/") and intake_file in INTAKE_MIGRATIONS
        if assembled_intake and (disposition, row["kind"], target) != (
                "migrate-generalized", "rebuilt", f"ds_business_process/intake/{intake_file}"):
            findings.append(f"Invalid assembled intake disposition: {old}")
        if old.startswith("skills/") and disposition in ("migrate-as-is", "migrate-generalized") and target != old:
            findings.append(f"Invalid assembled skill target: {old} -> {target}")
        if disposition == "exclude":
            if row["kind"] != "excluded" or target:
                findings.append(f"Invalid exclusion: {old}")
        elif disposition == "superseded" and row["kind"] != "excluded":
            findings.append(f"Invalid supersession: {old}")
        elif disposition in ("migrate-as-is", "migrate-generalized") or (disposition == "superseded" and target):
            if disposition in ("migrate-as-is", "migrate-generalized"):
                kinds = {"as-is"} if disposition == "migrate-as-is" else {"generalized", "rebuilt"}
                if row["kind"] not in kinds:
                    findings.append(f"Wrong migration kind: {old} -> {row['kind']}")
            alias = package_alias(row)
            if alias is None:
                if old == "release.json":
                    alias = RELEASE_INDEX
                elif projection:
                    alias = projection
                elif old in VIEWER_MIGRATIONS or assembled_intake or (old.startswith("skills/") and target == old):
                    alias = old
                elif release_name in VIEWER_MIGRATIONS or release_name.startswith("skills/"):
                    alias = release_name
                elif release and authority:
                    alias = authority
            root = release if alias else repo
            if alias:
                target = (release_targets or {}).get(alias, "")
            if not alias and source_tree is not None:
                mode, kind, blob = source_tree.get(target, (None, None, None))
                if safe_relative(target) is None or mode not in REGULAR_MODES or kind != b"blob":
                    findings.append(f"Target is not a regular file at the source commit: {old} -> {target}")
                elif scan or (disposition == "migrate-as-is" and old in expected):
                    actual = baseline_git(repo, "cat-file", "blob", blob.decode("ascii"))
                    if disposition == "migrate-as-is" and old in expected:
                        findings.extend(as_is_findings(repo, old, actual, mode, predecessor_modes))
            else:
                artifact = regular_target(root, target) if root else None
                if artifact is None:
                    findings.append(f"Missing or unsafe target: {old} -> {row['target_path']}")
                elif scan or (disposition == "migrate-as-is" and old in expected):
                    actual = artifact.read_bytes()
                    if disposition == "migrate-as-is" and old in expected:
                        recorded = (skill_modes or {}).get(target) if alias else None
                        mode = (recorded.encode("ascii") if recorded else
                                b"100755" if artifact.stat().st_mode & stat.S_IXUSR else b"100644")
                        findings.extend(as_is_findings(repo, old, actual, mode, predecessor_modes))
            if scan and actual is not None:
                key = (bool(alias), target)
                if key not in scanned:
                    origin = "bundle" if alias else "source"
                    try:
                        if authority == alias == target and target in VALUE_STREAM_EXPORTS:
                            scanned[key] = text_scan(target, actual, verified_value_stream=True)
                        elif not alias and target == CORE_TRACE:
                            inputs = tuple(source_bytes(repo, path, source_tree) for path in CORE_TRACE_INPUTS)
                            scanned[key] = text_scan(target, actual, core_trace_inputs=inputs)
                        elif alias == target and target in VIEWER_MIGRATIONS and target.endswith(".html"):
                            scanned[key] = text_scan(target, actual, verified_viewer=True)
                        elif alias == target and target.startswith("skills/") and target.endswith(".rml.ttl"):
                            parent = PurePosixPath(target).parent
                            sources = {PurePosixPath(verified).name for verified in (release_targets or {}).values()
                                       if PurePosixPath(verified).parent == parent}
                            scanned[key] = text_scan(target, actual, packaged_rml_sources=sources)
                        else:
                            scanned[key] = text_scan(target, actual)
                    except ValueError as error:
                        scanned[key] = scan_columns
                        findings.append(f"V5 migrated text ({origin}): {target}: {error}")
                    issues = ", ".join(f"{name}={value}" for name, value in scanned[key].items() if value)
                    if issues:
                        findings.append(f"V5 migrated text ({origin}): {target}: {issues}")
                scan_columns = scanned[key]
        elif disposition != "superseded":
            findings.append(f"Unknown disposition: {old} -> {disposition}")
        resolved.append(dict(row, target_path=target, **scan_columns))
    return resolved, missing, findings


def as_is_findings(repo, old, actual, mode, predecessor_modes):
    findings = []
    if actual != baseline_git(repo, "cat-file", "blob", f"{BASELINE}:{old}"):
        findings.append(f"As-is target differs from the predecessor: {old}")
    if predecessor_modes is not None and mode != predecessor_modes[old]:
        findings.append(f"As-is target changes the predecessor's Git file mode: {old}")
    return findings


def excluded_rows(rows):
    return sorted((row for row in rows if row["disposition"] in {"exclude", "superseded"}),
                  key=lambda row: row["path"])


def map_text(rows):
    stream = StringIO()
    writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def verify_owner_exclusions(rows, repo, commit, tracked, *, preview_targets=None):
    exclusions = excluded_rows(rows)
    if not exclusions and APPROVED_EXCLUSIONS not in tracked:
        return
    if APPROVED_EXCLUSIONS not in tracked:
        raise ValueError("The selected source commit needs the owner's approved exclusion list.")
    approved = committed_blob(repo, commit, APPROVED_EXCLUSIONS)
    if approved == map_text(exclusions).encode("utf-8"):
        return
    if preview_targets:
        previous = [dict(row, target_path=preview_targets.get(row["target_path"], row["target_path"]))
                    for row in exclusions]
        if approved == map_text(previous).encode("utf-8"):
            return
    raise ValueError("The owner's approved exclusion list differs from the current ledger rows.")


def approved_preview_targets(preview, issued, issued_index_bytes, commit):
    """Map equivalent issued ontology graphs back to their approved preview paths."""
    indexer = package_index_builder()
    _, marked, preview_bytes = indexed_targets(
        preview, preview / PREVIEW_INDEX, preview=True, expected_commit=commit)
    if not marked:
        raise ValueError("Use the marked preview approved for the issued cut.")
    before = json.loads(preview_bytes)
    after = json.loads(issued_index_bytes)
    approval_bytes = indexer.read_package_file(issued, "release-approval.json")
    if after.get("bundleFiles", {}).get("release-approval.json") != sha256(approval_bytes).hexdigest():
        raise ValueError("The issued index must bind the approved cut plan.")
    scripts = str(HERE.parent / "B72-release-package-inputs")
    sys.path.insert(0, scripts)
    try:
        from assemble_issued import cut_plan, verify_preview_graphs
    finally:
        sys.path.remove(scripts)
    plan = cut_plan(approval_bytes, before, preview_bytes)
    issued_versions = {entry["module"]: entry["version"] for entry in after["inputs"]}
    planned_versions = {module: record["version"] for module, record in plan["modules"].items()}
    if (after.get("preview") or after["commit"] != commit or issued_versions != planned_versions
            or indexer.candidate_phase(issued_versions.values())):
        raise ValueError("The issued package versions must match the approved cut plan.")
    verify_preview_graphs(preview, before, issued, after)
    return {
        current["path"]: prior["path"]
        for prior, current in zip(before["inputs"], after["inputs"], strict=True)
        if current["path"] != prior["path"]
    }


def write_map(path, rows):
    stream = tempfile.NamedTemporaryFile(mode="w", newline="", encoding="utf-8", dir=path.parent,
                                         delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(map_text(rows))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def git_metadata_dirs(repo):
    paths = baseline_git(repo, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir")
    return tuple(Path(path).resolve() for path in paths.decode("utf-8").splitlines())


def protect_map_output(output, repo, release, index, tracked, rows, *, review, git_dirs=()):
    if output is None:
        return
    repo = repo.resolve()
    resolved = output.resolve()
    protected = [repo / APPROVED_EXCLUSIONS, repo / SKILL_RECEIPT]
    if index is not None:
        protected.append(index)
    if output.is_symlink() or any(str(resolved).casefold() == str(path.resolve()).casefold() for path in protected):
        raise ValueError("Write file maps and review exports separately from their input files.")
    for root in (repo / ".git", *git_dirs):
        prefix = str(root.resolve()).casefold()
        if any(str(path).casefold() == prefix for path in (resolved, *resolved.parents)):
            raise ValueError("The output would replace Git metadata.")
    protected_trees = [*git_dirs]
    if release is not None:
        protected_trees.append(release)
    if protected_trees:
        verifier = package_index_builder()
        for root in protected_trees:
            verifier.protect_output_paths([output], [], root)
    name = str(resolved).casefold()
    migration = str((PROJECT / "migration").resolve()).casefold()
    if str(resolved.parent).casefold() == migration and resolved.name.casefold().endswith("-files.csv"):
        raise ValueError("The output path is reserved for a migration ledger.")
    if any(name == str((repo / row["target_path"]).resolve()).casefold() for row in rows if row["target_path"]):
        raise ValueError("The output would replace a migration successor.")
    if not review and resolved == (repo / FILE_MAP).resolve():
        return
    if name in {str((repo / path).resolve()).casefold() for path in tracked}:
        raise ValueError("The output would replace a tracked source file.")


def migrated_text_scan(project=HERE.parents[1]):
    path = project / TEXT_CHECK_INPUTS[0]
    spec = importlib.util.spec_from_file_location("dsbp_migrated_text", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.MigratedTextScan()


def bundle_receipt(root):
    """Record bundle directories, file bytes and executable bits without following links."""
    receipt = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        mode = path.lstat().st_mode
        if safe_relative(relative) is None:
            raise ValueError(f"Unexpected bundle path: {relative}")
        if stat.S_ISDIR(mode):
            receipt[relative] = ("directory", bool(mode & stat.S_IXUSR))
            continue
        if not stat.S_ISREG(mode):
            raise ValueError(f"Expected a regular bundle file: {relative}")
        with path.open("rb") as stream:
            digest = sha256()
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        receipt[relative] = (digest.hexdigest(), bool(mode & stat.S_IXUSR))
    return receipt


def snapshot_bundle(root, snapshot):
    receipt = bundle_receipt(root)
    shutil.copytree(root, snapshot, symlinks=True)
    if bundle_receipt(snapshot) != receipt:
        raise ValueError("The assembled bundle changed while creating the audit snapshot.")
    return receipt


def audit_selection(rows, expected, repo, release, index, commit, source_tree, predecessor_modes,
                    *, inventory=False, preview=False, scan_text=False, approved_preview=None):
    check_text = scan_text or not inventory
    indexer = package_index_builder()
    if approved_preview is not None:
        approved_preview = indexer.operator_directory(approved_preview)
        if any(indexer.selector.path_uses_root(approved_preview, protected)
               or indexer.selector.path_uses_root(protected, approved_preview)
               for protected in (repo, release)):
            raise ValueError("The approved preview must be separate from the checkout and issued release.")
    default_temp = Path.home() / "AppData/Local/Temp" if os.name == "nt" else Path("/tmp")
    parent = Path(os.getenv("TMPDIR") or os.getenv("TEMP") or os.getenv("TMP") or default_temp)
    for protected in (repo, release, approved_preview):
        if protected is not None and indexer.selector.path_uses_root(parent, protected):
            raise ValueError("The audit snapshot must be outside the checkout and release tree.")
    if release:
        release = indexer.operator_directory(release)
    with tempfile.TemporaryDirectory(prefix="dsbp-file-audit-", dir=indexer.operator_directory(parent)) as directory:
        scratch = Path(directory).resolve()
        selected_release, selected_index = release, index
        if release:
            selected_release = scratch / "bundle"
            selected_index = scratch / "operator-index.json"
            # Keep verification and scanning on the same private bytes for all bundle artifact types.
            receipt = snapshot_bundle(release, selected_release)
            read_index = indexer.read_operator_file
            index_contents = read_index(index)
            selected_index.write_bytes(index_contents)
        scan = None
        if check_text:
            if inventory:
                scan = migrated_text_scan()
            else:
                policy = scratch / "policy"
                for relative in TEXT_CHECK_INPUTS:
                    destination = policy / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        data = committed_blob(repo, commit, f"ds_business_process/{relative}")
                    except ValueError:
                        if relative not in OPTIONAL_TEXT_CHECK_INPUTS:
                            raise
                        continue
                    destination.write_bytes(data)
                scan = migrated_text_scan(policy)

        aliases = {}
        skill_modes = {}
        if selected_release:
            aliases, marked_preview, index_bytes = indexed_targets(
                selected_release, selected_index, preview=preview,
                expected_commit=commit if not inventory else None)
            aliases.update(verified_viewer_targets(selected_release, selected_index, preview=marked_preview))
            aliases.update(verified_intake_targets(selected_release, selected_index, preview=marked_preview))
            skill_modes = verified_skill_targets(
                selected_release, repo, None if inventory else commit, preview=marked_preview)
            aliases.update({path: path for path in skill_modes})
            if any(row["path"] in PROJECTION_MIGRATIONS for row in rows):
                aliases.update(verified_projection_targets(selected_release, index_bytes, preview=marked_preview))
        result = audit(
            rows, expected, repo, selected_release, aliases, source_tree=None if inventory else source_tree,
            predecessor_modes=predecessor_modes, skill_modes=skill_modes, text_scan=scan)
        if approved_preview is not None and not result[1] and not result[2]:
            selected_preview = scratch / "approved-preview"
            preview_receipt = snapshot_bundle(approved_preview, selected_preview)
            previous = approved_preview_targets(selected_preview, selected_release, index_bytes, commit)
            verify_owner_exclusions(result[0], repo, commit, source_tree.keys(), preview_targets=previous)
            if (bundle_receipt(selected_preview) != preview_receipt
                    or bundle_receipt(approved_preview) != preview_receipt):
                raise ValueError("The approved preview changed during the migration audit.")
        if release:
            if bundle_receipt(selected_release) != receipt or read_index(selected_index) != index_contents:
                raise ValueError("The audit snapshot changed during verification.")
            if bundle_receipt(release) != receipt or read_index(index) != index_contents:
                raise ValueError("The assembled bundle or index changed during verification.")
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", action="store_true", help="print an audit without writing a file map")
    parser.add_argument("--preview", action="store_true", help="allow a marked preview index during an inventory")
    parser.add_argument("--scan-text", action="store_true", help="scan available migrated text during an inventory")
    parser.add_argument("--release-tree", type=Path)
    parser.add_argument("--package-index", type=Path)
    parser.add_argument("--approved-preview", type=Path, help="approved marked preview directory for the issued cut")
    parser.add_argument("--out", type=Path, default=PROJECT / "migration/files.csv")
    parser.add_argument("--exclusions-out", type=Path, help="export the complete exclusion list for owner review")
    args = parser.parse_args()
    if bool(args.release_tree) != bool(args.package_index) or (args.preview and not args.inventory):
        parser.error("Provide the release tree and package index together. --preview requires --inventory.")
    if not args.inventory and not args.release_tree:
        parser.error("The final map requires an assembled release and its verified package index.")
    if args.exclusions_out and not args.inventory:
        parser.error("--exclusions-out requires --inventory.")
    if args.approved_preview is not None and (args.inventory or args.preview or not args.release_tree):
        parser.error("--approved-preview requires a final issued file map.")
    repo = REPO.resolve()
    release = args.release_tree.resolve() if args.release_tree else None
    shards = sorted((PROJECT / "migration").glob("*-files.csv"))
    try:
        predecessor_modes = baseline_modes(repo)
        expected = set(predecessor_modes)
        commit = baseline_git(repo, "rev-parse", "HEAD").decode().strip()
        if not args.inventory:
            verify_commit(repo, commit)
        source_tree = tree_entries(repo, commit)
        tracked = set(source_tree)
        if args.inventory:
            rows = collect(shards)
        else:
            if baseline_git(repo, "status", "--porcelain", "--untracked-files=no"):
                raise ValueError("The final file map requires a clean tracked source checkout.")
            uncommitted = sorted(path.relative_to(REPO).as_posix() for path in shards
                                 if path.relative_to(REPO).as_posix() not in tracked)
            if uncommitted:
                raise ValueError(f"Migration ledgers absent from the source commit: {', '.join(uncommitted)}")
            ledger_dir = (PROJECT / "migration").relative_to(REPO).as_posix()
            committed = sorted(path for path in tracked if PurePosixPath(path).parent.as_posix() == ledger_dir
                               and path.endswith("-files.csv"))
            rows = collect(committed, lambda path: committed_blob(repo, commit, path))
        output = args.exclusions_out if args.inventory else args.out
        protect_map_output(output, repo, release, args.package_index, tracked, rows, review=args.inventory,
                           git_dirs=git_metadata_dirs(repo) if output is not None else ())
        if args.approved_preview is not None:
            indexer = package_index_builder()
            indexer.protect_output_paths([output], [], indexer.operator_directory(args.approved_preview))
        resolved, missing, findings = audit_selection(
            rows, expected, repo, release, args.package_index, commit, source_tree, predecessor_modes,
            inventory=args.inventory, preview=args.preview, scan_text=args.scan_text, approved_preview=args.approved_preview)
    except (KeyError, OSError, TypeError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    print(f"{len(expected) - len(missing)} of {len(expected)} predecessor paths recorded.")
    if args.scan_text or not args.inventory:
        scanned_rows = sum(row["company_terms"] != "" for row in resolved)
        print(f"V5 migrated text scanned for {scanned_rows} predecessor rows.")
    for path in missing:
        print(f"Missing predecessor path: {path}")
    for finding in findings:
        print(finding)
    if missing or findings:
        return 1
    try:
        if args.exclusions_out:
            write_map(args.exclusions_out, excluded_rows(resolved))
        if not args.inventory:
            if args.approved_preview is None:
                verify_owner_exclusions(resolved, repo, commit, tracked)
            write_map(args.out, resolved)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
