"""Batch B20: the module's terms move to the new namespace, applied on top of batch B19 by script (DSBP-DEC-0091).

The owner approved, on the decision card of 2026-12-01 (option "Yes, move them"), moving the 1,019 items still under
the predecessor's namespace `https://w3id.org/mpc/` to the placeholder `https://w3id.org/ds-bp/` (DSBP-DEC-0003), each
with a neutral ID and a row in a migration map, in batches, one kind at a time. This batch moves the first kinds: the
module's 104 terms, which are every subject with an rdf:type under the old module namespace
`https://w3id.org/mpc/ontology/modules/core/`: its 42 properties and classes, its 11 code lists (concept schemes) and
their 51 values.

Each term keeps its local path and moves to `https://w3id.org/ds-bp/ontology/` (`holdStatus`, `HoldStatus`,
`hold-status/no-hold`), the rule V3 and V7 already read as the same term. Those names say nothing about a place in the
hierarchy or about the predecessor's company, which is what a neutral ID must not say; the opaque form DSBP-P-000123
was minted for processes because their old codes gave their place. Every use of a term's IRI, as subject, predicate or
object, moves with it, and nothing else changes: no literal, no process, no other IRI. `migration/core-term-map.csv`
gets one row for each term: its old IRI, its new one, the status `retained` and a note naming its kind.

Left for their own batches: the 639 canonical facts, the 256 source records and the 17 scoped sequences, which stay
under the old namespace and now point at the moved terms (note of 2026-12-01: batch B21, DSBP-DEC-0092, moves the
source records, and batch B22, DSBP-DEC-0093, excludes the facts and the sequences on their evidence); the ontology's own IRI and its version IRIs, which the
release settles; and a notation for the 46 code-list values that have none.

It writes the working core, the migration map, the approved list and the term map, and the tests fail when a committed
file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import RDF, URIRef
from rdflib.namespace import OWL, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0091"


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B19 = _load("b19_build_candidate", "B19-core-title")
MAP_COLUMNS = B19.MAP_COLUMNS

# The kind each term's note names, by the first of its types found here.
KINDS = [(OWL.ObjectProperty, "object property"), (OWL.DatatypeProperty, "datatype property"),
         (OWL.AnnotationProperty, "annotation property"), (OWL.Class, "class"),
         (SKOS.ConceptScheme, "code list"), (SKOS.Concept, "code-list value")]


def kind(g: rdflib.Graph, term: URIRef) -> str:
    types = set(g.objects(term, RDF.type))
    for t, name in KINDS:
        if t in types:
            return name
    raise ValueError(f"{term}: no known kind among {sorted(map(str, types))}")


def move(g: rdflib.Graph) -> list[dict]:
    """Moves every module term, in place, in every position, and returns the term map's rows. Refuses a term whose
    new IRI is already in use."""
    terms = sorted(d.module_terms(g), key=str)
    new = {t: URIRef(d.moved_iri(str(t))) for t in terms}
    used = {x for triple in g for x in triple}
    clash = sorted(str(n) for n in new.values() if n in used)
    if clash:
        raise ValueError(f"the new IRIs {clash} are already in use")
    rows = [{"baseline_iri": str(t), "new_iri": str(new[t]), "status": "retained",
             "note": f"{kind(g, t)}; moved to the new namespace with its local path ({DECISION})"} for t in terms]
    for s, p, o in list(g):
        if s in new or p in new or o in new:
            g.remove((s, p, o))
            g.add((new.get(s, s), new.get(p, p), new.get(o, o)))
    return rows


def build() -> tuple[rdflib.Graph, list[dict], set[str], list[dict]]:
    """B19's core with the terms moved, and the new namespace written with the `dsbp:` prefix the records use
    (`dsbp:accessDate`, DSBP-DEC-0053) rather than a prefix the serializer makes up."""
    g, rows, approved = B19.build()
    term_rows = move(g)
    g.bind("dsbp", d.DSBP, override=True, replace=True)
    return g, rows, approved, term_rows


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    ap.add_argument("--term-map-out", type=Path, required=True, help="where to write the module terms' map (CSV)")
    a = ap.parse_args()
    g, rows, approved, term_rows = build()
    g.serialize(a.out, format="turtle")
    for path, data in ((a.map_out, rows), (a.term_map_out, term_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
