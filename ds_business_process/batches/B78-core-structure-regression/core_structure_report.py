"""Write the Core identity and taxonomy report from the working reference."""

from collections import Counter
import csv
import json
from pathlib import Path
import re
import runpy

from rdflib import Graph, Literal
from rdflib.namespace import OWL, RDF, SKOS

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
ASSIGNABLE_FIELDS = {"skos_notation", "minted", "proposed_repo_id"}


def snapshot_counts(rows):
    return {
        "Nodes processed": len(rows),
        "IDs preserved as skos:notation": sum(row["skos_notation"] is not None for row in rows),
        "Minted stub slugs": sum(row["minted"] for row in rows),
        "Deprecated tombstones": sum(row["deprecated"] for row in rows),
    }


def compare_identity_snapshots(earlier, curated, historical_report):
    baseline = {row["uri"]: row for row in earlier}
    updated = {row["uri"]: row for row in curated}
    if len(baseline) != len(earlier) or not baseline.keys() <= updated.keys():
        raise ValueError("The original snapshot must have unique IRIs preserved in the curated snapshot.")
    assignments = 0
    for iri, previous in baseline.items():
        current = updated[iri]
        changed = {field for field in previous.keys() | current.keys() if previous.get(field) != current.get(field)}
        if not changed:
            continue
        if (changed != ASSIGNABLE_FIELDS or previous["minted"] is not True or previous["skos_notation"] is not None
                or current["minted"] is not False or not current["skos_notation"]
                or current["proposed_repo_id"] != current["skos_notation"]):
            raise ValueError(f"Unexpected identity snapshot shift for {iri}.")
        assignments += 1
    before, after = snapshot_counts(earlier), snapshot_counts(curated)
    for label, count in before.items():
        values = re.findall(rf"^- {re.escape(label)}: (\d+)\b", historical_report, re.MULTILINE)
        if values != [str(count)]:
            raise ValueError(f"The historical report disagrees with the original snapshot for {label}.")
    return before, after, assignments


def render(graph, dispositions, identity_comparison=None):
    scheme, = graph.subjects(RDF.type, OWL.Ontology)
    processes = set(graph.subjects(SKOS.inScheme, scheme))
    deprecated = {
        process for process, flag in graph.subject_objects(OWL.deprecated)
        if isinstance(flag, Literal) and flag.value is True
    }
    active = processes - deprecated
    roots = sorted((str(graph.value(root, SKOS.notation, any=False)),
                    str(graph.value(root, SKOS.prefLabel, any=False)))
                   for root in graph.objects(scheme, SKOS.hasTopConcept))
    counts = Counter(row["status"] for row in dispositions)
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


def current_report():
    with (MIGRATION / "core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    identity = runpy.run_path(str(HERE / "trace_predecessor_identity.py"))
    repo, commit = identity["REPO"], identity["BASELINE"]
    identity["verify_commit"](repo, commit)
    earlier_bytes, curated_bytes, old_report = [
        identity["committed_blob"](repo, commit, path) for path in (*IDENTITY_INPUTS, IDENTITY_REPORT)
    ]
    curated = identity["trace"](curated_bytes, rows)["identities"]
    comparison = compare_identity_snapshots(
        json.loads(earlier_bytes), [row["historical"] for row in curated], old_report.decode("utf-8")
    )
    return render(Graph().parse(CORE), rows, comparison)


if __name__ == "__main__":
    OUTPUT.write_text(current_report(), encoding="utf-8", newline="\n")
