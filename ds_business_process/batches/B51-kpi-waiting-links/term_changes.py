"""Apply reviewed measure names, aliases and informed-process links to the KPI deliverables."""

import json
import re

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS
from rdflib.util import from_n3

from dsbp_checks import require_public_bibliography


def apply(graph, links, core, ds, path, *, register, party_path=None, rehearsal=False):
    records = json.loads(path.read_bytes())
    if not isinstance(records, list):
        raise ValueError("The measure term changes must be an ordered JSON list.")
    applied = set()
    decisions = []
    party = None
    known_decisions = (set(re.findall(r"^\| (DSBP-DEC-[0-9]{4,}) \|", register.read_text(encoding="utf-8"), re.M))
                       if records else set())
    for record in records:
        required = {"proposal", "approval", "decision", "subject", "changes"}
        if not isinstance(record, dict) or set(record) - {"definitionEvidence"} != required:
            raise ValueError("A measure term change needs proposal and approval digests, a decision, subject and changes.")
        sequence, decision = record["proposal"], record["decision"]
        if not isinstance(sequence, str) or not re.fullmatch(r"[0-9a-f]{64}", sequence) or sequence in applied:
            raise ValueError("A measure term change needs a unique proposal SHA-256.")
        if not isinstance(record["approval"], str) or not re.fullmatch(r"[0-9a-f]{64}", record["approval"]):
            raise ValueError("A measure term change needs an approval SHA-256.")
        if not isinstance(decision, str):
            raise ValueError("A measure term change needs a project or rehearsal decision ID.")
        if re.fullmatch(r"TRAINING-[0-9]+", decision):
            if not rehearsal:
                raise ValueError("A training term change requires a rehearsal build.")
        elif decision not in known_decisions:
            raise ValueError(f"The measure term change decision is absent from the register: {decision}.")
        applied.add(sequence)
        if decision not in decisions:
            decisions.append(decision)
        subject = record["subject"]
        if not isinstance(subject, str) or not subject.startswith(f"{ds}measure/"):
            raise ValueError("A measure term change needs a KPI measure IRI.")
        measure = URIRef(subject)
        if (measure, RDF.type, ds.MeasureDefinition) not in graph:
            raise ValueError(f"The approved measure is absent from the KPI graph: {measure}.")
        changes = record["changes"]
        if not isinstance(changes, list) or not changes:
            raise ValueError("An approved measure term change needs at least one RDF edit.")
        citation = None
        superseded = set()
        edited_sources = set()
        if "definitionEvidence" in record:
            if party is None and party_path is not None:
                party = Graph().parse(party_path, format="turtle")
            citation, superseded = public_citation(record["definitionEvidence"], (graph, core, party))
        predicates = set()
        for row in changes:
            if not isinstance(row, dict) or set(row) != {"predicate", "remove", "add"}:
                raise ValueError("A measure RDF edit needs a predicate and its removals and additions.")
            predicate = URIRef(row["predicate"])
            if predicate not in {SKOS.prefLabel, SKOS.altLabel, SKOS.definition, ds.informsProcess, DCTERMS.source} or predicate in predicates:
                raise ValueError(f"Unsupported or repeated measure term predicate: {predicate}.")
            predicates.add(predicate)
            removed, added = terms(row["remove"]), terms(row["add"])
            previous = set(graph.objects(measure, predicate))
            if not (removed or added) or not removed <= previous or added & previous:
                raise ValueError(f"The approved edit of {predicate} does not match the current measure.")
            if predicate == ds.informsProcess:
                links = edit_links(graph, links, core, ds, measure, decision, removed, added)
            elif predicate == DCTERMS.source:
                expected_added = set() if citation in previous else {citation}
                if citation is None or removed != superseded or added != expected_added:
                    raise ValueError("The citation edits must match the approved definition evidence.")
                edited_sources = removed
            elif any(not isinstance(term, Literal) or term.language != "en" or not str(term).strip()
                     for term in removed | added):
                raise ValueError("Measure names, aliases and definitions must be English literals.")
            for term in removed:
                graph.remove((measure, predicate, term))
            for term in added:
                graph.add((measure, predicate, term))
        if SKOS.definition in predicates:
            definitions = set(graph.objects(measure, SKOS.definition))
            if (citation is None or len(definitions) != 1 or (measure, DCTERMS.source, citation) not in graph
                    or superseded != edited_sources):
                raise ValueError("A revised definition needs one definition and its approved public citation.")
        elif citation is not None:
            raise ValueError("A definition evidence record needs a revised definition.")
        preferred = list(graph.objects(measure, SKOS.prefLabel))
        aliases = [str(term).casefold() for term in graph.objects(measure, SKOS.altLabel)]
        if len(aliases) != len(set(aliases)):
            raise ValueError(f"The approved change gives {measure} duplicate aliases.")
        if (len(preferred) != 1 or not isinstance(preferred[0], Literal) or preferred[0].language != "en"
                or str(preferred[0]).casefold() in aliases):
            raise ValueError(f"The approved change gives {measure} an invalid preferred label.")
    return links, decisions


