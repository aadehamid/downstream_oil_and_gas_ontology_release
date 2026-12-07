"""Write the Core identity and taxonomy report from the working reference."""

from collections import Counter
import csv
from pathlib import Path

from rdflib import Graph, Literal
from rdflib.namespace import OWL, RDF, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CORE = PROJECT / "ontology/core/core.ttl"
MIGRATION = PROJECT / "migration"
OUTPUT = MIGRATION / "core-structure-report.md"


def render(graph, dispositions):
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
        "The predecessor's authoring reports record its workbook and identifier choices.",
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
    return render(Graph().parse(CORE), rows)


if __name__ == "__main__":
    OUTPUT.write_text(current_report(), encoding="utf-8", newline="\n")
