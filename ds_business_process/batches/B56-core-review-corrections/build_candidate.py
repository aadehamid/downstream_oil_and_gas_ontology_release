"""Apply the confirmed semantic review corrections to B49's core candidate."""
from __future__ import annotations

import csv
import importlib.util
import re
from pathlib import Path

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
RELEASE = HERE.parents[1]
BELOW = HERE.parent / "B49-renewable-fuels" / "build_candidate.py"
_spec = importlib.util.spec_from_file_location("b49_build_candidate", BELOW)
b49 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b49)
d = b49.d

DECISION = "DSBP-DEC-0135"
FACT = URIRef(f"{d.DSBP}fact/DSBP-F-000002")
CARD_PROCESS = URIRef(f"{d.NEW_PROC}DSBP-P-000574")
CREDIT_PROCESS = URIRef(f"{d.NEW_PROC}DSBP-P-000618")
TRAINING = URIRef(f"{d.NEW_PROC}DSBP-P-000554")
CARD_EDGE = CARD_PROCESS, d.DSBP.governedBy, CREDIT_PROCESS
SCOPE = "held: the sources cover credit-bearing card programs and do not establish the rule for loyalty or prepaid accounts"

REFERENCE = re.compile(r"\b(?:CM|MS|RF|L[012])(?:-\d+| +\d+(?:\.\d+)*)(?:-\d+)*(?:/-\d+)*\b")
EXCLUDED_WORDING = {
    "DSBP-P-000128": {"(input assumptions, CM-1-1-4-1)": "(input assumptions)"},
    "DSBP-P-000213": {
        " (CM 1.1.2.9.1)": "",
        "the IRT optimization case (CM 1.1.5.5.4)": "the refinery transfer optimization case",
        " (CM 1.1.5.1.2.1, CM 1.1.5.1.2.5)": "",
    },
    "it-services": {" (CM 1.4)": ""},
}

OUT = {
    "core": RELEASE / "ontology/core/core.ttl",
    "approved": RELEASE / "migration/core-approved.txt",
    "processes": RELEASE / "migration/core-process-map.csv",
    "terms": RELEASE / "migration/core-term-map.csv",
    "sources": RELEASE / "migration/core-source-map.csv",
    "facts": RELEASE / "migration/core-fact-map.csv",
    "removals": RELEASE / "migration/core-removals.txt",
}


def hold_card_fact(graph, fact_rows, removals):
    if CARD_EDGE not in graph or not any(graph.predicate_objects(FACT)):
        raise ValueError(f"{FACT} or its direct statement is absent from the predecessor")
    row, = (row for row in fact_rows if row["new_iri"] == str(FACT) and row["status"] == "retained")
    removal = " ".join(d.local_id(row["baseline_iri"]).split("--"))
    if removal in removals:
        raise ValueError(f"{FACT} already has a removal entry")
    graph.remove(CARD_EDGE)
    graph.remove((FACT, None, None))
    row.update(new_iri="", status="excluded", note=f"{SCOPE} ({DECISION})")
    removals.append(removal)
    removals.sort()


def current_reference_targets(process_rows):
    return {d.local_id(row["baseline_iri"]): d.local_id(row["new_iri"])
            for row in process_rows if row["new_iri"]}


def translate_references(text, targets):
    def reference(match):
        codes = re.sub(r"[ .]+", "-", match.group()).split("/-")
        ancestor = codes[0].rsplit("-", 1)[0]
        return ", ".join(targets[code] for code in [codes[0], *(f"{ancestor}-{x}" for x in codes[1:])])

    return REFERENCE.sub(reference, text)


def update_current_references(graph, process_rows, predicates=(SKOS.scopeNote, SKOS.definition)):
    targets = current_reference_targets(process_rows)
    changed = set()
    for predicate in predicates:
        for subject, old in list(graph.subject_objects(predicate)):
            ident = d.local_id(str(subject))
            updated = str(old)
            for before, after in EXCLUDED_WORDING.get(ident, {}).items():
                updated = updated.replace(before, after)
            updated = translate_references(updated, targets)
            if updated != str(old):
                graph.remove((subject, predicate, old))
                graph.add((subject, predicate, Literal(updated, lang=old.language, datatype=old.datatype)))
                changed.add(ident)
    return changed