def public_citation(evidence, dependencies):
    if (not isinstance(evidence, dict) or set(evidence) - {"superseded"} != {"source", "locator"}
            or any(not isinstance(evidence[key], str) or not evidence[key].strip() for key in ("source", "locator"))):
        raise ValueError("A definition evidence record needs one public source IRI and its supporting locator.")
    source = URIRef(evidence["source"])
    former_sources = evidence.get("superseded", [])
    if not isinstance(former_sources, list) or any(not isinstance(value, str) or not value.strip()
                                                   for value in former_sources):
        raise ValueError("Superseded definition sources must be a list of IRIs.")
    superseded = {URIRef(value) for value in former_sources}
    if source in superseded or len(superseded) != len(former_sources):
        raise ValueError("Superseded definition sources must be distinct from each other and from the approved source.")
    owners = [owner for owner in dependencies if owner is not None
              and (source, RDF.type, DCTERMS.BibliographicResource) in owner]
    if len(owners) != 1:
        raise ValueError(f"The definition needs one public bibliography owner in the KPI dependencies: {source}.")
    require_public_bibliography(owners[0], source)
    return source, superseded


def terms(values):
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise ValueError("An approved RDF change needs a list of RDF terms.")
    parsed = {from_n3(value) for value in values}
    if len(parsed) != len(values):
        raise ValueError("An approved RDF change repeats a term.")
    return parsed


def edit_links(graph, links, core, ds, measure, decision, removed, added):
    if any(not isinstance(term, URIRef) for term in removed | added):
        raise ValueError("An informed-process link needs a process IRI.")
    primary = graph.value(measure, ds.isMeasureOf, any=False)
    for target in added:
        if (target == primary or not str(target).startswith(f"{ds}process/")
                or (target, RDF.type, SKOS.Concept) not in core or (target, ds.taxonomyLevel, None) not in core
                or (target, ds.conceptKind, ds["concept-kind/structural-anchor"]) in core):
            raise ValueError(f"The approved informed-process target is ineligible: {target}.")
    notation = str(graph.value(measure, SKOS.notation, any=False))
    measure_rows = [row for row in links if row["notation"] == notation]
    measure_keys = {row["measure_key"] for row in measure_rows}
    if len(measure_keys) != 1:
        raise ValueError(f"The measure needs one key in the delivery link table: {measure}.")
    measure_key = measure_keys.pop()
    deleting = {str(term).rsplit("/", 1)[-1] for term in removed}
    adding = {str(term).rsplit("/", 1)[-1] for term in added}
    related = [row for row in measure_rows if row["link"] == "informsProcess"]
    removed_rows = [row for row in related if row["process"] in deleting]
    if len(removed_rows) != len(deleting) or {row["process"] for row in removed_rows} != deleting:
        raise ValueError("The removed process links do not match unique rows of the delivery link table.")
    if any(row["waits_for"] for row in removed_rows):
        raise ValueError("Resolve the waiting link decision before removing its process.")
    if adding & {row["process"] for row in related}:
        raise ValueError("The delivery table already lists an added informed-process target.")
    keeping = [row for row in links if row not in removed_rows]
    for target in added:
        keeping.append({"notation": notation, "measure_key": measure_key, "link": "informsProcess",
                        "process": str(target).rsplit("/", 1)[-1], "match": "exact",
                        "reason": f"Approved measure term change ({decision}).", "waits_for": ""})
    return keeping
