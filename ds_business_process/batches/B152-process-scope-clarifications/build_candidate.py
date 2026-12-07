"""Apply the approved lubricants and process improvement scopes."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
PRECEDING = runpy.run_path(str(HERE.parent / "B151-enterprise-risk/build_candidate.py"))
SHARED = PRECEDING["SHARED"]
LUBRICANTS = "DSBP-P-000712"
IMPROVEMENT = "DSBP-P-000894"
TRANSITIONS = {
    LUBRICANTS: {
        SKOS.definition: (
            (
                'Make base oils, and the finished lubricating oils, waxes, white oils, solvents and other specialty '
                'products made from refinery streams, and blend, package, sell and deliver them, so that customers '
                'receive products to their specification.'
            ),
            (
                'Manufacture lubricant-grade base oils, finished lubricants and related specialty products. Market '
                'and distribute lubricants and specialties made internally or sourced.'
            ),
        ),
        SKOS.scopeNote: (
            (
                'Includes base oil and finished lubricant manufacture, blending and packaging, specialty products '
                'such as waxes, white oils and solvents, and their marketing and delivery. Fuels made in the same '
                'refinery belong to Refining. A company without this business leaves this process empty.'
            ),
            (
                'Includes making base oils and making finished lubricants with internally produced or purchased base '
                'oils. Package products where applicable, and supply them in containers or in bulk. Includes related '
                'specialties such as waxes, white oils and solvents. Use Refining for fuels and shared refinery '
                'operations. Use Conduct Product and Service Development for new formulation trials, License Engine '
                'Oils to Industry Marks for engine oil licensing, and Dispatch Products from Production Sites for '
                'verified departure.'
            ),
        ),
    },
    IMPROVEMENT: {
        SKOS.scopeNote: (
            (
                'Analyze performance, gaps and cross-process interactions. Agree improvements with process owners, '
                'coordinate their work and verify the effect against the agreed objectives. Process owners and '
                'delivery teams implement the changes. Coordinate with the teams responsible for financial audit, '
                'operating controls, process safety management of change, IT delivery and domain-specific '
                'improvements. Those teams retain their approval, execution and assurance responsibilities.'
            ),
            (
                'Analyze performance, gaps and cross-process interactions. Agree improvements with process owners, '
                'coordinate their work and verify the effect against the agreed objectives. Process owners and '
                'delivery teams implement the changes. Coordinate with the owning processes and authorities for '
                'financial audit, operating controls, process safety management of change, IT delivery and '
                'domain-specific improvements. The responsible authorities retain approval, execution and assurance '
                'duties.'
            ),
        ),
    },
}
LUBRICANTS_SOURCES = (
    URIRef("https://richmond.chevron.com/-/media/richmond/news/documents/richmond-today/Richmond-Today-06-2019.pdf"),
    URIRef("https://corporate.exxonmobil.com/locations/netherlands/our-operations"),
    URIRef("https://www.fuchs.com/fileadmin/Home/Hauptversammlung/HV_2025/Englisch/FPL_GB24_englisch_final_interaktiv_geschuetzt.pdf"),
    URIRef("https://www.sec.gov/Archives/edgar/data/2026793/000119312524229454/d824889df1a.htm"),
    URIRef("https://www.shell.com/business-customers/marine/news-and-media-releases/news-and-media-2016/shell-indonesia-lubes-plant-producing-marine-lubricants.html"),
)


def apply_scopes(graph, approved):
    for notation, changes in TRANSITIONS.items():
        process = SHARED["PROCESS"][notation]
        if notation not in approved:
            raise ValueError(f"Expected the approved process {notation}.")
        for predicate, (before, _) in changes.items():
            if set(graph.objects(process, predicate)) != {Literal(before, lang="en")}:
                raise ValueError(f"Unexpected preceding {predicate} for {notation}.")
    for source in LUBRICANTS_SOURCES:
        if (source, RDF.type, DCTERMS.BibliographicResource) not in graph:
            raise ValueError(f"Expected the existing bibliographic record for {source}.")

    for notation, changes in TRANSITIONS.items():
        process = SHARED["PROCESS"][notation]
        for predicate, (_, after) in changes.items():
            graph.set((process, predicate, Literal(after, lang="en")))
        decision = "DSBP-DEC-0268" if notation == LUBRICANTS else "DSBP-DEC-0269"
        graph.add((process, SKOS.changeNote, Literal(f"{decision} clarifies the scope.", lang="en")))
    for source in LUBRICANTS_SOURCES:
        graph.add((SHARED["PROCESS"][LUBRICANTS], DCTERMS.source, source))


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PRECEDING["build"]()
    apply_scopes(graph, approved)
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    previous = runpy.run_path(str(SHARED["PREVIOUS"]))
    writer = runpy.run_path(str(previous["MARKET"]))["tools"]()._previous_batch()
    parser = argparse.ArgumentParser(description=__doc__)
    writer.output_arguments(parser)
    writer.write_outputs(build(), parser.parse_args(), canonical_end=True)
