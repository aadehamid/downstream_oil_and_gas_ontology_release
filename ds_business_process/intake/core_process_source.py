"""Rehearse an approved Core addition on the selected source commit."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import subprocess
from tempfile import TemporaryDirectory

from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from ds_business_process.intake import build_picklists, core_process_plan, source_patch
from ds_business_process.intake.build_picklists import DS

PROJECT = source_patch.PROJECT
CORE = source_patch.CORE
APPROVED = PROJECT / "migration/core-approved.txt"
IDENTITY_MAP = PROJECT / "migration/core-process-map.csv"
DECISIONS = PROJECT / "registers/decision-register.md"
STAGE_CORE = PROJECT / "batches/B70-core-release-shapes/stage_core.py"
SOURCE_REGISTER = PROJECT / "registers/build_source_register.py"
PREPARE = """
from pathlib import Path
import runpy
import sys
from rdflib import Graph
stage, source, target, mode = sys.argv[1:]
prepare_core = runpy.run_path(stage)["prepare_core"]
prepare_core(Graph().parse(source, format="turtle"), rehearsal=mode == "rehearsal").serialize(
    Path(target), format="turtle")
"""


def reserve_ids(graph, approved, legacy, count):
    candidates = [*approved, *legacy, *map(str, graph.all_nodes())]
    namespace = str(DS["process/"])
    numbers = [int(match[1]) for value in candidates
               if (match := re.fullmatch(r"DSBP-P-([0-9]{6})", value.removeprefix(namespace)))]
    start = max(numbers, default=0) + 1
    if start + count > 1_000_000:
        raise ValueError("The Core process identifier range is full.")
    return [f"DSBP-P-{number:06d}" for number in range(start, start + count)]


def label_text(value):
    return Literal(value, lang="en")


def addition(graph, proposal, identifiers, decision):
    scheme = graph.value(predicate=RDF.type, object=OWL.Ontology, any=False)
    if (scheme, RDF.type, SKOS.ConceptScheme) not in graph:
        raise ValueError("The Core graph needs its recognized process scheme.")
    result = Graph()
    note = label_text(f"Core intake decision {decision}.")
    sources = [URIRef(value) for value in proposal["sources"]]
    for source in sources:
        core_process_plan.require_public_bibliography(graph, source)
        if (source, OWL.deprecated, None) in graph:
            raise ValueError(f"The approved source is no longer current: {source}.")
    if not sources:
        raise ValueError("The approved Core addition needs cited evidence.")
    if area := proposal["businessArea"]:
        subject = URIRef(area["subject"])
        if (not str(subject).startswith(str(DS["business-domain/"])) or subject in graph.all_nodes()
                or any(str(name).casefold() == area["name"].casefold()
                       for domain in graph.subjects(SKOS.inScheme, DS.BusinessDomain)
                       for name in graph.objects(domain, SKOS.prefLabel))):
            raise ValueError(f"The approved business area identity conflicts with Core: {subject}.")
        result.add((subject, SKOS.topConceptOf, DS.BusinessDomain))
        result.add((DS.BusinessDomain, SKOS.hasTopConcept, subject))
        result.add((subject, SKOS.notation, Literal(str(subject).removeprefix(str(DS)))))
        add_term(result, subject, area, DS.BusinessDomain, sources, note)
    for process, identifier in zip(proposal["processes"], identifiers, strict=True):
        subject = DS[f"process/{identifier}"]
        parent = URIRef(process["parent"])
        domain = URIRef(process["businessArea"])
        if (subject in graph.all_nodes() or (parent, SKOS.inScheme, scheme) not in graph
                or (parent, RDF.type, SKOS.Concept) not in graph or (parent, OWL.deprecated, None) in graph
                or process["level"] != build_picklists.process_level(graph, parent) + 1 or process["level"] > 6):
            raise ValueError(f"The approved process identity, parent or depth no longer fits: {subject}.")
        if (not core_process_plan.current_area(graph, domain)
                and (domain, SKOS.inScheme, DS.BusinessDomain) not in result):
            raise ValueError(f"The approved process needs a current business area: {domain}.")
        if any(str(name).casefold() == process["name"].casefold()
               for held in (graph, result) for child in held.subjects(SKOS.broader, parent)
               for name in held.objects(child, SKOS.prefLabel)):
            raise ValueError(f"The approved process name conflicts with a sibling: {process['name']}.")
        if process["areaBasis"] == "inherited" and domain != core_process_plan.inherited_area(graph, parent):
            raise ValueError(f"The approved inherited business area no longer agrees: {domain}.")
        add_term(result, subject, process, scheme, sources, note)
        result.add((subject, SKOS.notation, Literal(identifier)))
        result.add((subject, SKOS.broader, parent))
        result.add((subject, DS.businessDomain, domain))
        result.add((subject, DS.taxonomyLevel, Literal(process["level"])))
        result.add((subject, DS.conceptKind, DS["concept-kind/process"]))
    if not result:
        raise ValueError("The approved plan makes no Core addition.")
    return result


def add_term(graph, subject, record, scheme, sources, note):
    graph.add((subject, RDF.type, SKOS.Concept))
    graph.add((subject, SKOS.inScheme, scheme))
    graph.add((subject, SKOS.prefLabel, label_text(record["name"])))
    graph.add((subject, SKOS.definition, label_text(record["definition"])))
    if record["scopeNote"]:
        graph.add((subject, SKOS.scopeNote, label_text(record["scopeNote"])))
    graph.add((subject, SKOS.changeNote, note))
    for source in sources:
        graph.add((subject, DCTERMS.source, source))


def prepared(checkout, root, header, source, destination, *, rehearsal=False):
    staged = destination.with_name(destination.stem + "-staged.ttl")
    source_patch.command([sys.executable, "-I", "-B", "-c", PREPARE, str(checkout / STAGE_CORE), str(source), str(staged),
                          "rehearsal" if rehearsal else "reference"], cwd=checkout)
    return source_patch.packaged_graph(checkout, root, header, staged, destination)


def source_additions(checkout, proposal, working, *, decision):
    source_patch.require_migration_map(checkout)
    approved = (checkout / APPROVED).read_bytes()
    names = approved.decode("utf-8").splitlines()
    with (checkout / IDENTITY_MAP).open(newline="", encoding="utf-8") as handle:
        legacy = [row["new_iri"] for row in csv.DictReader(handle)]
    identifiers = reserve_ids(working, names, legacy, len(proposal["processes"]))
    graph = addition(working, proposal, identifiers, decision)
    if names != sorted(set(names)) or any(not line or line.startswith("#") or line != line.strip() for line in names):
        raise ValueError("The Core approval roster must contain sorted, unique entries.")
    updated = set(names) | set(identifiers)
    if area := proposal["businessArea"]:
        updated.add(area["subject"])
    return graph, approved, ("\n".join(sorted(updated)) + "\n").encode("utf-8"), identifiers


def verify_reference_decision(register, *, rehearsal, decision, proposal_digest, approval_digest):
    pattern = r"TRAINING-[0-9]+" if rehearsal else r"DSBP-DEC-[0-9]{4,}"
    if not re.fullmatch(pattern, decision):
        raise ValueError("The Core decision ID must match the source patch scope.")
    if not rehearsal:
        rows = re.findall(rf"^\| {re.escape(decision)} \|.*$", register, re.M)
        markers = (f"Proposal SHA-256 `{proposal_digest}`", f"Approval SHA-256 `{approval_digest}`")
        if len(rows) != 1 or not all(marker in rows[0] for marker in markers):
            raise ValueError("Record both digests under the approved decision in the current Core decision register.")


def build_patch(root, index, document, *, proposal_digest, approval_digest, decision):
    """Build an add-only Core patch and verify it against the exact packaged baseline."""
    from pyshacl import validate

    root = Path(root).resolve()
    selection, proposal = document["selection"], document["proposal"]
    verifier = build_picklists.package_index()
    index_bytes = verifier.read_operator_file(index)
    if sha256(index_bytes).hexdigest() != selection["packageIndexSha256"]:
        raise ValueError("The selected package index changed during Core staging.")
    selected = verifier.verify_index_bytes(root, index_bytes, allow_preview=selection["preview"])
    entry, = (row for row in selected["inputs"] if row["module"] == "core")
    if selected["commit"] != selection["commit"] or entry["sha256"] != proposal["moduleGraphSha256"]:
        raise ValueError("The approved plan identifies a different Core package.")
    rehearsal = selection["preview"]
    register = "" if rehearsal else (source_patch.ROOT / DECISIONS).read_text(encoding="utf-8")
    verify_reference_decision(register, rehearsal=rehearsal, decision=decision,
                              proposal_digest=proposal_digest, approval_digest=approval_digest)
    packaged = build_picklists.read_graph(root, entry)
    record = selected["packageRecords"]["core"]["manifest"]
    data = verifier.read_package_file(root, record["path"])
    if sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("The selected Core manifest changed during staging.")
    manifest = json.loads(data)
    iri = URIRef(manifest["ontology_iri"])
    header = {"ontology_iri": str(iri), "version": manifest["version"],
              "issued": manifest["issued"] or "", "requires": manifest["depends_on"]}
    for name in ("title", "description", "rights"):
        header[name] = str(packaged.value(iri, DCTERMS[name], any=False) or "")
    shapes = build_picklists.read_graph(root, selected["packageRecords"]["core"]["shapes"])

    with TemporaryDirectory(prefix="core-source-patch-") as folder:
        workspace = Path(folder)
        checkout = source_patch.restore_commit(selection["commit"], workspace)
        map_origin = source_patch.require_migration_map(checkout)
        if not (checkout / PROJECT / "intake/core_process_source.py").is_file():
            raise ValueError("The selected Core source commit predates source patch support.")
        baseline = checkout / CORE
        if not isomorphic(packaged, prepared(checkout, root, header, baseline, workspace / "before.ttl",
                                            rehearsal=rehearsal)):
            raise ValueError("The unmodified source does not rebuild the selected Core package.")
        source_before = baseline.read_bytes()
        working = Graph().parse(baseline, format="turtle")
        changes, approved_before, approved_after, identifiers = source_additions(
            checkout, proposal, working, decision=decision)
        for prefix, namespace in working.namespaces():
            changes.bind(prefix, namespace, replace=True)
        new_facts = changes.serialize(format="turtle", encoding="utf-8").rstrip()
        source_after = source_before + b"\n" + new_facts + b"\n"
        baseline.write_bytes(source_after)
        (checkout / APPROVED).write_bytes(approved_after)
        if not isomorphic(working + changes, Graph().parse(baseline, format="turtle")):
            raise ValueError("Appending the Core facts changed statements outside the approved addition.")
        rebuilt = prepared(checkout, root, header, baseline, workspace / "after.ttl", rehearsal=selection["preview"])
        expected = packaged + addition(packaged, proposal, identifiers, decision)
        if not isomorphic(rebuilt, expected):
            raise ValueError("The rebuilt Core package differs from the approved graph addition.")
        conforms, _, report = validate(rebuilt, shacl_graph=shapes, inference="none")
        if not conforms:
            raise ValueError(f"The rebuilt Core graph violates its packaged shapes.\n{report}")
        changed = {CORE: (source_before, source_after), APPROVED: (approved_before, approved_after)}
        changed.update(refresh_registers(checkout))
        changed.update(refresh_answers(checkout, root, selected, rebuilt))
        scope = "rehearsal" if rehearsal else "reference"
        preamble = (f"Core process-map addition ({scope})\nSource commit: {selection['commit']}\n{map_origin}"
                    f"Decision: {decision}\n"
                    f"Proposal SHA-256: {proposal_digest}\nApproval SHA-256: {approval_digest}\n\n").encode("ascii")
        return preamble + b"".join(source_patch.patch_file(name, *changed[name]) for name in sorted(changed))


REGISTER_FILES = [
    PROJECT / "registers/sources.csv", PROJECT / "registers/sources.md",
    PROJECT / "registers/core-source-trace.csv",
]

REPLAY = """
from pathlib import Path
import sys
checkout, release, index, patch_graph = sys.argv[1:]
sys.path.insert(0, checkout)
from ds_business_process.intake.core_process_source import update_answers
update_answers(Path(release), Path(index), Path(patch_graph))
"""


def refresh_registers(checkout):
    before = {path: (checkout / path).read_bytes() for path in REGISTER_FILES}
    source_patch.command([sys.executable, "-B", str(checkout / SOURCE_REGISTER)], cwd=checkout,
                         stdout=subprocess.DEVNULL)
    return {path: (old, (checkout / path).read_bytes()) for path, old in before.items()
            if (checkout / path).read_bytes() != old}


def refresh_answers(checkout, root, selected, rebuilt):
    answers = PROJECT / "regression/answers"
    before = {path.relative_to(checkout): path.read_bytes() for path in (checkout / answers).glob("*.csv")}
    with TemporaryDirectory(prefix="core-competency-replay-") as folder:
        scratch = Path(folder)
        index_file = scratch / "selection.json"
        index_file.write_text(json.dumps(selected), encoding="utf-8")
        graph_file = scratch / "core.ttl"
        rebuilt.serialize(graph_file, format="turtle")
        source_patch.command([sys.executable, "-I", "-B", "-c", REPLAY, str(checkout), str(root),
                              str(index_file), str(graph_file)], cwd=checkout)
    return {path: (old, (checkout / path).read_bytes()) for path, old in before.items()
            if (checkout / path).read_bytes() != old}


def update_answers(root, index_file, graph_file):
    """Replay Core-dependent questions against the reviewed graph delta."""
    from collections import Counter
    import runpy

    from ds_business_process.validation.dsbp_checks import answer_rows, question_graph, read_answer

    project = Path(__file__).resolve().parents[1]
    regression = project / "regression"
    runner = project / "batches/B72-release-package-inputs/replay_questions.py"
    sys.path.insert(0, str(runner.parent))
    replay = runpy.run_path(str(runner))
    selected = json.loads(index_file.read_bytes())
    cases = json.loads((regression / "cases.json").read_bytes())
    replay["validate_query_coverage"](cases, regression)
    cases = [case for case in cases.values() if "core" in {*case["modules"], *case.get("named_modules", [])}]
    needed = {module for case in cases for module in [*case["modules"], *case.get("named_modules", [])]}
    modules = {row["module"]: build_picklists.read_graph(root, row)
               for row in selected["inputs"] if row["module"] in needed}
    alternate = {**modules, "core": Graph().parse(graph_file, format="turtle")}
    for case in cases:
        before = replay["scoped_graph"](case, modules)
        after = replay["scoped_graph"](case, alternate)
        for name in case["queries"]:
            query = regression / "queries" / f"{name}.rq"
            text = query.read_text(encoding="utf-8")
            expected = regression / "answers" / f"{name}.csv"
            names, rows = read_answer(expected)
            baseline_names, baseline = answer_rows(question_graph(before, query), text)
            result_names, result = answer_rows(question_graph(after, query), text)
            if names != baseline_names or Counter(rows) != Counter(baseline):
                raise ValueError(f"The committed Core competency answer is stale: {name}.")
            if names != result_names:
                raise ValueError(f"The Core addition changed the result columns: {name}.")
            if name in case.get("empty_result_controls", {}):
                if result:
                    raise ValueError(f"The Core addition violates an answer that must stay empty: {name}.")
                control = replay["scoped_graph"](
                    case, alternate, extra_fixtures=(case["empty_result_controls"][name],))
                control_names, control_rows = answer_rows(question_graph(control, query), text)
                expected_names, expected_rows = read_answer(regression / "control-answers" / f"{name}.csv")
                if control_names != expected_names or not expected_rows or Counter(control_rows) != Counter(expected_rows):
                    raise ValueError(f"The Core addition changes the competency control: {name}.")
            if Counter(rows) != Counter(result):
                if not result:
                    raise ValueError(f"The Core addition empties a competency answer without a control: {name}.")
                remaining = Counter(result)
                ordered = []
                for row in rows:
                    if remaining[row]:
                        ordered.append(row)
                        remaining[row] -= 1
                ordered.extend(sorted(remaining.elements()))
                with expected.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(names)
                    writer.writerows(ordered)
