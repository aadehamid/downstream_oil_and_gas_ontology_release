"""Batch B21: the source records move to the new namespace, applied on top of batch B20 by script (DSBP-DEC-0092).

The owner approved, on the decision card of 2026-12-01 (option "Yes, move them"), moving the items still under the
predecessor's namespace `https://w3id.org/mpc/` to the placeholder `https://w3id.org/ds-bp/` (DSBP-DEC-0003), each with
a neutral ID and a row in a migration map, in batches, one kind at a time. Batch B20 moved the module's terms; this
batch moves the second kind: the 256 source records still under the old source namespace
`https://w3id.org/mpc/ontology/source/`, every subject there typed dcterms:BibliographicResource.

Each is checked against the evidence rules before it moves. None is internal: they are APQC's framework, its 251
elements and 1.2's unversioned record of it, which the reference keeps as a crosswalk only (DSBP-DEC-0005); two public
works batch B6 could not find a public copy of (CCRO's risk standards and FASB's credit-loss update), which keep their
flag in the source register; and the EIA glossary, which nothing cites, since the core cites EIA's glossary at its web
address. So every one is kept, and none is re-pointed to a web address: B6 re-pointed every source it found one for.

Each record keeps its local path and moves to `https://w3id.org/ds-bp/ontology/source/` (`src-ccro-002a`,
`apqc-pcf-7.2.2/element/10003`), the rule batch B20 used, and for the two with no public copy the key the source
register gives them.
Those paths say nothing about a place in a hierarchy or about the predecessor's company. Every use of a record's IRI,
as subject or object, moves with it, and nothing else changes: no literal, no process, no other IRI.

`migration/core-source-map.csv` gets one row for each source record the baseline names under the old source namespace,
so the map accounts for all 302: the 256 this batch moves (status `retained`), the 45 batch B6 re-pointed to their web
addresses (status `modified`, since B6 rewrote their records from the page it read, DSBP-DEC-0054), and the private
workbook B6 removed (status `excluded`, DSBP-DEC-0002).

Left for their own batches: the 639 canonical facts and the 17 scoped sequences, which stay under the old namespace
(note of 2026-12-01: batch B22, DSBP-DEC-0093, excludes them on their evidence); and the ontology's own IRI and its
version IRIs, which the release settles.

It writes the working core, the migration map, the approved list, the term map and the source map, and the tests fail
when a committed file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import URIRef
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0092"
B6_REGISTER = HERE.parent / "B6-sources" / "register.csv"
WORKBOOK = d.OLD_SOURCE + "step3c-definition-workbook"


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B20 = _load("b20_build_candidate", "B20-module-namespace")
MAP_COLUMNS = B20.MAP_COLUMNS

APQC = d.OLD_SOURCE + "apqc-pcf-7.2.2"
# Why each record is kept: its disposition under the evidence rules, by its local path.
DISPOSITIONS = {
    "apqc-pcf-7.2.2": "crosswalk only: APQC's framework for downstream petroleum, version 7.2.2 (DSBP-DEC-0005)",
    "src-apqc-pcf-001": "crosswalk only: 1.2's unversioned record of APQC's framework (DSBP-DEC-0005)",
    "src-ccro-002a": "public work with no public copy found yet (batch B6: not-found); flagged in the source register",
    "src-fasb-asc326-001": "public work with no public copy found yet (batch B6: not-found); flagged in the source "
                           "register",
    "eia-glossary": "public glossary that nothing cites; the core cites EIA's glossary at its web address (batch B6)",
}
ELEMENT = "crosswalk only: an element of APQC's framework, version 7.2.2, that a process references (DSBP-DEC-0005)"
UNREFERENCED_ELEMENT = ("crosswalk only: an element of APQC's framework, version 7.2.2, that no process references "
                        "now, since the one that did is excluded (DSBP-DEC-0005)")


def disposition(g: rdflib.Graph, record: URIRef) -> str:
    path = str(record)[len(d.OLD_SOURCE):]
    if path in DISPOSITIONS:
        return DISPOSITIONS[path]
    if (record, DCTERMS.isPartOf, URIRef(APQC)) in g:
        return ELEMENT if any(g.subjects(DCTERMS.references, record)) else UNREFERENCED_ELEMENT
    raise ValueError(f"{record}: no disposition; add one before it moves")


def move(g: rdflib.Graph) -> list[dict]:
    """Moves every source record under the old source namespace, in place, in every position, and returns their map
    rows. Refuses a record with no disposition, and a record whose new IRI is already in use."""
    records = sorted(d.source_records(g), key=str)
    new = {r: URIRef(d.moved_source_iri(str(r))) for r in records}
    used = {x for triple in g for x in triple}
    clash = sorted(str(n) for n in new.values() if n in used)
    if clash:
        raise ValueError(f"the new IRIs {clash} are already in use")
    rows = [{"baseline_iri": str(r), "new_iri": str(new[r]), "status": "retained",
             "note": f"{disposition(g, r)}; moved to the new namespace with its local path ({DECISION})"}
            for r in records]
    for s, p, o in list(g):
        if s in new or o in new:
            g.remove((s, p, o))
            g.add((new.get(s, s), p, new.get(o, o)))
    return rows


def history_rows(path: Path = B6_REGISTER) -> list[dict]:
    """The rows for the source records batch B6 already handled: each one it re-pointed to its web address, and the
    private workbook it removed. Its not-found records stayed under the old namespace and move here."""
    with path.open(encoding="utf-8") as fh:
        register = list(csv.DictReader(fh))
    rows = [{"baseline_iri": d.OLD_SOURCE + r["id"], "new_iri": r["url"], "status": "modified",
             "note": f"re-pointed to its web address by batch B6 (DSBP-DEC-0054), disposition {r['disposition']}"}
            for r in register if r["disposition"] != "not-found"]
    rows.append({"baseline_iri": WORKBOOK, "new_iri": "", "status": "excluded",
                 "note": "the predecessor's private definition workbook, never public evidence; batch B6 removed it "
                         "with every citation of it (DSBP-DEC-0054, DSBP-DEC-0002)"})
    return rows


def build() -> tuple[rdflib.Graph, list[dict], set[str], list[dict], list[dict]]:
    """B20's core with the source records moved, and the source map for all 302 of the baseline's records."""
    g, rows, approved, term_rows = B20.build()
    source_rows = sorted(history_rows() + move(g), key=lambda r: r["baseline_iri"])
    return g, rows, approved, term_rows, source_rows


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    ap.add_argument("--term-map-out", type=Path, required=True, help="where to write the module terms' map (CSV)")
    ap.add_argument("--source-map-out", type=Path, required=True, help="where to write the source records' map (CSV)")
    a = ap.parse_args()
    g, rows, approved, term_rows, source_rows = build()
    g.serialize(a.out, format="turtle")
    for path, data in ((a.map_out, rows), (a.term_map_out, term_rows), (a.source_map_out, source_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
