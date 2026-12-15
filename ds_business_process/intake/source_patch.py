"""Stage a source patch for a verified KPI proposal."""

import csv
from collections import Counter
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
from ds_business_process.validation import migration_map


ROOT = Path(__file__).resolve().parents[2]
PROJECT = Path("ds_business_process")
INPUTS = PROJECT / "batches/B35-kpi-module/inputs"
DELIVERY = PROJECT / "batches/B51-kpi-waiting-links/build_candidate.py"
CORE = PROJECT / "ontology/core/core.ttl"
MODULE = PROJECT / "ontology/kpi/kpi.ttl"
TERM_CHANGES = DELIVERY.with_name("term-changes.json")
MEASURE_ADDITIONS = DELIVERY.with_name("measure-additions.json")
NEW_MEASURE_OUTPUTS = {
    PROJECT / "ontology/kpi/CHANGELOG.md",
    PROJECT / "migration/kpi-approved.txt",
    PROJECT / "migration/kpi-measure-ids.csv",
    *(PROJECT / f"regression/answers/{query}.csv" for query in (
        "q13c-measure-natures", "q27b-typical-kpis", "q28-measure-population", "q29-grain",
        "q33b-measure-of-process", "q34b-measure-components",
        "q37a-typical-kpi-placement", "q39b-meaning-dependents", "q44-sources",
        "q44b-evidence-priority", "q44c-multiple-cited-sources",
    )),
}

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


LOCAL_MAP = "Migration map: the local copy, not the selected commit\n"


