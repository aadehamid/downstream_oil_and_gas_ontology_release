"""Batch B25: a second held relationship fact restored on public evidence, applied on top of batch B24 by script
(DSBP-DEC-0096).

Batch B22 (DSBP-DEC-0093) held 431 of 1.2's process-to-process facts for later batches to restore one by one, each with
a public source for the pair or the disclosures of 3 or more independent companies, and batch B24 (DSBP-DEC-0095)
restored the first. This batch restores one more, a `governedBy` link from the card programs to Manage Credit & Risk
(DSBP-P-000618):

* DSBP-P-000574 Loyalty and Cards Management (Marketing) governedBy DSBP-P-000618, from four independent companies'
  published card terms, counted by the party that extends the credit and sets the limit: Pilot Travel Centers, Maverik,
  FLEETCOR (for Casey's business card) and WEX Bank (for the ExxonMobil card program). Each assigns the account a credit
  limit, and purchases run within it: a transaction that would take the balance over it may be refused or declined.

A second candidate was read and stays held: DSBP-P-000649 Determine Bad Debt Allowance dependsOnOutputOf DSBP-P-000648
Manage Receivables Collections. Three companies' 10-Ks write a receivable off only after collection efforts are
exhausted or have failed; that states a condition on the write-off, which is `requires`' meaning, not that the
write-off consumes an output of the collection work (the README says why).

`restored.csv` and `sources.csv` have the columns of batch B24's, and `read_restored` applies B24's rules to them,
refusing besides a fact ID or a held fact an earlier batch already restored. For each row the batch adds the direct
triple back and a fact node at `https://w3id.org/ds-bp/ontology/fact/<ID>` that names its subject, predicate and object,
cites each source with `dcterms:source`, carries no `dsbp:evidenceRow` and carries the change note "Restored by batch
B25 under DSBP-DEC-0096.". The fact map's row becomes `retained`, with the new IRI, the removals list loses the direct
triple, and the approved list gains the node and each source record added.

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map and the
removals list, and its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0096"
RESTORED = HERE / "restored.csv"
SOURCES = HERE / "sources.csv"
NOTE = f"Restored by batch B25 under {DECISION}."


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B24 = _load("b24_build_candidate", "B24-relationships")
B5, B7 = B24.B5, B24.B7
COLUMNS, FACT, MIN_COMPANIES, QUOTE, HELD = B24.COLUMNS, B24.FACT, B24.MIN_COMPANIES, B24.QUOTE, B24.HELD
MAP_COLUMNS = B24.MAP_COLUMNS
source_keys, companies, counted_companies, _split = B24.source_keys, B24.companies, B24.counted_companies, B24._split


def earlier_sources() -> dict[str, dict]:
    """The sources of B5's, B7's and B24's lists, by key."""
    return {**B5.read_sources(), **B7.read_sources(), **B24.read_sources()}


def read_sources(path: Path = SOURCES) -> dict[str, dict]:
    """This batch's sources, refused as B5 refuses its own, and refused when a key or a web address is also one of an
    earlier list's, since a key and an address must each name one source only."""
    sources = B5.read_sources(path)
    earlier = earlier_sources()
    shared = sorted(set(sources) & set(earlier))
    shared += sorted({s["url"] for s in sources.values()} & {s["url"] for s in earlier.values()})
    if shared:
        raise ValueError(f"{', '.join(shared)}: a key or address of this batch's sources.csv is also an earlier list's")
    return sources


def read_restored(path: Path = RESTORED, sources: dict[str, dict] | None = None) -> list[dict]:
    """The rows, refused by B24's rules (neutral and unique IDs, a fact B22 held with its own ends and predicate, known
    sources, one company for each source, support among the sources, 3 or more distinct companies once the support is
    left out, a quotation for each source and a source for each quotation, a term check), and refused besides when a
    fact ID or a held fact is one batch B24 already restored."""
    sources = read_sources() if sources is None else sources
    rows = B24.read_restored(path, sources)
    earlier = B24.read_restored()
    for r in rows:
        if r["fact_id"] in {e["fact_id"] for e in earlier}:
            raise ValueError(f"{r['fact_id']}: a fact needs its own neutral ID; batch B24 already uses this one")
        if r["baseline_iri"] in {e["baseline_iri"] for e in earlier}:
            raise ValueError(f"{r['fact_id']}: {r['baseline_iri']} is already restored by batch B24")
    return rows


