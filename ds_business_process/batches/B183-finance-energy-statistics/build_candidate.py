"""Apply the reviewed Finance reporting scope to the Core chain."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B182-safety-reporting-boundaries/build_candidate.py"))
PROCESS = PREVIOUS["PROCESS"]
FINANCE = PROCESS["DSBP-P-000679"]
REPORTING = PROCESS["DSBP-P-000774"]
DECISION = "DSBP-DEC-0315"
FORM_SOURCES = {URIRef(f"https://www.eia.gov/survey/form/eia_{form}/instructions.pdf")
                for form in (810, 812, 815, 819)}
OLD_CLAUSE = "and file the statistical reports on its refinery operations that energy agencies require."
NEW_CLAUSE = "and file the energy statistics reports that energy agencies require of the applicable operators."
OLD_INPUTS = "the figures that Perform Production Accounting and Inventory Management supply"
NEW_INPUTS = "the figures that Perform Production Accounting, Inventory Management and the applicable operators supply"


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if set(graph.objects(REPORTING, SKOS.broader)) != {FINANCE}:
        raise ValueError("Expected File Energy Statistics Reports under Finance.")
    definition = graph.value(FINANCE, SKOS.definition, any=False)
    if str(definition).count(OLD_CLAUSE) != 1:
        raise ValueError("Expected the preceding refinery reporting clause.")
    finance_scope, = (note for note in graph.objects(FINANCE, SKOS.scopeNote) if OLD_INPUTS in note)
    graph.set((FINANCE, SKOS.definition, Literal(str(definition).replace(OLD_CLAUSE, NEW_CLAUSE), lang="en")))
    graph.remove((FINANCE, SKOS.scopeNote, finance_scope))
    graph.add((FINANCE, SKOS.scopeNote, Literal(str(finance_scope).replace(OLD_INPUTS, NEW_INPUTS), lang="en")))
    graph.set((REPORTING, SKOS.definition, Literal((HERE / "definition.txt").read_text().strip(), lang="en")))
    graph.set((REPORTING, SKOS.scopeNote, Literal((HERE / "scope.txt").read_text().strip(), lang="en")))
    tools = PREVIOUS["PREVIOUS"]["PREVIOUS"]["PREVIOUS"]["SOURCE_TOOLS"]
    for record in tools["READ_SOURCES"](HERE / "sources.csv").values():
        # The batch list also holds peer research that the approved definition does not cite.
        if URIRef(record["url"]) in FORM_SOURCES:
            tools["ADD_SOURCE"](graph, record)
    for process in (FINANCE, REPORTING):
        for source in FORM_SOURCES:
            graph.add((process, DCTERMS.source, source))
        graph.add((process, SKOS.changeNote, Literal(f"B183 updates energy statistics reporting under {DECISION}.", lang="en")))
    for row in rows:
        if row["new_iri"] in {str(FINANCE), str(REPORTING)}:
            row["note"] += f"; widened the energy statistics reporting scope ({DECISION})"
    return graph, rows, approved | set(map(str, FORM_SOURCES)), terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
