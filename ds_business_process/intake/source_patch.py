"""Stage a source patch for a verified KPI term-change proposal."""

import csv
from difflib import diff_bytes, unified_diff
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS
from rdflib.util import from_n3

from ds_business_process.intake import build_picklists


ROOT = Path(__file__).resolve().parents[2]
PROJECT = Path("ds_business_process")
INPUTS = PROJECT / "batches/B35-kpi-module/inputs"
DELIVERY = PROJECT / "batches/B51-kpi-waiting-links/build_candidate.py"
CORE = PROJECT / "ontology/core/core.ttl"
MODULE = PROJECT / "ontology/kpi/kpi.ttl"
TERM_CHANGES = DELIVERY.with_name("term-changes.json")
LINK_TABLE = PROJECT / "migration/kpi-measure-process-links.csv"

PACKAGE_GRAPH = """
import json
from pathlib import Path
import sys
root, releases, configuration, output = map(Path, sys.argv[1:])
sys.path.insert(0, str(root / "skills/ontology/scripts"))
from build_package import module_graph
module_graph(json.loads(configuration.read_bytes()), releases).serialize(output, format="turtle")
"""


def command(args, **options):
    result = subprocess.run(args, stderr=subprocess.PIPE, **options)
    if result.returncode:
        raise ValueError(f"KPI source rehearsal failed: {result.stderr.decode(errors='replace').strip()}")


def restore_commit(commit, workspace):
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("A source patch needs the exact selected Git commit.")
    archive = workspace / "source.tar"
    with archive.open("wb") as stream:
        command(["git", "--no-replace-objects", "-C", str(ROOT), "archive", commit,
                 "ds_business_process", "business_architecture", "skills"], stdout=stream)
    checkout = workspace / "source"
    checkout.mkdir()
    try:
        with tarfile.open(archive) as stream:
            stream.extractall(checkout, filter="data")
    except tarfile.TarError as error:
        raise ValueError(f"Could not restore the selected source commit: {error}") from None
    return checkout