def revise_process_wording(graph):
    training = TRAINING
    training_parent = graph.value(training, SKOS.broader, any=False)
    requirement = "where the franchise agreement requires certification"
    graph.set((training, SKOS.prefLabel, Literal("Train Franchise Site Managers", lang="en")))
    graph.remove((training, SKOS.altLabel, None))
    graph.set((training, SKOS.definition, Literal(
        "Train franchise site managers to operate a branded site under its operating standards. Assess completion "
        "and certify trainees where the franchise agreement requires certification.", lang="en")))
    graph.set((training, SKOS.editorialNote, Literal(
        "The earlier company-specific label was generalized under the review correction. Franchise training "
        "and certification where required by agreement are covered.", lang="en")))
    graph.set((training, d.DSBP.primaryPurpose, Literal(
        "Prepare franchise site managers to operate to brand standards and certify them "
        f"{requirement}.", lang="en")))
    graph.set((training, d.DSBP.primaryOutputFlow, Literal(
        "Trained franchise site managers with training records and certification records "
        f"{requirement}", lang="en")))
    for before, after in (
        ("certification records", f"certification records {requirement}"),
        ("Brand and operating standards (CM-1-3-6-7, CM-1-3-3-6-4)",
         "Brand and operating standards (DSBP-P-000590, DSBP-P-000490)"),
    ):
        graph.remove((training, d.DSBP.keyInputFlow, Literal(before, lang="en")))
        graph.add((training, d.DSBP.keyInputFlow, Literal(after, lang="en")))
    graph.remove((training, DCTERMS.source, None))
    approved = set()
    for record in b49.read_sources(HERE / "sources.csv").values():
        approved.add(b49.B5.cite(graph, training, record))
    for subject, note in list(graph.subject_objects(SKOS.scopeNote)):
        updated = str(note).replace("Train and Certify AMPM Manager", "Train Franchise Site Managers")
        if subject == training:
            updated = re.sub(r" Generic reading \(review\): [^.]+\.", "", updated)
            updated = updated.replace(
                "Covers franchise-manager training and certification. Operate the commercial/brand/operating-standard "
                "training and certification program for franchise or branded-site managers.",
                "Covers training in brand and operating standards for franchise or branded-site managers. "
                "Certification and recertification apply where the agreement requires them.")
            updated = updated.replace(
                "administers certification and recertification with records",
                "administers any certification or recertification the franchise agreement requires and maintains records")
            updated = updated.replace(
                "administer certification and recertification with records",
                "administer any certification or recertification the franchise agreement requires and maintain records")
        elif subject == training_parent:
            updated = updated.replace(
                "training and certifying franchise site managers (DSBP-P-000554)",
                f"training franchise site managers and certifying them {requirement} (DSBP-P-000554)")
        if updated != str(note):
            graph.remove((subject, SKOS.scopeNote, note))
            graph.add((subject, SKOS.scopeNote, Literal(updated, lang=note.language)))
    pretreat = URIRef(f"{d.NEW_PROC}DSBP-P-000862")
    production = URIRef(f"{d.NEW_PROC}DSBP-P-000863")
    graph.set((pretreat, SKOS.definition, Literal(
        "Prepare waste and renewable feedstocks for conversion into fuel when the production route needs "
        "pretreatment. Examples include conditioning feedstocks for renewable diesel and esterification before "
        "transesterification in some biodiesel pathways.", lang="en")))
    graph.set((production, SKOS.definition, Literal(
        "Convert renewable feedstocks into fuels such as renewable diesel, renewable jet fuel, renewable naphtha "
        "and biodiesel at dedicated plants or at petroleum refineries converted for renewable fuel production. "
        "Examples include hydrotreating oils and fats and transesterification for biodiesel.", lang="en")))
    approved.update(d.local_id(str(term)) for term in (training, training_parent, pretreat, production))
    return approved


def build():
    graph, process_rows, approved, term_rows, source_rows, fact_rows, removals, _ = b49.build()
    hold_card_fact(graph, fact_rows, removals)
    approved.update(update_current_references(graph, process_rows))
    approved.update(revise_process_wording(graph))
    graph.add((CARD_PROCESS, SKOS.changeNote,
               Literal(f"The unqualified credit-governance fact is held under {DECISION}.", lang="en")))
    approved.update((d.local_id(str(CARD_PROCESS)), str(FACT)))
    training_row, = (row for row in process_rows if row["new_iri"] == str(TRAINING))
    training_row["status"] = "modified"
    training_row["note"] += f"; title and definition generalized ({DECISION})"
    return graph, approved, process_rows, fact_rows, removals, term_rows, source_rows


def write(directory=None):
    graph, approved, processes, facts, removals, terms, sources = build()
    paths = OUT if directory is None else {key: directory / path.name for key, path in OUT.items()}
    graph.serialize(paths["core"], format="turtle")
    for key, rows in (("processes", processes), ("facts", facts), ("terms", terms), ("sources", sources)):
        with paths[key].open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=b49.MAP_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    paths["approved"].write_text("".join(f"{item}\n" for item in sorted(approved)), encoding="utf-8", newline="\n")
    paths["removals"].write_text(
        f"# Direct triples absent from the candidate, including the held card relationship ({DECISION}).\n"
        + "".join(f"{item}\n" for item in removals), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path)
    args = parser.parse_args()
    write(args.out_dir)
