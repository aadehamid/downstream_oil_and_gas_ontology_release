"""Apply the approved Core definitions for process safety and spill response."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B206-international-air-water-waste/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
PROCESS = PREVIOUS["PROCESS"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
SAFETY = "DSBP-P-000716"
SPILLS = "DSBP-P-000731"
REPORTING = "DSBP-P-000715"
API_CLAUSE = (
    "; and track process safety performance with leading and lagging indicators, "
    "such as those of API RP 754 for the refining and petrochemical industries."
)
DEFINITIONS = {
    SAFETY: (
        "Identify and evaluate major hazards involving dangerous substances. Control those hazards to prevent major "
        "accidents and limit their consequences for people and the environment. Track process safety performance "
        "with leading and lagging indicators, such as API RP 754 where applicable.",
        "DSBP-DEC-0342",
    ),
    SPILLS: (
        "Prevent and detect releases from the facilities and equipment in scope. Respond to releases, give the "
        "immediate notices required by applicable rules and prepare the required response plans.",
        "DSBP-DEC-0343",
    ),
}
CITATIONS = {
    SAFETY: ("hse-comah-major-accidents",),
    SPILLS: ("uk-comah-regulation-26", "england-pollution-prevention-businesses"),
    REPORTING: ("hse-riddor-reportable-incidents",),
}


def apply_safety_and_spills(graph):
    records = SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv")
    if records.keys() != {key for keys in CITATIONS.values() for key in keys}:
        raise ValueError("The bibliography must match the four approved sources.")
    sources = {key: SOURCE_TOOLS["ADD_SOURCE"](graph, row) for key, row in records.items()}
    for identifier, keys in CITATIONS.items():
        for key in keys:
            graph.add((PROCESS[identifier], DCTERMS.source, sources[key]))

    for identifier, (definition, decision) in DEFINITIONS.items():
        term = PROCESS[identifier]
        prior = graph.value(term, SKOS.definition, any=False)
        if not isinstance(prior, Literal) or prior.language != "en":
            raise ValueError(f"Expected one existing English definition for {identifier}.")
        jurisdiction_scope = str(prior)
        if identifier == SAFETY:
            if not jurisdiction_scope.endswith(API_CLAUSE):
                raise ValueError("Expected the existing API RP 754 clause in the process safety definition.")
            jurisdiction_scope = jurisdiction_scope.removesuffix(API_CLAUSE) + "."
        graph.set((term, SKOS.definition, Literal(definition, lang="en")))
        graph.add((term, SKOS.scopeNote, Literal(f"United States application. {jurisdiction_scope}", lang="en")))
        graph.add((term, SKOS.changeNote, Literal(f"Definition generalized by B207 under {decision}.", lang="en")))

    graph.add((PROCESS[REPORTING], SKOS.changeNote, Literal(
        "B207 records the UK RIDDOR filing evidence under DSBP-DEC-0344.", lang="en",
    )))
    return set(map(str, sources.values()))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_safety_and_spills(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