def rename_source(checkout, proposal):
    changes = proposal["changes"]
    if len(changes) != 1 or changes[0]["predicate"] != str(SKOS.prefLabel):
        raise ValueError("This source patch command handles one measure label change.")
    change = changes[0]
    if len(change["remove"]) != 1 or len(change["add"]) != 1:
        raise ValueError("A label change needs one current and one proposed label.")
    old = from_n3(change["remove"][0])
    new = from_n3(change["add"][0])
    if not all(isinstance(term, Literal) and term.language == "en" for term in (old, new)) or old == new:
        raise ValueError("A label change needs two distinct English labels.")
    with (checkout / INPUTS / "measure-ids.csv").open(encoding="utf-8", newline="") as stream:
        ids = [row["key"] for row in csv.DictReader(stream)
               if proposal["subject"] == str(build_picklists.DS[f"measure/{row['notation']}"])]
    if len(ids) != 1:
        raise ValueError("The proposed subject needs one measure ID in the source table.")
    matches = []
    for path in (INPUTS / "measures.csv", INPUTS.parent / "adopted-measures.csv"):
        content = (checkout / path).read_bytes()
        table = csv.DictReader(StringIO(content.decode("utf-8"), newline=""))
        fields, rows = table.fieldnames, list(table)
        matches.extend((path, content, fields, rows, row) for row in rows
                       if row["key"] == ids[0] and row["status"] == "ready")
    if len(matches) != 1:
        raise ValueError("The measure needs one ready row in the KPI source tables.")
    path, content, fields, rows, row = matches[0]
    if row["name"] != str(old):
        raise ValueError("The reviewed label differs from the value in the KPI source table.")
    converted = StringIO(newline="")
    writer = csv.DictWriter(converted, fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if converted.getvalue().encode("utf-8") != content:
        raise ValueError("The KPI source table needs a format-preserving edit.")
    row["name"] = str(new)
    converted.seek(0)
    converted.truncate()
    writer.writeheader()
    writer.writerows(rows)
    return path, content, converted.getvalue().encode("utf-8"), old, new


def build(checkout, output, *, rehearsal=False):
    flags = ["--rehearsal-term-changes"] if rehearsal else []
    command([sys.executable, "-I", "-B", str(checkout / DELIVERY), "--core", str(checkout / CORE),
             "--out-dir", str(output / PROJECT), *flags], cwd=checkout, stdout=subprocess.DEVNULL)
    return {path.relative_to(output): path.read_bytes() for path in output.rglob("*") if path.is_file()}


def packaged_graph(checkout, root, header, source, output):
    configuration = output.with_suffix(".json")
    configuration.write_text(json.dumps({**header, "_base": str(source.parent), "sources": [source.name]}),
                             encoding="utf-8")
    command([sys.executable, "-I", "-B", "-c", PACKAGE_GRAPH, str(checkout), str(root / "releases"),
             str(configuration), str(output)], cwd=checkout, stdout=subprocess.DEVNULL)
    return Graph().parse(output)


def edit_source(checkout, proposal, proposal_digest, approval_digest, decision):
    predicates = {row["predicate"] for row in proposal["changes"]}
    source = checkout / TERM_CHANGES
    before = source.read_bytes() if source.is_file() else None
    records = json.loads(before) if before is not None else []
    if not isinstance(records, list):
        raise ValueError("The measure term changes must be an ordered JSON list.")
    already_changed = any(record["subject"] == proposal["subject"] for record in records)
    if predicates == {str(SKOS.prefLabel)} and not already_changed:
        path, previous, after, _, _ = rename_source(checkout, proposal)
        return path, previous, after
    supported = {str(SKOS.prefLabel), str(SKOS.altLabel), str(SKOS.definition),
                 str(DCTERMS.source), str(build_picklists.DS.informsProcess)}
    if not predicates or not predicates <= supported:
        raise ValueError("The proposal contains an unsupported measure term change.")
    evidence = proposal.get("definitionEvidence")
    if str(SKOS.definition) in predicates and evidence is None:
        raise ValueError("A revised definition requires its approved public evidence.")
    if before is None:
        raise ValueError("Choose a package whose source supports approved alias and informed-process edits.")
    records.append({"proposal": proposal_digest, "approval": approval_digest, "decision": decision,
                    "subject": proposal["subject"], "changes": proposal["changes"],
                    **({"definitionEvidence": evidence} if evidence is not None else {})})
    after = (json.dumps(records, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    return TERM_CHANGES, before, after


def build_patch(root, index, document, *, proposal_digest, approval_digest, decision):
    """Return a unified Git patch after checking complete before and after package graphs."""
    root = Path(root).resolve()
    selection = document["selection"]
    proposal = document["proposal"]
    verifier = build_picklists.package_index()
    index_bytes = verifier.read_operator_file(index)
    if sha256(index_bytes).hexdigest() != selection["packageIndexSha256"]:
        raise ValueError("The selected package index changed during source staging.")
    selected = json.loads(index_bytes)
    entry, = [item for item in selected["inputs"] if item["module"] == "kpi"]
    if entry["sha256"] != proposal["moduleGraphSha256"]:
        raise ValueError("The approved plan identifies a different KPI graph.")
    packaged = build_picklists.read_graph(root, entry)
    record = selected["packageRecords"]["kpi"]["manifest"]
    data = verifier.read_package_file(root, record["path"])
    if sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("The selected KPI manifest changed during source staging.")
    manifest = json.loads(data)
    iri = URIRef(manifest["ontology_iri"])
    header = {"ontology_iri": str(iri), "version": manifest["version"],
              "title": str(packaged.value(iri, DCTERMS.title, any=False)),
              "description": str(packaged.value(iri, DCTERMS.description, any=False)),
              "rights": str(packaged.value(iri, DCTERMS.rights, any=False) or ""),
              "issued": manifest["issued"] or "", "requires": manifest["depends_on"]}

    with TemporaryDirectory(prefix="kpi-source-patch-") as folder:
        workspace = Path(folder)
        checkout = restore_commit(selection["commit"], workspace)
        path, source_before, source_after = edit_source(checkout, proposal, proposal_digest, approval_digest, decision)
        before_folder, after_folder = workspace / "before", workspace / "after"
        before = build(checkout, before_folder)
        if not isomorphic(packaged, packaged_graph(checkout, root, header, before_folder / MODULE,
                                                  workspace / "before.ttl")):
            raise ValueError("The unmodified source does not rebuild the selected KPI package.")
        (checkout / path).write_bytes(source_after)
        after = build(checkout, after_folder, rehearsal=selection["preview"] and path == TERM_CHANGES)
        if before.keys() != after.keys():
            raise ValueError("The source change altered the set of generated KPI files.")
        subject = URIRef(proposal["subject"])
        for delta in proposal["changes"]:
            predicate = URIRef(delta["predicate"])
            for item in delta["remove"]:
                packaged.remove((subject, predicate, from_n3(item)))
            for item in delta["add"]:
                packaged.add((subject, predicate, from_n3(item)))
        rebuilt = packaged_graph(checkout, root, header, after_folder / MODULE, workspace / "after.ttl")
        if not isomorphic(packaged, rebuilt):
            raise ValueError("The rebuilt KPI package does not match the approved RDF change.")
        validate_kpi_graph(root, selected, rebuilt)
        changes = {path: (source_before, source_after)}
        for name in before:
            if before[name] != after[name]:
                if name not in {MODULE, MODULE.with_name("manifest.json"), LINK_TABLE}:
                    raise ValueError(f"The source change affected a generated file outside the term-change scope: {name}.")
                if (checkout / name).read_bytes() != before[name]:
                    raise ValueError(f"The committed generated file is stale: {name}.")
                changes[name] = before[name], after[name]
        scope = "rehearsal" if selection["preview"] else "reference"
        preamble = (f"KPI measure term change ({scope})\n"
                    f"Source commit: {selection['commit']}\nDecision: {decision}\n"
                    f"Proposal SHA-256: {proposal_digest}\nApproval SHA-256: {approval_digest}\n\n").encode("ascii")
        return preamble + b"".join(patch_file(name, *changes[name]) for name in sorted(changes))


def validate_kpi_graph(root, index, rebuilt):
    from pyshacl import validate

    shapes = build_picklists.read_graph(root, index["packageRecords"]["kpi"]["shapes"])
    for entry in index["inputs"]:
        if entry["module"] != "kpi":
            rebuilt += build_picklists.read_graph(root, entry)
    conforms, _, report = validate(rebuilt, shacl_graph=shapes, inference="none")
    if not conforms:
        raise ValueError(f"The rebuilt KPI graph violates its packaged shapes.\n{report}")


def patch_file(path, before, after):
    if any(content and not content.endswith(b"\n") for content in (before, after)):
        raise ValueError(f"A patched source file requires a trailing newline: {path}.")
    name = path.as_posix().encode("utf-8")
    return b"".join(diff_bytes(unified_diff, before.splitlines(keepends=True), after.splitlines(keepends=True),
                              fromfile=b"a/" + name, tofile=b"b/" + name))
