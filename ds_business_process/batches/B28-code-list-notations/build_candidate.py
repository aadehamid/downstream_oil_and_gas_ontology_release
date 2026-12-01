"""Batch B28: each code-list value's neutral ID as its one notation, applied on top of batch B27 by script
(DSBP-DEC-0100).

DSBP-DEC-0048 gives each process concept exactly one skos:notation, its neutral ID. DSBP-DEC-0091 moved the code lists
to https://w3id.org/ds-bp/ontology/ and made each value's local path under that namespace its neutral ID, such as
`hold-status/no-hold`, but gave the values no notation. So `check_taxonomy.py` fails each value that has none (B26's
`taxonomy-known.csv`, TX-1). This batch applies the two decisions together, delegated under DSBP-DEC-0040:

* A code-list value is a skos:Concept of the core that is not a process (it has no taxonomy level).
* A value with no notation gets exactly one: its local path under the namespace, as a plain literal with no language
  tag, as the processes' notations are written.
* A value that already has a notation keeps it. The 5 APQC mapping-decision values keep the codes 1.2's review used
  ("ADOPTED", "NO CANDIDATE"), which the source register already spelled.

The batch refuses a value whose IRI is not a list and a slug under the namespace, a value in no scheme or in more than
one, and a notation another value of the same scheme already holds. Nothing else in the core changes: no label,
definition, change note or IRI, and none of the maps, the approved list or the removals list.

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map and the
removals list, and its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0100"
LOCAL_PATH = re.compile(r"[a-z]+(?:-[a-z]+)*/[a-z]+(?:-[a-z]+)*")  # a list and a slug, such as hold-status/no-hold


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B27 = _load("b27_build_candidate", "B27-marketing-drop")
MAP_COLUMNS = B27.MAP_COLUMNS


def values(g: rdflib.Graph) -> list[URIRef]:
    """The core's code-list values: its concepts that are not processes, sorted by IRI."""
    procs = d.processes(g)
    return sorted((c for c in set(g.subjects(RDF.type, SKOS.Concept)) if c not in procs), key=str)


def neutral_id(value: URIRef) -> str:
    """The value's local path under the namespace (DSBP-DEC-0091). Refuses an IRI that is not a list and a slug there."""
    iri = str(value)
    path = iri[len(str(d.DSBP)):] if iri.startswith(str(d.DSBP)) else ""
    if not LOCAL_PATH.fullmatch(path):
        raise ValueError(f"{iri}: not a code-list value's local path under {d.DSBP}")
    return path


def notations(g: rdflib.Graph) -> list[dict]:
    """One row per value with no notation: the value, its scheme and the notation it gets. Refuses a value in no scheme
    or in more than one, and a notation another value of the same scheme already holds."""
    held: dict[tuple[str, str], str] = {}
    for v in values(g):
        for n in g.objects(v, SKOS.notation):
            for s in g.objects(v, SKOS.inScheme):
                held[(str(s), str(n))] = str(v)
    table = []
    for v in values(g):
        schemes = list(g.objects(v, SKOS.inScheme))
        if len(schemes) != 1:
            raise ValueError(f"{v}: in {len(schemes)} schemes; a code-list value needs exactly one")
        if (v, SKOS.notation, None) in g:
            continue
        code = neutral_id(v)
        key = (str(schemes[0]), code)
        if key in held:
            raise ValueError(f"{v}: the notation {code!r} is already held by {held[key]} in {schemes[0]}")
        held[key] = str(v)
        table.append({"value": str(v), "scheme": str(schemes[0]), "notation": code})
    return table


def apply(g: rdflib.Graph, table: list[dict]) -> rdflib.Graph:
    """The core with each row's notation added, as a plain literal."""
    for r in table:
        g.add((URIRef(r["value"]), SKOS.notation, Literal(r["notation"])))
    return g


def build() -> tuple:
    """B27's core with each code-list value that has no notation given its neutral ID as one, and B27's maps, approved
    list and removals list unchanged."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = B27.build()
    table = notations(g)
    return apply(g, table), rows, approved, term_rows, source_rows, fact_rows, removals, table


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    ap.add_argument("--term-map-out", type=Path, required=True, help="where to write the module terms' map (CSV)")
    ap.add_argument("--source-map-out", type=Path, required=True, help="where to write the source records' map (CSV)")
    ap.add_argument("--fact-map-out", type=Path, required=True, help="where to write the facts' map (CSV)")
    ap.add_argument("--removals-out", type=Path, required=True, help="where to write the removals for check V7")
    a = ap.parse_args()
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = build()
    g.serialize(a.out, format="turtle")
    for path, data in ((a.map_out, rows), (a.term_map_out, term_rows), (a.source_map_out, source_rows),
                       (a.fact_map_out, fact_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
    # The removals are check V7's: direct triples between processes. This batch removes none, so the list and its
    # header are B27's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
