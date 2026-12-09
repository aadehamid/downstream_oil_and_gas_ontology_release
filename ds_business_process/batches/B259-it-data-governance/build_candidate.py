"""Apply the approved referral for enterprise data governance."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B258-petrochemical-feedstock-sourcing/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
READ_SOURCES = runpy.run_path(str(HERE.parent / "B48-refining-depth/build_candidate.py"))["read_sources"]
ADD_SOURCE = runpy.run_path(str(HERE.parent / "B46-transport-lanes/build_candidate.py"))["add_source"]
IDENTIFIER = "DSBP-P-000708"
IT = PREVIOUS["PROCESS"][IDENTIFIER]
ECOPETROL = URIRef(
    "https://www.ecopetrol.com.co/wps/wcm/connect/009c7258-47bd-4e0a-b0d0-db3b7ccfa333/"
    "Gu%C3%ADa_de_Gobernanza_para_el_Uso_de_Anal%C3%ADtica_e_Inteligencia_Artificial+(2).pdf"
    "?MOD=AJPERES&CVID=q4nL-zi"
)
BEFORE = Literal(
    "Includes IT strategy, applications, data, infrastructure and the management of cybersecurity risk. "
    "Defining and improving business processes is Business Process Excellence; this area supplies the technology they use. "
    "Enterprise Risk Management establishes the enterprise framework and assesses enterprise exposure. "
    "Information Technology retains responsibility for managing cybersecurity risk within its assigned scope.",
    lang="en",
)


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    if set(graph.objects(IT, SKOS.scopeNote)) != {BEFORE}:
        raise ValueError("The previous Information Technology scope has changed.")
    if (ECOPETROL, RDF.type, DCTERMS.BibliographicResource) not in graph:
        raise ValueError("The existing Ecopetrol bibliography is missing.")

    records = READ_SOURCES(HERE / "sources.csv")
    urls = {record["url"] for record in records.values()}
    if len(urls) != 2 or urls & approved or graph.all_nodes() & {URIRef(url) for url in urls}:
        raise ValueError("Expected two new data governance references.")
    for record in records.values():
        graph.add((IT, DCTERMS.source, ADD_SOURCE(graph, record)))
    graph.add((IT, DCTERMS.source, ECOPETROL))

    handoff = (HERE / "handoff.txt").read_text(encoding="utf-8").strip()
    graph.set((IT, SKOS.scopeNote, Literal(f"{BEFORE} {handoff}", lang="en")))
    graph.add((IT, SKOS.changeNote, Literal("B259 records data governance handoffs under DSBP-DEC-0398.", lang="en")))
    return graph, rows, approved | urls | {IDENTIFIER}, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
