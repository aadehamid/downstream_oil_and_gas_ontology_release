"""Build the complete file-only preview from one committed ontology checkout."""

from argparse import ArgumentParser
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from rdflib import Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS
import yaml

import build_index
import check_combined_shapes
from core_reports import write_reports
from process_authority_files import authority_bytes

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPO = PROJECT.parent
MODULE_DIR = PROJECT / "ontology"
NOTICE = HERE.parent / "B75-release-rights/APQC-NOTICE.txt"
CHANGE_NOTES = HERE / "preview-change-notes.json"
PREVIEW_RIGHTS = "Pre-release working copy. On release this module is licensed under CC BY 4.0."
ISSUED_RIGHTS = "Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)."
PREVIEW_GAPS = [{"gap": "Release acceptance", "reason": "The working preview awaits review.",
                 "record": "ds_business_process/GOAL.md"}]

sys.path.insert(0, str(PROJECT / "validation"))
sys.path.insert(0, str(REPO / "skills/ontology/scripts"))
import build_catalog  # noqa: E402
import build_package  # noqa: E402
import check_sssom  # noqa: E402
from dsbp_checks import package_bibliography  # noqa: E402

CORE_SPEC = importlib.util.spec_from_file_location(
    "assembly_core", HERE.parent / "B70-core-release-shapes/stage_core.py")
core_stage = importlib.util.module_from_spec(CORE_SPEC)
CORE_SPEC.loader.exec_module(core_stage)


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=REPO, text=True).strip()


def inputs():
    planned = {}
    for module in sorted(build_index.MODULES):
        directory = MODULE_DIR / module
        files = (directory / f"{module}.ttl", directory / f"{module}-shapes.ttl")
        dependencies = set()
        if module != "core":
            path = directory / "manifest.json"
            manifest = json.loads(path.read_bytes())
            if manifest["module"] != module:
                raise ValueError(f"The working manifest does not name {module}.")
            for file in files:
                if hashlib.sha256(file.read_bytes()).hexdigest() != manifest["files"].get(file.name):
                    raise ValueError(f"The working {module} manifest does not match {file.name}.")
            dependencies = set(manifest["requires"])
        planned[module] = (*files, dependencies)
    return planned


def assembly_order(planned):
    remaining = dict(planned)
    placed = set()
    while remaining:
        eligible = sorted(name for name, (_, _, dependencies) in remaining.items() if dependencies <= placed)
        if not eligible:
            raise ValueError(f"Unresolved package dependencies: {', '.join(sorted(remaining))}")
        for name in eligible:
            placed.add(name)
            del remaining[name]
            yield name


def preview_versions(version, pins):
    selected = build_index.read_pins(pins) if pins is not None else dict.fromkeys(
        sorted(build_index.MODULES), version
    )
    if not build_index.candidate_phase(selected.values()):
        raise ValueError("Use candidate versions for the file-only preview.")
    return selected


def preview_change_lines(notes, module, version, requires):
    record = notes.get(module, {}).get(version)
    if record is None:
        return ["Package the working module for file-only review."]
    if record["requires"] != requires:
        raise ValueError(f"{module} {version}: the recorded changelog dependency pins differ from the selected pins.")
    return record["changes"]


def assemble(out, version="1.0.0-rc.2", *, pins=None):
    assemble_selection(out, preview_versions(version, pins))


def write_mapping(source, package):
    mapping = source.parent / build_index.MAPPING_FILE
    if not (mapping.exists() or mapping.is_symlink()):
        return
    content = build_index.read_regular(mapping)
    if findings := check_sssom.check_text(content.decode("utf-8")):
        details = "; ".join(f"{name}: {message}" for name, message in findings)
        raise ValueError(f"{source.stem}: invalid SSSOM mapping table: {details}")
    (package / mapping.name).write_bytes(content)
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["files"][mapping.name] = hashlib.sha256(content).hexdigest()
    manifest["files"] = dict(sorted(manifest["files"].items()))
    manifest_path.write_bytes(build_index.document_bytes(manifest, ensure_ascii=False))