def require_migration_map(checkout, local=migration_map.FOLDER):
    """Make sure the restored source of the selected commit holds the migration map, and return the provenance line
    for the patch. The approved lists, measure IDs and process links are in the map, which Git stopped tracking
    (validation/migration_map.py): a commit from before then still holds it, a later one does not. For a later commit,
    the map of this checkout is copied into the restored source, its tracked receipt left out, and the patch says so
    (LOCAL_MAP). The patch still holds only the files the change touches, and the map's files are not tracked. With
    the map in neither place, the step stops with the reason."""
    restored = checkout / PROJECT / "migration"
    if migration_map.present(restored):
        return ""
    if not migration_map.present(local):
        raise ValueError(f"This source patch {migration_map.REASON}: neither the selected commit nor this checkout "
                         "holds it.")
    for path in sorted(local.rglob("*")):
        relative = path.relative_to(local)
        if path.is_symlink() or not path.is_file() or relative.as_posix() == migration_map.RECEIPT:
            continue
        target = restored / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    return LOCAL_MAP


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
    additions = checkout / MEASURE_ADDITIONS
    earlier_additions = json.loads(additions.read_bytes()) if additions.is_file() else []
    already_added = any(str(build_picklists.DS[f"measure/{row['notation']}"]) == proposal["subject"]
                        for row in earlier_additions)
    if predicates == {str(SKOS.prefLabel)} and not (already_changed or already_added):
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
        raise ValueError("Choose a package whose source supports the reviewed term-change register.")
    records.append({"proposal": proposal_digest, "approval": approval_digest, "decision": decision,
                    "subject": proposal["subject"], "changes": proposal["changes"],
                    **({"definitionEvidence": evidence} if evidence is not None else {})})
    after = (json.dumps(records, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    return TERM_CHANGES, before, after


def add_measure_source(checkout, proposal, proposal_digest, approval_digest, decision):
    from ds_business_process.intake import measure_additions

    path = checkout / MEASURE_ADDITIONS
    if not path.is_file():
        raise ValueError("Choose a package whose source supports approved measure additions.")
    before = path.read_bytes()
    records = json.loads(before)
    if not isinstance(records, list):
        raise ValueError("The measure additions must be an ordered JSON list.")
    with (checkout / INPUTS / "measure-ids.csv").open(encoding="utf-8", newline="") as stream:
        identifiers = list(csv.DictReader(stream))
    key = proposal["sourceKey"]
    if any(row["key"] == key for row in [*identifiers, *records]):
        raise ValueError("The proposed measure source key is already allocated.")
    notation = measure_additions.next_notation(row["notation"] for row in [*identifiers, *records])
    records.append({"proposal": proposal_digest, "approval": approval_digest, "decision": decision,
                    "key": key, "notation": notation, "measure": proposal["measure"]})
    after = (json.dumps(records, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    return MEASURE_ADDITIONS, before, after, notation


def expected_measure_addition(root, selected, packaged, proposal, notation):
    from ds_business_process.intake import measure_additions

    graphs = {"kpi": packaged}
    for row in selected["inputs"]:
        if row["module"] in {"core", "party"}:
            graphs[row["module"]] = build_picklists.read_graph(root, row)
    return measure_additions.addition(proposal["measure"], notation, build_picklists.DS, graphs)


def placement_answer(checkout, root, selected, before, after):
    """Update the placement count only when an approved KPI patch changes its result."""
    from ds_business_process.validation.dsbp_checks import answer_rows, question_graph, read_answer

    regression = PROJECT / "regression"
    path = regression / "answers/q38b-placement-kinds.csv"
    names, rows = read_answer(checkout / path)
    placement = {build_picklists.DS.isMeasureOf, build_picklists.DS.informsProcess} | {URIRef(row[0]) for row in rows}
    if all(set(before.subject_objects(predicate)) == set(after.subject_objects(predicate)) for predicate in placement):
        return {}
    case = json.loads((checkout / regression / "cases.json").read_bytes())["reference-placement"]
    if case.get("named_modules") or case.get("fixtures") or "kpi" not in case["modules"]:
        raise ValueError("The placement count requires its registered reference graph scope.")
    modules = {entry["module"]: entry for entry in selected["inputs"]}
    if missing := sorted(set(case["modules"]) - modules.keys()):
        raise ValueError("The KPI placement count requires the complete reference selection. Missing packages: "
                         + ", ".join(missing) + ".")
    reference = Graph()
    for module in case["modules"]:
        if module != "kpi":
            reference += build_picklists.read_graph(root, modules[module])
    query = checkout / regression / "queries/q38b-placement-kinds.rq"
    text = query.read_text(encoding="utf-8")
    baseline_names, baseline = answer_rows(question_graph(reference + before, query), text)
    if baseline_names != names or Counter(baseline) != Counter(rows):
        raise ValueError("The committed KPI placement count answer is stale.")
    updated_names, updated = answer_rows(question_graph(reference + after, query), text)
    if updated_names != names or len(updated) != len(rows) or {tuple(row[:2]) for row in updated} != {
        tuple(row[:2]) for row in rows
    }:
        raise ValueError("The KPI patch changed the placement predicates or their kinds.")
    counts = {tuple(row[:2]): row[2] for row in updated}
    if all(row[2] == counts[tuple(row[:2])] for row in rows):
        return {}
    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(names)
    writer.writerows((*row[:2], counts[tuple(row[:2])]) for row in rows)
    return {path: ((checkout / path).read_bytes(), output.getvalue().encode("utf-8"))}


def build_patch(root, index, document, *, proposal_digest, approval_digest, decision):
    """Return a unified Git patch after checking complete before and after package graphs."""
    root = Path(root).resolve()
    selection = document["selection"]
    proposal = document["proposal"]
    new_measure = proposal["kind"] == "new-measure"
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
        map_origin = require_migration_map(checkout)
        if new_measure:
            path, source_before, source_after, notation = add_measure_source(
                checkout, proposal, proposal_digest, approval_digest, decision)
        else:
            path, source_before, source_after = edit_source(checkout, proposal, proposal_digest, approval_digest, decision)
        before_folder, after_folder = workspace / "before", workspace / "after"
        before = build(checkout, before_folder)
        if not isomorphic(packaged, packaged_graph(checkout, root, header, before_folder / MODULE,
                                                  workspace / "before.ttl")):
            raise ValueError("The unmodified source does not rebuild the selected KPI package.")
        (checkout / path).write_bytes(source_after)
        after = build(checkout, after_folder, rehearsal=selection["preview"] and path in {TERM_CHANGES, MEASURE_ADDITIONS})
        if before.keys() != after.keys():
            raise ValueError("The source change altered the set of generated KPI files.")
        if new_measure:
            expected = packaged + expected_measure_addition(root, selected, packaged, proposal, notation)
        else:
            expected = Graph() + packaged
            subject = URIRef(proposal["subject"])
            for delta in proposal["changes"]:
                predicate = URIRef(delta["predicate"])
                for item in delta["remove"]:
                    expected.remove((subject, predicate, from_n3(item)))
                for item in delta["add"]:
                    expected.add((subject, predicate, from_n3(item)))
        rebuilt = packaged_graph(checkout, root, header, after_folder / MODULE, workspace / "after.ttl")
        if not isomorphic(expected, rebuilt):
            raise ValueError("The rebuilt KPI package does not match the approved RDF change.")
        validate_kpi_graph(root, selected, rebuilt)
        changes = {path: (source_before, source_after)}
        changes.update(placement_answer(checkout, root, selected, packaged, rebuilt))
        allowed = {MODULE, MODULE.with_name("manifest.json"), LINK_TABLE}
        if new_measure:
            allowed.update(NEW_MEASURE_OUTPUTS)
        for name in before:
            if before[name] != after[name]:
                if name not in allowed:
                    raise ValueError(f"The source change affected a generated file outside the approved scope: {name}.")
                if (checkout / name).read_bytes() != before[name]:
                    raise ValueError(f"The committed generated file is stale: {name}.")
                changes[name] = before[name], after[name]
        scope = "rehearsal" if selection["preview"] else "reference"
        title = "KPI new measure" if new_measure else "KPI measure term change"
        preamble = (f"{title} ({scope})\n"
                    f"Source commit: {selection['commit']}\n{map_origin}Decision: {decision}\n"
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
