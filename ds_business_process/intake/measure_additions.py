"""Build the RDF and migration links for an approved measure addition."""

import json
import re

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


def english(value):
    return Literal(value, lang="en")


def next_notation(notations):
    numbers = []
    for notation in notations:
        if not re.fullmatch(r"DSBP-M-[0-9]{6}", notation):
            raise ValueError(f"Invalid KPI source notation: {notation}.")
        numbers.append(int(notation.rsplit("-", 1)[1]))
    number = max(numbers, default=0) + 1
    if number >= 1_000_000:
        raise ValueError("The KPI measure identifier range is full.")
    return f"DSBP-M-{number:06d}"


def eligible_process(term, ds, core):
    return (str(term).startswith(f"{ds}process/") and (term, RDF.type, SKOS.Concept) in core
            and (term, ds.taxonomyLevel, None) in core
            and (term, ds.conceptKind, ds["concept-kind/structural-anchor"]) not in core
            and (term, OWL.deprecated, None) not in core)


def sources(facts, graphs):
    records = facts["definitionEvidence"]
    found = set()
    for row in records:
        source = URIRef(row["source"])
        owners = [name for name, graph in graphs.items() if (source, RDF.type, DCTERMS.BibliographicResource) in graph]
        if owners != [row["sourceOwner"]] or source in found:
            raise ValueError(f"The measure evidence has a conflicting source or owner: {source}.")
        owner = graphs[owners[0]]
        require_public_bibliography(owner, source)
        if (source, OWL.deprecated, None) in owner:
            raise ValueError(f"The measure evidence source is deprecated: {source}.")
        found.add(source)
    if URIRef(facts["populationSource"]) not in found:
        raise ValueError("The population source needs a reviewed evidence entry.")
    return found


def addition(facts, notation, ds, graphs):
    kpi, core = graphs["kpi"], graphs["core"]
    subject = ds[f"measure/{notation}"]
    if (subject, None, None) in kpi or (None, None, subject) in kpi:
        raise ValueError(f"The measure identifier is already present: {subject}.")
    asserted_names = [facts["name"], *facts["aliases"]]
    proposed = {label.casefold() for label in asserted_names}
    held = {str(label).casefold() for measure in kpi.subjects(RDF.type, ds.MeasureDefinition)
            for predicate in (SKOS.prefLabel, SKOS.altLabel) for label in kpi.objects(measure, predicate)}
    if len(proposed) != len(asserted_names) or held.intersection(proposed):
        raise ValueError("An existing measure already uses a proposed name or alias.")

    citations = sources(facts, graphs)
    primary = URIRef(facts["measuredProcess"])
    informed = {URIRef(value) for value in facts["informedProcesses"]}
    if primary in informed or any(not eligible_process(term, ds, core) for term in {primary, *informed}):
        raise ValueError("Choose one measured process and distinct informed processes from the core.")
    graph = Graph()
    for predicate, obj in (
        (RDF.type, ds.MeasureDefinition), (RDF.type, SKOS.Concept), (SKOS.inScheme, ds.Measures),
        (SKOS.topConceptOf, ds.Measures), (SKOS.prefLabel, english(facts["name"])),
        (SKOS.definition, english(facts["definition"])), (SKOS.notation, Literal(notation)),
        (ds.unitOfMeasure, Literal(facts["unit"])), (ds.grain, Literal(facts["grain"])),
        (ds.constructionKind, ds[f"construction-kind/{facts['construction']}"]),
        (ds.additivity, ds[f"additivity/{facts['additivity']}"]), (ds.isMeasureOf, primary),
        (SKOS.scopeNote, english(f"Calculation: {facts['calculation']}")),
        (SKOS.scopeNote, english(f"Additivity: {facts['additivityReason']}")),
    ):
        graph.add((subject, predicate, obj))
    graph.add((ds.Measures, SKOS.hasTopConcept, subject))
    for predicate, values in ((SKOS.altLabel, map(english, facts["aliases"])),
                              (DCTERMS.source, citations), (ds.informsProcess, informed)):
        for obj in values:
            graph.add((subject, predicate, obj))
    if facts["direction"]:
        graph.add((subject, ds.directionOfBetter, URIRef(facts["direction"])))

    classifications = [(ds.measureNature, facts["nature"], facts["natureReason"]),
                       *((ds.measureRole, row["role"], row["reason"]) for row in facts["roles"])]
    for index, (predicate, term, reason) in enumerate(classifications, start=1):
        value = URIRef(term)
        record = BNode(f"{notation}-classification-{index:02d}")
        graph.add((subject, predicate, value))
        graph.add((subject, ds.hasClassification, record))
        graph.add((record, ds.classificationValue, value))
        graph.add((record, ds.classificationReason, english(reason)))
    for index, part in enumerate(facts["components"], start=1):
        record = BNode(f"{notation}-component-{index:02d}")
        graph.add((subject, ds.hasComponent, record))
        graph.add((record, ds.componentRole, ds[f"component-role/{part['role']}"]))
        if "measure" in part:
            component = URIRef(part["measure"])
            if (component, RDF.type, ds.MeasureDefinition) not in kpi or (component, OWL.deprecated, None) in kpi:
                raise ValueError(f"The approved component measure is absent or deprecated: {component}.")
            graph.add((record, ds.componentMeasure, component))
            graph.add((subject, ds.hasComponentMeasure, component))
        else:
            graph.add((record, ds.componentLabel, Literal(part["label"])))

    for pair in facts.get("distinctions", []):
        other = URIRef(pair["measure"])
        if (other, RDF.type, ds.MeasureDefinition) not in kpi:
            raise ValueError(f"The measure named in the approved distinction is absent: {other}.")
        graph.add((subject, ds.notToBeConfusedWith, other))
        graph.add((subject, SKOS.scopeNote, english(pair["newNote"])))
        graph.add((other, SKOS.scopeNote, english(pair["existingNote"])))

    population = BNode(f"{notation}-population")
    graph.add((subject, ds.measurePopulation, population))
    graph.add((population, DCTERMS.source, URIRef(facts["populationSource"])))
    for boundary in ("includes", "excludes"):
        if facts[boundary]:
            graph.add((population, ds[boundary], english(facts[boundary])))
    return graph


