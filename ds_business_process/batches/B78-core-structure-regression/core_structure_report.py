"""Write the Core identity and taxonomy report from the working reference."""

from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CORE = PROJECT / "ontology/core/core.ttl"
MIGRATION = PROJECT / "migration"
OUTPUT = MIGRATION / "core-structure-report.md"
OLD_ONTOLOGY = "business_architecture/ontology"
IDENTITY_INPUTS = (
    f"{OLD_ONTOLOGY}/step4/baseline/step2-identity-map.json",
    f"{OLD_ONTOLOGY}/build/output/step2-identity-map.json",
)
IDENTITY_REPORT = f"{OLD_ONTOLOGY}/build/output/step2-identity-report.md"
TAXONOMY_INPUTS = (
    f"{OLD_ONTOLOGY}/build/output/step3-taxonomy.ttl",
    f"{OLD_ONTOLOGY}/step4/baseline/step3-taxonomy.ttl",
)
TAXONOMY_REPORT = f"{OLD_ONTOLOGY}/build/output/step3-taxonomy-report.md"
REPLAY_FILES = (
    f"{OLD_ONTOLOGY}/build/step2-identity-map.py",
    f"{OLD_ONTOLOGY}/build/step3-skos-taxonomy.py",
    f"{OLD_ONTOLOGY}/release/frozen/b75fd991e243-downstream_process_map.json",
    f"{OLD_ONTOLOGY}/build/output/step3b-adoptions.json",
    f"{OLD_ONTOLOGY}/build/output/step3c-definition-authoring-workbook.xlsx",
)
ORIGINAL_SCHEME = URIRef("https://w3id.org/mpc/ontology/modules/core")
INTAKE = Namespace("https://w3id.org/mpc/ontology/intake/")
ORIGINAL_APQC = URIRef("https://w3id.org/mpc/ontology/source/apqc-pcf-7.2.2")
NON_PROSE_PROPERTIES = {SKOS.notation, DCTERMS.identifier, DCTERMS.issued, OWL.deprecated}
PROCESS_PROPERTIES = {SKOS.broader, SKOS.notation, SKOS.definition, OWL.deprecated, INTAKE.status}
ASSIGNABLE_FIELDS = {"skos_notation", "minted", "proposed_repo_id"}
IDENTITY = runpy.run_path(str(HERE / "trace_predecessor_identity.py"))
AUTHORITY = runpy.run_path(str(PROJECT / "process-authority/authority_graph.py"))


def snapshot_counts(rows):
    return {
        "Nodes processed": len(rows),
        "IDs preserved as skos:notation": sum(row["skos_notation"] is not None for row in rows),
        "Minted stub slugs": sum(row["minted"] for row in rows),
        "Deprecated tombstones": sum(row["deprecated"] for row in rows),
    }


def compare_identity_snapshots(earlier, curated, historical_report):
    baseline, _ = IDENTITY["snapshot_index"](earlier)
    updated, _ = IDENTITY["snapshot_index"](curated)
    if not baseline.keys() <= updated.keys():
        raise ValueError("The original snapshot must have unique IRIs preserved in the curated snapshot.")
    assignments = 0
    for iri, previous in baseline.items():
        current = updated[iri]
        changed = (previous.keys() ^ current.keys()) | {
            field for field in previous.keys() & current.keys() if previous[field] != current[field]
        }
        if not changed:
            continue
        if (changed != ASSIGNABLE_FIELDS or previous["minted"] is not True or previous["skos_notation"] is not None
                or current["minted"] is not False or not current["skos_notation"]
                or current["proposed_repo_id"] != current["skos_notation"]):
            raise ValueError(f"Unexpected identity snapshot shift for {iri}.")
        assignments += 1
    before, after = snapshot_counts(earlier), snapshot_counts(curated)
    for label, count in before.items():
        values = re.findall(rf"^- {re.escape(label)}: (\d+)(?= |$)", historical_report, re.MULTILINE)
        if values != [str(count)]:
            raise ValueError(f"The historical report disagrees with the original snapshot for {label}.")
    for check in ("Slug collisions", "URI collisions", "Orphan nodes"):
        if re.findall(rf"^- {check}: (.*)$", historical_report, re.MULTILINE) != ["none"]:
            raise ValueError(f"The historical report requires a clean {check.lower()} result.")
    stubs = re.findall(r"^\| L(\d+) \| (.*?) \| `(.*?)` \| `(.*?)` \|$", historical_report, re.MULTILINE)
    expected = [(str(row["level"]), row["name"], row["slug"], row["proposed_repo_id"])
                for row in earlier if row["minted"]]
    if stubs != expected:
        raise ValueError("The historical report disagrees with the original minted identity table.")
    return before, after, assignments