def assemble_selection(out, versions, *, issue=None, approval_bytes=None, verify_cut=None):
    preview = issue is None
    if not preview and (approval_bytes is None or verify_cut is None):
        raise ValueError("An issued assembly needs verification against the approved preview.")
    out = out.resolve()
    if out.is_relative_to(REPO) or out.exists():
        raise ValueError("Use a new output directory outside the checkout.")
    if git("status", "--porcelain", "--untracked-files=all", "--", "ds_business_process", "skills"):
        raise ValueError("Commit the ontology, assembly tools and checked-in skills before staging.")
    commit = git("rev-parse", "HEAD")
    if not preview and commit != issue["sourceCommit"]:
        raise ValueError("The checkout must be at the approved preview's source commit.")
    planned = inputs()
    notes = json.loads(CHANGE_NOTES.read_bytes()) if preview else None
    order = list(assembly_order(planned))
    graphs = {module: Graph().parse(source) for module, (source, _, _) in planned.items()}
    dependencies = {module: requires for module, (_, _, requires) in planned.items()}
    if failures := package_bibliography(graphs, dependencies):
        raise ValueError("Package bibliography:\n" + "\n".join(failures))
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as temp:
        temp = Path(temp)
        stage = temp / "bundle"
        stage.mkdir()
        releases = stage / "releases"
        shutil.copyfile(NOTICE, stage / NOTICE.name)
        for module in order:
            version = versions[module]
            source, shapes, dependencies = planned[module]
            graph = graphs[module]
            selected_source = source
            if module == "core":
                graph = core_stage.prepare_core(graph)
                selected_source = temp / "core.ttl"
                graph.serialize(selected_source, format="turtle")
            iri = URIRef(build_index.MODULE_NAMESPACE + module)
            requires = {name: versions[name] for name in sorted(dependencies)}
            answers = {
                "module": module, "version": version, "ontology_iri": str(iri),
                "title": str(graph.value(iri, DCTERMS.title, any=False) or ""),
                "description": str(graph.value(iri, DCTERMS.description, any=False) or ""),
                "sources": [str(selected_source)], "shapes": [str(shapes)],
                "requires": requires,
                "rights": PREVIEW_RIGHTS if preview else ISSUED_RIGHTS,
                "notice": (stage / NOTICE.name).as_posix(),
            }
            if preview:
                answers.update(changes=preview_change_lines(notes, module, version, requires), known_gaps=PREVIEW_GAPS)
            else:
                record = issue["modules"][module]
                if record["requires"] != requires:
                    raise ValueError(f"{module}: the approved dependency pins differ from the source dependency plan.")
                answers.update(changes=record["changes"], known_gaps=record["knownGaps"],
                               issued=issue["issued"], approval=issue["approval"])
            config = temp / f"answers-{module}.yaml"
            config.write_text(yaml.safe_dump(answers), encoding="utf-8")
            prepared = build_package.read_answers(config)
            problems = build_package.write(prepared, releases) or build_package.verify(prepared, releases)
            if problems:
                raise ValueError(f"{module}: " + "; ".join(problems))
            folder = releases / module / version
            write_mapping(source, folder)
            if (not isomorphic(Graph().parse(folder / f"{module}.ttl"), Graph().parse(folder / f"{module}.jsonld"))
                    or not isomorphic(Graph().parse(shapes), Graph().parse(folder / "shapes.ttl"))):
                raise ValueError(f"{module}: a packaged RDF or shapes graph differs on round trip.")
            if module == "core":
                write_reports(folder)
                if problems := build_package.check_packages.check_package(releases, module, version):
                    raise ValueError("Core reports: " + "; ".join(problems))
            print(f"{module}: package bytes and RDF round trips verified", flush=True)
        description = ("File-only preview of the working ontology modules." if preview else
                       "Issued reference ontology modules.")
        catalog, findings = build_catalog.build(
            releases, "Downstream Oil and Gas Business Process Ontology 1.0", description)
        if findings:
            raise ValueError("Catalog: " + "; ".join(findings))
        (releases / "catalog.ttl").write_text(catalog, encoding="utf-8", newline="\n")
        module_files = {
            module: f"releases/{module}/{version}/{module}.ttl" for module, version in versions.items()
        }
        for relative, content in authority_bytes(stage, module_files, build_index.read_package_file).items():
            output = stage / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(content)
        if git("rev-parse", "HEAD") != commit or git(
                "status", "--porcelain", "--untracked-files=all", "--", "ds_business_process", "skills"):
            raise ValueError("The checkout changed during assembly.")
        if not preview:
            (stage / "release-approval.json").write_bytes(approval_bytes)
        index = build_index.release_index(stage, versions, commit)
        index_path = stage / ("preview-index.json" if preview else "package-index.json")
        if preview:
            index["preview"] = True
        index_path.write_bytes(build_index.document_bytes(index))
        check_combined_shapes.check(stage, index_path, allow_preview=preview)
        if verify_cut is not None:
            verify_cut(stage, index_path)
        if out.exists() or out.is_symlink():
            raise ValueError("The output appeared during assembly; choose a new directory.")
        stage.rename(out)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--version", default="1.0.0-rc.2", help="one candidate version for all modules")
    selection.add_argument("--pins", type=Path, help="complete file of module and candidate-version pairs")
    options = parser.parse_args()
    try:
        assemble(options.out, options.version, pins=options.pins)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
