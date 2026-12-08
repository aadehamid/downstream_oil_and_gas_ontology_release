"""Apply the approved internal marketing strategy and communications handoff."""

import argparse
from pathlib import Path
import runpy

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PREVIOUS = runpy.run_path(str(HERE.parent / "B175-product-development-parent/build_candidate.py"))
DRAFT = runpy.run_path(str(HERE.parent / "B158-internal-marketing-definition/build_proposal.py"))
PROCESS = PREVIOUS["PROCESS"]
STRATEGY = DRAFT["PROCESS"]
DELIVERY = PROCESS["DSBP-P-000539"]
DS = DRAFT["DS"]
DECISION = "DSBP-DEC-0306"

DEFINITION = Literal(
    "Set objectives, employee audiences and key messages for internal communications that support "
    "the organization’s brand priorities.", lang="en",
)
SCOPE = Literal(
    "Use this activity where employee communications need brand direction. Set audience, message and tone "
    "direction, and select channels for the intended employee audience where needed. Marketing Communications "
    "Planning plans individual campaigns. Implement Internal Communications prepares and coordinates communications "
    "under the assigned release authority. External, media, public, investor and government communications and "
    "HR communications follow their assigned processes.",
    lang="en",
)
PRIOR_OPENING = "Covers internal marketing communications preparation and release per the approved internal strategy (DSBP-P-000484):"
CONTROLS = "Release coordination confirms"
DELIVERY_OPENING = (
    "Use the approved communications plan (DSBP-P-000536) and apply the internal marketing communications "
    "strategy (DSBP-P-000484) where it applies. Coordinate the production of internal campaign materials for "
    "product launches, program awareness, sales enablement and employee brand engagement. Confirm approval "
    "readiness and brand use (DSBP-P-000537), coordinate channels with their owners, and hand released materials "
    "to delivery."
)
PRIOR_IN_SCOPE = "per the approved strategy"
IN_SCOPE = "under the approved communications plan and applicable brand direction"
PRIOR_INPUT = Literal("Internal strategy (DSBP-P-000484)", lang="en")
PLAN_INPUT = Literal("Approved communications plan (DSBP-P-000536)", lang="en")
STRATEGY_INPUT = Literal("Internal marketing communications strategy, where applicable (DSBP-P-000484)", lang="en")


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    source, = (record for record in DRAFT["read_sources"]() if record["key"] == "internal-comms-govs011")
    address = URIRef(source["url"])
    DRAFT["check_held"](graph, rows, [address])
    strategy_note = graph.value(STRATEGY, SKOS.scopeNote, any=False)
    if not isinstance(strategy_note, Literal) or not str(strategy_note).startswith("Covers setting the strategy"):
        raise ValueError("Expected the preceding internal strategy scope.")

    delivery_note, = (note for note in graph.objects(DELIVERY, SKOS.scopeNote) if str(note).startswith(PRIOR_OPENING))
    _, controls, tail = str(delivery_note).partition(CONTROLS)
    if not controls or tail.count(PRIOR_IN_SCOPE) != 1 or (DELIVERY, DS.keyInputFlow, PRIOR_INPUT) not in graph:
        raise ValueError("Expected the preceding internal communications handoff and controls.")

    graph.set((STRATEGY, SKOS.definition, DEFINITION))
    graph.set((STRATEGY, SKOS.scopeNote, SCOPE))
    graph.set((STRATEGY, DRAFT["APQC_DECISION"], DRAFT["REVIEW_LINK"]))
    graph.add((STRATEGY, SKOS.editorialNote, Literal(
        "APQC element 16852 remains a genuine comparative anchor under DSBP-DEC-0306. GovS 011 supports "
        "the revised wording, and the predecessor preserves the earlier adoption.", lang="en",
    )))
    graph.add((STRATEGY, DCTERMS.source, PREVIOUS["PREVIOUS"]["SOURCE_TOOLS"]["ADD_SOURCE"](graph, source)))
    graph.add((address, DCTERMS.description, Literal(
        "Supports general communication planning and brand purpose in government. Sector applicability is "
        "illustrated separately by a single fuel retailer’s branded service campaign.", lang="en",
    )))
    graph.remove((DELIVERY, SKOS.scopeNote, delivery_note))
    graph.add((DELIVERY, SKOS.scopeNote, Literal(
        f"{DELIVERY_OPENING} {controls}{tail.replace(PRIOR_IN_SCOPE, IN_SCOPE, 1)}", lang=delivery_note.language,
    )))
    graph.remove((DELIVERY, DS.keyInputFlow, PRIOR_INPUT))
    for value in (PLAN_INPUT, STRATEGY_INPUT):
        graph.add((DELIVERY, DS.keyInputFlow, value))
    for term in (STRATEGY, DELIVERY):
        graph.add((term, SKOS.changeNote, Literal(f"B176 clarifies internal marketing under {DECISION}.", lang="en")))
        match, = (row for row in rows if row["new_iri"] == str(term))
        match["note"] += f"; clarified internal marketing strategy and handoff ({DECISION})"

    return graph, rows, approved | {str(address)}, terms, sources, facts, removals, table


if __name__ == "__main__":
    writer = runpy.run_path(str(HERE.parent / "B42-logistics-operations/build_candidate.py"))
    parser = argparse.ArgumentParser(description=__doc__)
    writer["output_arguments"](parser)
    writer["write_outputs"](build(), parser.parse_args(), canonical_end=True)