def verify_taxonomy_snapshot(original, duplicate, identities, report):
    if original != duplicate:
        raise ValueError("The two frozen Step 3 taxonomy files have different bytes.")
    graph = Graph().parse(data=original, format="turtle")
    if (ORIGINAL_SCHEME, RDF.type, SKOS.ConceptScheme) not in graph:
        raise ValueError("The archived Step 3 taxonomy has no recognized ConceptScheme.")
    if (ORIGINAL_APQC, RDF.type, DCTERMS.BibliographicResource) not in graph:
        raise ValueError("The archived taxonomy is missing its APQC edition resource.")
    indexed, _ = IDENTITY["snapshot_index"](identities)
    records = {URIRef(iri): row for iri, row in indexed.items()}
    by_slug = {row["slug"]: iri for iri, row in records.items()}
    nodes = set(graph.subjects(SKOS.inScheme, ORIGINAL_SCHEME))
    if nodes != records.keys() or nodes != set(graph.subjects(RDF.type, SKOS.Concept)):
        raise ValueError("The Step 3 process set disagrees with the earlier Step 2 identities.")
    if any(node not in nodes for prop in PROCESS_PROPERTIES for node in graph.subjects(prop, None)):
        raise ValueError("The archived taxonomy asserts process properties outside its process scheme.")
    roots = {iri for iri, row in records.items() if row["parent_slug"] is None}
    if (roots != set(graph.objects(ORIGINAL_SCHEME, SKOS.hasTopConcept))
            or roots != set(graph.subjects(SKOS.topConceptOf, ORIGINAL_SCHEME))):
        raise ValueError("The Step 3 root set disagrees with the earlier Step 2 identities.")
    for node, row in records.items():
        parents = {by_slug[row["parent_slug"]]} if row["parent_slug"] is not None else set()
        notations = {Literal(row["skos_notation"])} if row["skos_notation"] is not None else set()
        if (set(graph.objects(node, SKOS.broader)) != parents
                or set(graph.objects(node, SKOS.notation)) != notations
                or set(graph.objects(node, SKOS.prefLabel)) != {Literal(row["name"], lang="en")}):
            raise ValueError(f"The frozen taxonomy and identity snapshot disagree for {node}.")

    blocked = {node for node in nodes if (node, INTAKE.status, Literal("blocked", lang="en")) in graph}
    retired = {node for node in nodes if AUTHORITY["deprecated"](graph, node)}
    if retired != {node for node, record in records.items() if record["deprecated"]}:
        raise ValueError("The archived taxonomy deprecation flags disagree with its identity snapshot.")
    definitions = {node for node in nodes if (node, SKOS.definition, None) in graph}
    for node in definitions:
        AUTHORITY["literal"](graph, node, SKOS.definition)
    if (blocked | retired) & definitions:
        raise ValueError("The archived taxonomy defines a blocked or retired process.")
    workbook = set(graph.subjects(DCTERMS.title, Literal("Step 3c definition workbook, approved row", lang="en")))
    approved = {node for node in nodes if workbook.intersection(graph.objects(node, DCTERMS.source))}
    if not approved <= definitions:
        raise ValueError("An approved workbook process lacks its archived definition.")
    labels = list(graph.subject_objects(SKOS.altLabel))
    references = list(graph.subject_objects(DCTERMS.references))
    if any(node not in approved for node, _ in labels + references):
        raise ValueError("An archived alternative label or reference lacks its workbook approval.")
    if any(not AUTHORITY["is_text"](label) for _, label in labels):
        raise ValueError("An archived alternative label lacks text.")
    for target in {target for _, target in references}:
        identifiers = set(graph.objects(target, DCTERMS.identifier))
        identifier = next(iter(identifiers)) if len(identifiers) == 1 else None
        if ((target, RDF.type, DCTERMS.BibliographicResource) not in graph
                or set(graph.objects(target, DCTERMS.isPartOf)) != {ORIGINAL_APQC}
                or not isinstance(identifier, Literal) or identifier.language is not None
                or identifier.datatype not in {None, XSD.string} or not re.fullmatch(r"[0-9]+", str(identifier))):
            raise ValueError("An archived APQC reference lacks its verified edition or element identifier.")
    sources = {(node, source) for node in definitions for source in graph.objects(node, DCTERMS.source)}
    titles = {}
    for source in {source for _, source in sources}:
        values = set(graph.objects(source, DCTERMS.title))
        if len(values) != 1 or any(not AUTHORITY["is_text"](title) for title in values):
            raise ValueError("An archived definition source must have one text title.")
        titles[source] = str(next(iter(values)))
    adopted = {node for node, source in sources if (source, DCTERMS.isPartOf, ORIGINAL_APQC) in graph}
    authored = {node for node, source in sources if titles[source].startswith("Human-authored definition, approved")}
    breakdown = re.findall(
        r"^- `skos:definition` present: (\d+) of (\d+) \((\d+) triangulated APQC/EIA, "
        r"(\d+) human-authored L1-L3, (\d+) workbook-approved\)$", report, re.MULTILINE
    )
    if len(breakdown) != 1 or tuple(map(int, breakdown[0])) != (
        len(definitions), len(nodes), len(adopted), len(authored), len(approved)
    ):
        raise ValueError("The historical Step 3 definition breakdown disagrees with its graph.")
    untagged = sum(
        isinstance(value, Literal) and value.language is None and predicate not in NON_PROSE_PROPERTIES
        for _, predicate, value in graph
    )
    metrics = {
        "Concepts": ("Process concepts", len(nodes)),
        "Triples": ("Triples", len(graph)),
        "`skos:broader` links": ("Direct parent links", len(nodes - roots)),
        "`skos:notation` present": ("Processes with a notation", sum(row["skos_notation"] is not None for row in identities)),
        "`skos:definition` present": ("Processes with a definition", len(definitions)),
        "Untagged literals": ("Untagged prose literals", untagged),
    }
    for report_label, (_, count) in metrics.items():
        values = re.findall(rf"^- {re.escape(report_label)}: (\d+)(?= |$)", report, re.MULTILINE)
        if values != [str(count)]:
            raise ValueError(f"The historical Step 3 report disagrees with its graph for {report_label}.")
    published_roots = re.findall(r"^- Top concepts: (.+)$", report, re.MULTILINE)
    expected_roots = {records[node]["slug"] for node in roots}
    if len(published_roots) != 1:
        raise ValueError("Expected one top-concepts line in the historical Step 3 report.")
    listed = re.findall(r"`([^`]+)`", published_roots[0])
    if len(listed) != len(roots) or set(listed) != expected_roots:
        raise ValueError("The historical Step 3 report disagrees with the taxonomy roots.")
    overlay = re.findall(
        r"^- Workbook overlay: (\d+) approved rows .*?, (\d+) altLabels, (\d+) APQC references, "
        r"intake annotations\); (\d+) blocked rows .*?; (\d+) retired row", report, re.MULTILINE
    )
    overlay_counts = (len(approved), len(labels), len(references), len(blocked), len(retired))
    if len(overlay) != 1 or tuple(map(int, overlay[0])) != overlay_counts:
        raise ValueError("The historical Step 3 workbook counts disagree with its graph.")
    labels = ("Workbook-approved processes", "Workbook alternative labels", "Workbook APQC references",
              "Blocked processes", "Retired processes")
    return [*metrics.values(), ("Roots", len(roots)), *zip(labels, overlay_counts)]