def apply(g: rdflib.Graph, restored: list[dict], sources: dict[str, dict], fact_rows: list[dict],
          removals: list[str]) -> tuple[set[str], list[dict], list[str]]:
    """Adds each row's direct triple and fact node to g, in place, and returns what check V3 must approve (each fact
    node and each source record added), the fact map with each restored row retained, and the removals less each
    restored triple. Refuses a row whose ends are not processes of B24's core, whose direct triple or node is already
    there, whose fact-map row is not one B22 holds, or whose removal is not listed."""
    procs = d.processes(g)
    before = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    approved: set[str] = set()
    by_iri = {r["baseline_iri"]: r for r in fact_rows}
    fact_rows = [dict(r) for r in fact_rows]
    removals = list(removals)
    for r in restored:
        s, o = URIRef(d.NEW_PROC + r["subject"]), URIRef(d.NEW_PROC + r["object"])
        p = d.DSBP[r["predicate"]]
        node = URIRef(FACT + r["fact_id"])
        if s not in procs or o not in procs:
            raise ValueError(f"{r['fact_id']}: an end is not a process of B24's core")
        if (s, p, o) in g or (node, None, None) in g:
            raise ValueError(f"{r['fact_id']}: the direct triple or the node is already in B24's core")
        row = by_iri.get(r["baseline_iri"])
        if row is None or row["status"] != "excluded" or not row["note"].startswith("held: "):
            raise ValueError(f"{r['fact_id']}: the fact map does not hold {r['baseline_iri']} as held by B22")
        old = d.local_id(r["baseline_iri"]).split("--")
        removal = f"{old[0]} {r['predicate']} {old[2]}"
        if removal not in removals:
            raise ValueError(f"{r['fact_id']}: B24's removals do not list {removal}")
        g.add((s, p, o))
        g.add((node, RDF.type, d.DSBP.CanonicalFact))
        g.add((node, d.DSBP.factSubject, s))
        g.add((node, d.DSBP.factPredicate, p))
        g.add((node, d.DSBP.factObject, o))
        g.add((node, SKOS.changeNote, Literal(NOTE, lang="en")))
        for key in source_keys(r):
            if key in sources:
                if URIRef(sources[key]["url"]) in before:
                    raise ValueError(f"{key}: {sources[key]['url']} is already in B24's core; cite it by its address")
                approved.add(B5.cite(g, node, sources[key]))
            else:
                B24.cite_existing(g, node, key)
        approved.add(str(node))
        removals.remove(removal)
        for x in fact_rows:
            if x["baseline_iri"] == r["baseline_iri"]:
                x.update(new_iri=str(node), status="retained",
                         note=f"restored as {r['fact_id']} on public evidence: {', '.join(source_keys_named(r))} "
                              f"({DECISION})")
    return approved, fact_rows, removals


def source_keys_named(r: dict) -> list[str]:
    """The row's sources by key, an earlier list's key standing for a source already in the core."""
    by_url = {s["url"]: k for k, s in earlier_sources().items()}
    return [by_url[k] if k.startswith("https://") else k for k in source_keys(r)]


def build() -> tuple:
    """B24's core with this batch's restored facts back, each recorded by a fact node that cites its public sources,
    and the files that record it."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals = B24.build()
    sources = read_sources()
    added, fact_rows, removals = apply(g, read_restored(sources=sources), sources, fact_rows, removals)
    return g, rows, approved | added, term_rows, source_rows, fact_rows, removals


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
    g, rows, approved, term_rows, source_rows, fact_rows, removals = build()
    g.serialize(a.out, format="turtle")
    for path, data in ((a.map_out, rows), (a.term_map_out, term_rows), (a.source_map_out, source_rows),
                       (a.fact_map_out, fact_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
