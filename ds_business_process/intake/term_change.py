"""Build the file-only RDF change proposed by a checked measure term request."""

from rdflib import Literal, URIRef
from rdflib.namespace import RDF, SKOS

from ds_business_process.intake import build_picklists, rules
from ds_business_process.intake.build_picklists import DS


def build(source, cat, selection, intake):
    """Describe the precise statements to remove and add in the selected KPI package."""
    if intake.form != "term-change":
        raise ValueError("A measure term change plan requires a term-change form.")
    answers = intake.answers
    measure = URIRef(rules.values(answers, "T1")[0])
    package = next(row for row in selection["inputs"] if row["module"] == "kpi")
    graph = build_picklists.read_graph(source, package)
    if (measure, RDF.type, DS.MeasureDefinition) not in graph:
        raise ValueError("The requested measure is absent from the selected KPI graph.")
    changes = []

    for key, predicate in (("T2", SKOS.prefLabel), ("T3", SKOS.definition)):
        requested = rules.values(answers, key)
        if requested:
            previous = list(graph.objects(measure, predicate))
            if len(previous) != 1 or not isinstance(previous[0], Literal) or previous[0].language != "en":
                raise ValueError(f"{key} needs one English literal in the selected KPI graph.")
            changes.append(delta(predicate, previous, [Literal(requested[0], lang="en")]))

    for predicate, add, remove, make_term, read_values in (
        (SKOS.altLabel, "T4", "T5", english, rules.values),
        (DS.informsProcess, "T6", "T7", URIRef, rules.real_values),
    ):
        added = {make_term(value) for value in read_values(answers, add)}
        removed = {make_term(value) for value in read_values(answers, remove)}
        if added or removed:
            previous = set(graph.objects(measure, predicate))
            if added & previous or not removed <= previous:
                raise ValueError(f"{add} and {remove} do not match the selected KPI graph.")
            changes.append(delta(predicate, removed, added))

    if not changes:
        raise ValueError("The request produces no change to the selected KPI graph.")
    route = "patch"
    if rules.values(answers, "T8")[0] in {"no", "not-sure"}:
        route = "major"
    elif any(item["add"] and item["predicate"] in {str(SKOS.altLabel), str(DS.informsProcess)} for item in changes):
        route = "minor"
    return {
        "kind": "measure-term-change",
        "route": route,
        "module": "kpi",
        "moduleGraphSha256": package["sha256"],
        "subject": str(measure),
        "changes": changes,
        "signOffStatements": {signer["id"]: cat.meaning(signer, intake.form)
                              for signer in cat.signers(intake.form) if signer["id"] in intake.sign_offs},
    }


def english(value):
    return Literal(value, lang="en")


def delta(predicate, removed, added):
    return {"predicate": str(predicate), "remove": sorted(term.n3() for term in removed),
            "add": sorted(term.n3() for term in added)}