def render(graph, dispositions, identity_comparison=None, old_taxonomy=None, receipts=None):
    scheme, = graph.subjects(RDF.type, OWL.Ontology)
    processes = set(graph.subjects(SKOS.inScheme, scheme))
    active = {process for process in processes if not AUTHORITY["deprecated"](graph, process)}
    roots = sorted((AUTHORITY["literal"](graph, root, SKOS.notation),
                    AUTHORITY["literal"](graph, root, SKOS.prefLabel))
                   for root in graph.objects(scheme, SKOS.hasTopConcept))
    counts = Counter(row["status"] for row in dispositions)
    if counts.keys() - IDENTITY["STATUSES"]:
        raise ValueError("Unrecognized Core process disposition.")
    lines = [
        "# Core identity and taxonomy",
        "",
        "This report describes working Core and the dispositions of predecessor process identities.",
        "The Core process map links each predecessor identity to its disposition.",
        "[Core process map](core-process-map.csv) · [Working Core](../ontology/core/core.ttl)",
        "",
        "## Process identity",
        "",
        "| Predecessor disposition | Processes |",
        "| --- | ---: |",
        *(f"| {status.title()} | {counts[status]} |"
          for status in ("retained", "relabeled", "modified", "deprecated", "excluded")),
        f"| Total | {len(dispositions)} |",
        "",
    ]
    if identity_comparison is not None:
        before, after, assigned = identity_comparison
        shared = before["Nodes processed"]
        added = after["Nodes processed"] - shared
        lines += [
            "## Verified predecessor snapshots",
            "",
            f"The earlier Step 2 snapshot retains {shared} process IRIs in the curated predecessor map.",
            f"The curated map adds {added} identities and assigns notations to {assigned} existing identities.",
            "Those assignments preserve the earlier process IRIs and hierarchy.",
            "The current migration map records one disposition for every curated identity.",
            "",
            "| Identity count | Earlier snapshot | Curated snapshot |",
            "|---|---:|---:|",
            *(f"| {label} | {before[key]} | {after[key]} |" for label, key in (
                ("Processes", "Nodes processed"),
                ("Processes with a notation", "IDs preserved as skos:notation"),
                ("Processes with a generated identifier", "Minted stub slugs"),
                ("Deprecated processes", "Deprecated tombstones"),
            )),
            "",
        ]
    if old_taxonomy is not None:
        lines += [
            "## Verified predecessor taxonomy",
            "",
            "The two archived Step 3 taxonomy files contain the same graph bytes.",
            "The archived report counts below were checked against that graph.",
            "The Core process map records a disposition for each of its process IRIs.",
            "",
            "| Archived Step 3 measure | Count |",
            "|---|---:|",
            *(f"| {label} | {count} |" for label, count in old_taxonomy),
            "",
        ]
    if receipts is not None:
        lines += [
            "## Archived inputs",
            "",
            f"Protected source commit: `{IDENTITY['BASELINE']}`.",
            "",
            "| Source path | Bytes | SHA-256 |",
            "|---|---:|---|",
            *(f"| `{path}` | {size} | `{digest}` |" for path, size, digest in receipts),
            "",
        ]
    lines += [
        "Every process ID in the current tree comes from the Core notation.",
        "The exports use the IRI to connect a process across modules.",
        "[Process map export](../process-authority/downstream_process_map.json)",
        "",
        "## Taxonomy",
        "",
        "| Working Core measure | Count |",
        "| --- | ---: |",
        f"| Triples | {len(graph)} |",
        f"| Process concepts | {len(processes)} |",
        f"| Active processes | {len(active)} |",
        f"| Deprecated process concepts | {len(processes - active)} |",
        f"| Roots | {len(roots)} |",
        f"| Asserted direct parent links on active processes | "
        f"{sum(len(set(graph.objects(process, SKOS.broader))) for process in active)} |",
        f"| Active processes with a notation | {sum((p, SKOS.notation, None) in graph for p in active)} |",
        f"| Active processes with a definition | {sum((p, SKOS.definition, None) in graph for p in active)} |",
        f"| Active processes with an alternative label | {sum((p, SKOS.altLabel, None) in graph for p in active)} |",
        "",
        "Roots",
        "",
        *(f"- {label} (`{ident}`)" for ident, label in roots),
        "",
        "The [Core checks](../validation/README.md) verify identity and hierarchy.",
        "The [coverage register](../registers/coverage.md) records the remaining work on definitions and evidence.",
    ]
    return "\n".join(lines) + "\n"


