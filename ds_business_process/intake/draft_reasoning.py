"""Check that a module draft is consistent and preserves reference entailments."""

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS, XSD

STANDARD = tuple(map(str, (RDF, RDFS, OWL, XSD, SKOS, DCTERMS, SH)))
PROPERTY_TYPES = {
    RDF.Property, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.SymmetricProperty,
    OWL.FunctionalProperty, OWL.InverseFunctionalProperty, OWL.TransitiveProperty,
}


def closure(graph):
    from owlrl import DeductiveClosure, OWLRL_Semantics

    result = Graph() + graph
    DeductiveClosure(OWLRL_Semantics, axiomatic_triples=False, datatype_axioms=False).expand(result)
    return result


def reference_properties(graph, own_namespaces):
    properties = {term for kind in PROPERTY_TYPES for term in graph.subjects(RDF.type, kind)}
    properties.update(term for subject, value in graph.subject_objects(OWL.inverseOf) for term in (subject, value))
    return {term for term in properties if isinstance(term, URIRef)
            and not str(term).startswith((*STANDARD, *own_namespaces))}


def check_reasoning(dependencies, model, examples, own_namespaces):
    """Compare OWL 2 RL entailments with and without the new module and its local examples."""
    from owlrl.Namespaces import ERRNS

    before = closure(dependencies)
    baseline_errors = sorted({str(error) for error in before.objects(None, ERRNS.error)})
    if baseline_errors:
        raise ValueError("OWL RL found a contradiction in the selected dependencies:\n" + "\n".join(baseline_errors[:5]))
    after = closure(dependencies + model + examples)
    errors = sorted({str(error) for error in after.objects(None, ERRNS.error)})
    if errors:
        raise ValueError("OWL RL found a contradiction with the draft:\n" + "\n".join(errors[:5]))
    asserted = set(model) | set(examples)
    released_properties = reference_properties(before, own_namespaces)
    differences = []
    for subject, predicate, value in after - before:
        if not isinstance(subject, URIRef) or str(subject).startswith((*STANDARD, *own_namespaces)):
            continue
        # Existing inverse or symmetric rules can point back to a new term without changing the reference.
        inferred = (subject, predicate, value) not in asserted
        back_link = predicate in released_properties and isinstance(value, URIRef) and str(value).startswith(own_namespaces)
        reflexive_identity = predicate == OWL.sameAs and subject == value
        if not (inferred and (back_link or reflexive_identity)):
            differences.append(f"{subject.n3()} {predicate.n3()} {value.n3()}")
    if differences:
        raise ValueError("OWL RL found new statements about existing terms:\n" + "\n".join(sorted(differences)[:5]))
