"""Batch B22: every canonical fact and scoped sequence gets a disposition on its evidence, applied on top of batch B21
by script (DSBP-DEC-0093).

The owner approved, on the decision card of 2026-12-01 (option "Yes, move them"), moving the items still under the
predecessor's namespace `https://w3id.org/mpc/` to the placeholder `https://w3id.org/ds-bp/` (DSBP-DEC-0003), in
batches, one kind at a time, the facts kept or dropped on their evidence first, never simply renamed. Batches B20 and
B21 moved the module's terms and the source records. This batch takes the third kind: the 639 canonical facts and the
17 scoped sequences still under the old namespace.

A fact here is a direct triple between two processes (`DSBP-P-000005 dsbp:precedes DSBP-P-000006`) and a node under
`https://w3id.org/mpc/ontology/fact/` that records it and carries the rows of 1.2's relationship workbook behind it
(`dsbp:evidenceRow REL-00001`). That workbook is the predecessor's own material, never public evidence. A scoped
sequence is a node under `https://w3id.org/mpc/ontology/sequence/` saying that, for each instance of a scope unit, part
of one process happens before part of another; it cites a 1.2 reviewer's comment (`urn:epm:comment:...`).

The evidence rules (the review of 1.2's Step 4 material, accepted under DSBP-DEC-0040; skill gaps SG-11 to SG-13) say
a fact enters the reference only when it is restated generically and backed by public evidence: a standard tied to
operator work, or the public material of 3 or more independent organizations. No fact or sequence here carries such
evidence: each cites only the workbook or the comment, and no public source has been checked for any pair. So none is
promoted, and each is excluded from the core, with one of two dispositions:

* dropped: one organization's order of work. Every `precedes` and `triggeredBy` fact (the sibling step orders, and the
  sequence links across areas) and every scoped sequence: taxonomy order implies no sequence, and the reference keeps an
  order only where a standard, a physical or logical necessity, or 3 or more independent organizations establish it
  (SG-12). And every fact from a process to its own ancestor, which restates the hierarchy (SG-11).
* held: every other fact (`dependsOnOutputOf`, `informedBy`, `enabledBy`, `governedBy`, `constrainedBy`, `assuredBy`,
  `requires` between processes that are not ancestor and descendant). The relation may well be typical of the industry,
  but no public evidence is recorded for the pair. A later relationship batch may restore it, with a public source for
  the pair or 3 or more independent organizations, under a new neutral IRI.

For each fact the batch removes its node and its direct triple; for each sequence, its node. Nothing else changes: no
process, label, literal, module term or source record. The relationship vocabulary (the nine predicates, the fact and
sequence classes and their properties, the scope-unit and evidence-basis lists) stays for the batches that restore
relationships with public evidence.

`dispositions.csv` lists each record with its two ends, by neutral ID and label, its predicate, where its ends sit in
the hierarchy, its rows, its disposition and the reason. `migration/core-fact-map.csv` gets one row for each of the
baseline's 640 facts and 17 sequences: the 656 this batch excludes and the one fact batch B8 removed with its moved
step (DSBP-DEC-0069). `migration/core-removals.txt` names each direct triple removed, for check V7, in the baseline's
local IDs. The approved list gains each removed record and each process whose own statements lose a direct triple.

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map, the
removals list and the dispositions, and the tests fail when a committed file differs by one byte from a fresh run
(DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import RDF, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0093"


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B21 = _load("b21_build_candidate", "B21-source-namespace")
MAP_COLUMNS = B21.MAP_COLUMNS
DISPOSITION_COLUMNS = ["record", "kind", "subject", "subject_label", "predicate", "object", "object_label", "position",
                       "rows", "disposition", "reason"]

ORDER = {"precedes", "triggeredBy"}  # the predicates that state an order of work
REASONS = {
    ("dropped", "sibling"): "one organization's order of two steps under the same parent; taxonomy order implies no "
                            "sequence, and no standard or 3 or more independent organizations show this one (SG-12)",
    ("dropped", "cross-area"): "one organization's order of work across two areas, recorded from its own workbook; no "
                               "standard or 3 or more independent organizations show it (SG-12)",
    ("dropped", "ancestor"): "a link from a process to its own ancestor restates the hierarchy (SG-11)",
    ("dropped", "sequence"): "one organization's scoped order, recorded from a 1.2 reviewer's comment; no standard or 3 "
                             "or more independent organizations show it (SG-12)",
    ("held", "sibling"): "no public evidence recorded for the pair, only 1.2's workbook rows; a later relationship "
                         "batch may restore it with a public source for the pair or 3 or more independent "
                         "organizations",
}
REASONS[("held", "cross-area")] = REASONS[("held", "sibling")]
B8_NOTE = ("excluded: removed by batch B8 with its moved step, since a fact cannot hold without one of its ends "
           "(DSBP-DEC-0069)")


def label(g: rdflib.Graph, x) -> str:
    return str(g.value(x, SKOS.prefLabel) or "")


def ancestors(g: rdflib.Graph, x) -> set:
    out, seen = set(), {x}
    while (x := g.value(x, SKOS.broader)) is not None and x not in seen:
        seen.add(x)
        out.add(x)
    return out


def position(g: rdflib.Graph, s, o) -> str:
    """Where a fact's two ends sit in the hierarchy: one is the other's ancestor, they share a parent, or neither."""
    if o in ancestors(g, s) or s in ancestors(g, o):
        return "ancestor"
    if g.value(s, SKOS.broader) == g.value(o, SKOS.broader):
        return "sibling"
    return "cross-area"


def disposition(g: rdflib.Graph, record: URIRef) -> dict:
    """The record's disposition under the evidence rules, with what it says. Refuses a record that cites anything but
    the predecessor's own workbook rows or reviewer's comment, since such a record needs a person to weigh its
    evidence."""
    if (record, RDF.type, d.DSBP.ScopedSequence) in g:
        sources = set(g.objects(record, DCTERMS.source))
        if not all(str(x).startswith("urn:epm:comment:") for x in sources):
            raise ValueError(f"{record}: a sequence citing {sorted(map(str, sources))} needs its evidence weighed")
        s, o = g.value(record, d.DSBP.earlierProcess), g.value(record, d.DSBP.laterProcess)
        return {"kind": "sequence", "subject": s, "predicate": "scoped sequence", "object": o,
                "position": position(g, s, o), "rows": " ".join(sorted(map(str, g.objects(record, d.DSBP.sourceRow)))),
                "disposition": "dropped", "reason": REASONS[("dropped", "sequence")]}
    if (record, RDF.type, d.DSBP.CanonicalFact) not in g:
        raise ValueError(f"{record}: not a canonical fact or a scoped sequence")
    if set(g.predicates(record)) - {RDF.type, d.DSBP.factSubject, d.DSBP.factPredicate, d.DSBP.factObject,
                                    d.DSBP.evidenceRow}:
        raise ValueError(f"{record}: a fact carrying more than its ends and workbook rows needs its evidence weighed")
    s, p, o = d._direct(g, record)
    pos = position(g, s, o)
    name = str(p)[len(str(d.DSBP)):]
    kind = "dropped" if pos == "ancestor" or name in ORDER else "held"
    return {"kind": "fact", "subject": s, "predicate": name, "object": o, "position": pos,
            "rows": " ".join(sorted(map(str, g.objects(record, d.DSBP.evidenceRow)))),
            "disposition": kind, "reason": REASONS[(kind, pos)]}


def apply(g: rdflib.Graph, rows: list[dict], approved: set[str]) -> tuple[list[dict], list[dict], list[str]]:
    """Excludes every relationship record, in place, and returns the fact map's rows for them, the dispositions, and the
    removals for check V7. Adds to ``approved`` each removed record and each process whose own statements change."""
    new_to_old = {r["new_iri"]: r["baseline_iri"] for r in rows if r.get("new_iri")}
    records = sorted(d.relationship_records(g), key=str)
    found = {r: disposition(g, r) for r in records}
    fact_rows, table, removals = [], [], []
    procs = d.processes(g)
    for r in records:
        x = found[r]
        table.append({"record": str(r), "kind": x["kind"], "subject": d.local_id(str(x["subject"])),
                      "subject_label": label(g, x["subject"]), "predicate": x["predicate"],
                      "object": d.local_id(str(x["object"])), "object_label": label(g, x["object"]),
                      "position": x["position"], "rows": x["rows"], "disposition": x["disposition"],
                      "reason": x["reason"]})
        fact_rows.append({"baseline_iri": str(r), "new_iri": "", "status": "excluded",
                          "note": f"{x['disposition']}: {x['reason']} ({DECISION})"})
        changed = {s for s in g.subjects(None, r) if s not in records}
        if x["kind"] == "fact":
            direct = d._direct(g, r)
            g.remove(direct)
            changed.add(direct[0])
            old = [d.local_id(new_to_old[str(e)]) for e in (direct[0], direct[2])]
            removals.append(f"{old[0]} {x['predicate']} {old[1]}")
        g.remove((r, None, None))
        g.remove((None, None, r))
        approved.add(str(r))
        approved.update(d.local_id(new_to_old.get(str(s), str(s))) for s in changed if s in procs)
    return fact_rows, table, sorted(removals)


def history_rows(g: rdflib.Graph, baseline: rdflib.Graph) -> list[dict]:
    """The rows for the baseline's facts this batch does not find: the one batch B8 removed with its moved step."""
    here = {str(r) for r in d.relationship_records(g)}
    gone = sorted(str(r) for r in d.relationship_records(baseline) if str(r) not in here)
    return [{"baseline_iri": r, "new_iri": "", "status": "excluded", "note": B8_NOTE} for r in gone]


def build() -> tuple:
    """B21's core with every canonical fact and scoped sequence excluded on its evidence, and the files that record
    it."""
    g, rows, approved, term_rows, source_rows = B21.build()
    earlier = history_rows(g, d.load(d.BASELINE_CORE))
    fact_rows, table, removals = apply(g, rows, approved)
    fact_rows = sorted(earlier + fact_rows, key=lambda r: r["baseline_iri"])
    return g, rows, approved, term_rows, source_rows, fact_rows, removals, table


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
    ap.add_argument("--dispositions-out", type=Path, required=True, help="where to write the dispositions (CSV)")
    a = ap.parse_args()
    g, rows, approved, term_rows, source_rows, fact_rows, removals, table = build()
    g.serialize(a.out, format="turtle")
    for path, data in ((a.map_out, rows), (a.term_map_out, term_rows), (a.source_map_out, source_rows),
                       (a.fact_map_out, fact_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    with a.dispositions_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=DISPOSITION_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(table)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
    a.removals_out.write_text("# Direct triples batch B22 removes, as `subject predicate object` in the baseline's "
                              "local IDs, for check V7 (DSBP-DEC-0093)\n" + "".join(f"{x}\n" for x in removals),
                              encoding="utf-8", newline="\n")