def verify_current_core(graph, dispositions):
    scheme = AUTHORITY["core_scheme"](graph)
    processes = set(graph.subjects(SKOS.inScheme, scheme))
    legacy = {URIRef(row["baseline_iri"]) for row in dispositions}
    used = {term for triple in graph for term in triple if isinstance(term, URIRef)}
    if legacy & used:
        raise ValueError("The working Core contains an IRI from the predecessor process map.")
    if (processes != set(graph.subjects(AUTHORITY["DS"].taxonomyLevel, None))
            or processes != AUTHORITY["core_processes"](graph, scheme)):
        raise ValueError("The working Core process scheme and taxonomy levels disagree.")
    deprecation = {process: AUTHORITY["deprecated"](graph, process) for process in sorted(processes)}
    levels = {}
    for process, retired in deprecation.items():
        _, level = AUTHORITY["process_identity"](graph, process, scheme)
        AUTHORITY["literal"](graph, process, SKOS.prefLabel)
        AUTHORITY["literal"](graph, process, SKOS.definition, required=not retired)
        if any(not AUTHORITY["is_text"](label) for label in graph.objects(process, SKOS.altLabel)):
            raise ValueError(f"Invalid working Core alternative label for {process}.")
        if not retired:
            levels[process] = level
    AUTHORITY["core_parents"](graph, scheme, levels)
    for row in dispositions:
        if row["status"] == "excluded":
            continue
        process = URIRef(row["new_iri"])
        if process not in processes:
            raise ValueError(f"No working Core process exists for {process}.")
        if deprecation[process] != (row["status"] == "deprecated"):
            raise ValueError(f"Current deprecation disagrees with the disposition for {process}.")