def apply(path, ds, graphs, identifiers, *, decision_register, rehearsal):
    records = json.loads(path.read_bytes())
    if not isinstance(records, list):
        raise ValueError("The measure additions must be an ordered JSON list.")
    if not records:
        return []
    known = set(re.findall(r"^\| (DSBP-DEC-[0-9]{4,}) \|", decision_register.read_text(encoding="utf-8"), re.M))
    applied, keys, notations = set(), set(identifiers), set(identifiers.values())
    for row in records:
        if not isinstance(row, dict) or set(row) != {"proposal", "approval", "decision", "key", "notation", "measure"}:
            raise ValueError("An approved measure record needs proposal and approval digests, a decision, key, ID and facts.")
        if any(not isinstance(row[name], str) or not re.fullmatch("[0-9a-f]{64}", row[name])
               for name in ("proposal", "approval")) or row["proposal"] in applied:
            raise ValueError("An approved measure needs valid digests and a unique proposal.")
        decision = row["decision"]
        if not isinstance(decision, str) or (decision not in known and
                not (rehearsal and re.fullmatch("TRAINING-[0-9]+", decision))):
            raise ValueError("A measure addition needs a registered project decision or a training decision in rehearsal.")
        key, notation = row["key"], row["notation"]
        if not isinstance(key, str) or not re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", key) or key in keys:
            raise ValueError("An approved measure needs a unique source key.")
        if not isinstance(notation, str) or not re.fullmatch("DSBP-M-[0-9]{6}", notation) or notation in notations:
            raise ValueError("An approved measure needs a unique measure notation.")
        applied.add(row["proposal"])
        keys.add(key)
        notations.add(notation)
        graphs["kpi"] += addition(row["measure"], notation, ds, graphs)
    return records


def link_rows(records):
    return [
        {"notation": row["notation"], "measure_key": row["key"], "link": link, "process": process.rsplit("/", 1)[-1],
         "match": "exact", "reason": f"Signed intake and approved measure addition ({row['decision']}).", "waits_for": ""}
        for row in records for link, processes in (
            ("isMeasureOf", [row["measure"]["measuredProcess"]]),
            ("informsProcess", row["measure"]["informedProcesses"]),
        ) for process in processes
    ]
