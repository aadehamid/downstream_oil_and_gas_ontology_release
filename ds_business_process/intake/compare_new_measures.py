"""Recover measure additions from two built KPI Turtle graphs."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import re

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic, to_canonical_graph
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.intake import build_picklists
from ds_business_process.intake.build_picklists import DS


MEASURE_PROPERTIES = {
    RDF.type, SKOS.inScheme, SKOS.topConceptOf, SKOS.prefLabel, SKOS.altLabel, SKOS.definition, SKOS.notation,
    SKOS.scopeNote, DCTERMS.source, DS.unitOfMeasure, DS.grain, DS.constructionKind, DS.additivity, DS.isMeasureOf,
    DS.informsProcess, DS.directionOfBetter, DS.measureNature, DS.measureRole, DS.hasComponentMeasure, DS.notToBeConfusedWith,
}
RECORD_PROPERTIES = {
    DS.hasClassification: {DS.classificationValue, DS.classificationReason},
    DS.hasComponent: {DS.componentRole, DS.componentMeasure, DS.componentLabel},
    DS.measurePopulation: {DCTERMS.source, DS.includes, DS.excludes},
}


def statements(graph, subject):
    prefix = str(subject).rsplit("/", 1)[-1]
    triples = (tuple(BNode(f"{prefix}-{term}") if isinstance(term, BNode) else term for term in triple)
               for triple in to_canonical_graph(graph))
    return {"subject": str(subject), "statements": sorted(" ".join(term.n3() for term in triple) + " ."
                                                          for triple in triples)}


def recover(before, after):
    """Return only additions that reconstruct the after graph without other edits."""
    existing = set(before.subjects(RDF.type, DS.MeasureDefinition))
    added = set(after.subjects(RDF.type, DS.MeasureDefinition)) - existing
    if not added:
        raise ValueError("The KPI graphs do not contain an added measure.")
    recovered = []
    noted_neighbors = set()
    replay = Graph()
    for measure in sorted(added, key=str):
        notation = str(measure).removeprefix(f"{DS}measure/")
        if (not isinstance(measure, URIRef) or not re.fullmatch(r"DSBP-M-[0-9]{6}", notation)
                or (measure, None, None) in before or (None, None, measure) in before):
            raise ValueError(f"The added measure needs a new KPI identifier: {measure}.")
        facts = Graph()
        for predicate, value in after.predicate_objects(measure):
            if predicate in MEASURE_PROPERTIES and not isinstance(value, BNode):
                facts.add((measure, predicate, value))
            elif predicate in RECORD_PROPERTIES and isinstance(value, BNode):
                if set(after.subject_predicates(value)) != {(measure, predicate)}:
                    raise ValueError(f"A measure record must belong to one added measure: {measure}.")
                facts.add((measure, predicate, value))
                properties = set(after.predicates(value))
                if (predicate == DS.hasClassification and properties != RECORD_PROPERTIES[predicate]
                        or predicate == DS.hasComponent and (DS.componentRole not in properties or
                            len(properties.intersection({DS.componentMeasure, DS.componentLabel})) != 1)
                        or predicate == DS.measurePopulation and (DCTERMS.source not in properties or
                            not properties.intersection({DS.includes, DS.excludes}))):
                    raise ValueError(f"The added measure has an incomplete {predicate} record: {measure}.")
                for prop, obj in after.predicate_objects(value):
                    if (prop not in RECORD_PROPERTIES[predicate] or isinstance(obj, BNode)
                            or len(list(after.objects(value, prop))) != 1):
                        raise ValueError(f"Unsupported {predicate} statement for {measure}.")
                    facts.add((value, prop, obj))
            else:
                raise ValueError(f"Unsupported measure property {predicate} for {measure}.")
        requirements = {
            RDF.type: {DS.MeasureDefinition, SKOS.Concept}, SKOS.notation: {Literal(notation)},
            SKOS.inScheme: {DS.Measures}, SKOS.topConceptOf: {DS.Measures},
        }
        if (any(set(facts.objects(measure, predicate)) != values for predicate, values in requirements.items())
                or (DS.Measures, SKOS.hasTopConcept, measure) not in after):
            raise ValueError(f"The added measure does not have the expected KPI identity and scheme: {measure}.")
        single = {SKOS.prefLabel, SKOS.definition, DS.unitOfMeasure, DS.grain, DS.constructionKind,
                  DS.additivity, DS.isMeasureOf, DS.measureNature}
        present = {DCTERMS.source, DS.measureRole, DS.measurePopulation, DS.hasClassification}
        if (any(len(list(facts.objects(measure, prop))) != 1 for prop in single)
                or any((measure, prop, None) not in facts for prop in present)):
            raise ValueError(f"The added measure lacks required authored facts: {measure}.")
        facts.add((DS.Measures, SKOS.hasTopConcept, measure))
        for neighbor in facts.objects(measure, DS.notToBeConfusedWith):
            if neighbor not in existing:
                raise ValueError(f"A distinction must name a previously built measure: {neighbor}.")
            notes = set(after.objects(neighbor, SKOS.scopeNote)) - set(before.objects(neighbor, SKOS.scopeNote))
            if len(notes) > 1 or (notes and neighbor in noted_neighbors):
                raise ValueError(f"The graph pair does not identify one scope note for the distinction: {neighbor}.")
            if notes:
                note, = notes
                if not isinstance(note, Literal) or note.language != "en" or not str(note).strip():
                    raise ValueError(f"A distinction note must be nonblank English text: {neighbor}.")
                facts.add((neighbor, SKOS.scopeNote, note))
                noted_neighbors.add(neighbor)
        replay += facts
        recovered.append(statements(facts, measure))
    if not isomorphic(before + replay, after):
        raise ValueError("The KPI graph pair includes changes outside the recovered measure additions.")
    return recovered


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("before", type=Path, help="Earlier built KPI Turtle graph.")
    parser.add_argument("after", type=Path, help="Later built KPI Turtle graph from the same package basis.")
    args = parser.parse_args(argv)
    try:
        verifier = build_picklists.package_index()
        paths = (args.before, args.after)
        contents = [verifier.read_operator_file(path) for path in paths]
        graphs = [build_picklists.parse_graph(raw, path.resolve(), path.name)
                  for raw, path in zip(contents, paths, strict=True)]
        report = {"format": 1, "beforeGraphSha256": sha256(contents[0]).hexdigest(),
                  "afterGraphSha256": sha256(contents[1]).hexdigest(), "measures": recover(*graphs)}
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    return 0