def current_report():
    with (MIGRATION / "core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != list(IDENTITY["MAP_FIELDS"]):
            raise ValueError("Unexpected current migration columns.")
        rows = list(reader)
    repo, commit = IDENTITY["REPO"], IDENTITY["BASELINE"]
    IDENTITY["verify_commit"](repo, commit)
    paths = (*IDENTITY_INPUTS, IDENTITY_REPORT, *TAXONOMY_INPUTS, TAXONOMY_REPORT)
    inputs = {path: IDENTITY["committed_blob"](repo, commit, path) for path in paths}
    replay = {path: IDENTITY["committed_blob"](repo, commit, path) for path in REPLAY_FILES}
    receipts = [(path, len(blob), sha256(blob).hexdigest()) for path, blob in (inputs | replay).items()]
    earlier_bytes, curated_bytes, old_report, original, duplicate, report = inputs.values()
    curated = IDENTITY["trace"](curated_bytes, rows)["identities"]
    earlier = json.loads(earlier_bytes)
    comparison = compare_identity_snapshots(
        earlier, [row["historical"] for row in curated], old_report.decode("utf-8")
    )
    taxonomy = verify_taxonomy_snapshot(original, duplicate, earlier, report.decode("utf-8"))
    graph = Graph().parse(CORE)
    verify_current_core(graph, rows)
    return render(graph, rows, comparison, taxonomy, receipts)


if __name__ == "__main__":
    OUTPUT.write_text(current_report(), encoding="utf-8", newline="\n")
