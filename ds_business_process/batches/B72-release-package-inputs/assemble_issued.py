"""Build an approved issued package selection locally from its exact reviewed preview."""

from argparse import ArgumentParser
from datetime import date
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS

import assemble_preview
import build_index


APPROVAL_FIELDS = {"who", "recorded_in", "words"}
CUT_FIELDS = {"format", "sourceCommit", "previewIndexSha256", "issued", "approval", "modules"}
MODULE_FIELDS = {"version", "requires", "changes", "knownGaps"}
HEADER_FIELDS = (set(assemble_preview.build_package.HEADER_SET) | {DCTERMS.rights}) - {
    DCTERMS.title, DCTERMS.description,
}


def unique_fields(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("The approved cut plan has a repeated JSON field.")
    return result


def cut_plan(raw, preview_index, preview_bytes):
    plan = json.loads(raw, object_pairs_hook=unique_fields)
    if not isinstance(plan, dict) or set(plan) != CUT_FIELDS or type(plan["format"]) is not int or plan["format"] != 1:
        raise ValueError("Use a format 1 issued cut plan with the source commit, preview hash, date, approval and modules.")
    if (plan["sourceCommit"] != preview_index["commit"]
            or plan["previewIndexSha256"] != sha256(preview_bytes).hexdigest()):
        raise ValueError("The cut plan must approve this exact preview index and source commit.")
    issued = plan["issued"]
    try:
        if date.fromisoformat(issued).isoformat() != issued:
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("Use an issued date in YYYY-MM-DD form.") from None
    approval = plan["approval"]
    if (not isinstance(approval, dict) or set(approval) != APPROVAL_FIELDS
            or any(not isinstance(value, str) or not value.strip() or value.strip() != value
                   for value in approval.values())):
        raise ValueError("Record the release owner's name, the approval location and the exact approval words.")

    modules = plan["modules"]
    before = {row["module"]: row["version"] for row in preview_index["inputs"]}
    if not isinstance(modules, dict) or set(modules) != build_index.MODULES or modules.keys() != before.keys():
        raise ValueError("The cut plan and the approved preview must both select all reference modules.")
    for module, record in modules.items():
        if not isinstance(record, dict) or set(record) != MODULE_FIELDS:
            raise ValueError(f"{module}: record the issued version, dependency pins, changes and known gaps.")
        version = record["version"]
        if (not build_index.selector.package_version(version)
                or version.partition("-")[0] != before[module].partition("-")[0]):
            raise ValueError(f"{module}: issue an eligible version of the reviewed candidate's version line.")
        if not isinstance(record["requires"], dict):
            raise ValueError(f"{module}: record the issued dependency versions as an object.")
    return plan


def graph(root, item):
    return Graph().parse(data=build_index.read_package_file(root, item["path"]), format="turtle")


def verify_preview_graphs(preview, before, staged, after):
    for prior, issued in zip(before["inputs"], after["inputs"], strict=True):
        module = prior["module"]
        if issued["module"] != module:
            raise ValueError("The issued selection differs from the approved module list.")
        header = URIRef(build_index.MODULE_NAMESPACE + module)
        preview_graph, issued_graph = graph(preview, prior), graph(staged, issued)
        for ontology in (preview_graph, issued_graph):
            for predicate in HEADER_FIELDS:
                ontology.remove((header, predicate, None))
        if not isomorphic(preview_graph, issued_graph):
            raise ValueError(f"{module}: the issued ontology differs from the approved preview graph.")
        prior_records = before["packageRecords"][module]
        issued_records = after["packageRecords"][module]
        if not isomorphic(graph(preview, prior_records["shapes"]), graph(staged, issued_records["shapes"])):
            raise ValueError(f"{module}: the issued shapes differ from the approved preview.")
        prior_manifest = json.loads(build_index.read_package_file(preview, prior_records["manifest"]["path"]))
        issued_manifest = json.loads(build_index.read_package_file(staged, issued_records["manifest"]["path"]))
        name = build_index.MAPPING_FILE
        if prior_manifest["files"].get(name) != issued_manifest["files"].get(name):
            raise ValueError(f"{module}: the issued SSSOM mapping table differs from the approved preview.")
        if prior_manifest["depends_on"].keys() != issued_manifest["depends_on"].keys():
            raise ValueError(f"{module}: the issued dependency modules differ from the approved preview.")
    prior_files = before.get("bundleFiles", {})
    issued_files = after.get("bundleFiles", {})
    for name in (*build_index.AUTHORITY_FILES, "APQC-NOTICE.txt"):
        if prior_files.get(name) != issued_files.get(name):
            raise ValueError(f"{name}: the issued file differs from the approved preview.")


def rights_checker():
    path = Path(__file__).resolve().parents[1] / "B75-release-rights/check_rights.py"
    spec = importlib.util.spec_from_file_location("issued_package_rights", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check


def assemble(preview, index_path, approval_path, out):
    preview = build_index.operator_directory(preview)
    if out.resolve().is_relative_to(preview):
        raise ValueError("Use an issued output directory outside the approved preview.")
    preview_bytes = build_index.read_operator_file(index_path)
    before = build_index.verify_index_bytes(preview, preview_bytes, allow_preview=True)
    if before.get("preview") is not True:
        raise ValueError("An issued cut needs an approved marked preview.")
    approval_bytes = build_index.read_operator_file(approval_path)
    plan = cut_plan(approval_bytes, before, preview_bytes)
    versions = {module: record["version"] for module, record in plan["modules"].items()}
    check_rights = rights_checker()
    check_rights(preview, before, preview=True)

    def verify_cut(staged, staged_index):
        after = build_index.verify_reviewed_index(staged, staged_index)
        if after.get("bundleFiles", {}).get("release-approval.json") != sha256(approval_bytes).hexdigest():
            raise ValueError("The issued index must bind the exact approved cut plan bytes.")
        verify_preview_graphs(preview, before, staged, after)
        if build_index.verify_index_bytes(preview, preview_bytes, allow_preview=True) != before:
            raise ValueError("The approved preview changed during the cut.")
        check_rights(staged, after)

    assemble_preview.assemble_selection(out, versions, issue=plan, approval_bytes=approval_bytes,
                                        verify_cut=verify_cut)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, required=True, help="verified preview tree approved by the release owner")
    parser.add_argument("--index", type=Path, required=True, help="exact preview index named in the approval")
    parser.add_argument("--approval", type=Path, required=True, help="recorded approved cut plan")
    parser.add_argument("--out", type=Path, required=True, help="new local issued output directory")
    args = parser.parse_args(argv)
    try:
        assemble(args.preview, args.index, args.approval, args.out)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
