"""Batch B24: the first relationship fact restored on public evidence, applied on top of batch B23 by script
(DSBP-DEC-0095).

Batch B22 (DSBP-DEC-0093) excluded all 639 of 1.2's process-to-process facts and held 431 of them for a later batch
to restore one by one, each with a public source for the pair or the disclosures of 3 or more independent companies.
This batch restores the first one, a `governedBy` link from customer order work to Manage Credit & Risk
(DSBP-P-000618):

* DSBP-P-000611 Capture And Manage Order Fulfillment governedBy DSBP-P-000618, from four independent companies: three
  sellers' published terms of sale tie sales on credit to the credit the seller approves: at World Fuel Services a
  transaction not requiring cash in advance needs its credit approval; at Valero, when credit is not approved or is
  exceeded, the seller may require prepayment or other credit support and may terminate or suspend its performance if the buyer does not provide it in time; and
  at Husky the seller may revoke or reduce the line of credit and may suspend deliveries pending any required
  Performance Assurance. NGL Energy Partners' annual report says its credit policy specifies its procedures
  and limits for managing credit risk, and its means include monitoring customer receivables against previously approved credit
  limits and, as a separate means, suspending sales to customers that have not timely paid outstanding invoices.
  Phillips 66's annual report sets a credit limit for each counterparty after a credit
  review; it does not say its sales run within that limit, so it is cited as support and not counted.

`restored.csv` has one row for each restored fact: its new neutral ID, the baseline fact it restores, its two ends and
predicate, its sources (a key of this folder's `sources.csv`, or the web address of a source already in the core), the
company each source stands for, the sources cited as support only, the quotations that support it, each with its
source key and section, and the term-by-term check. `sources.csv` lists the 4 sources this batch adds, read on
2026-12-01.

For each row the batch adds the direct triple back, and a fact node at `https://w3id.org/ds-bp/ontology/fact/<ID>`
that names its subject, predicate and object and cites each source with `dcterms:source`. The node carries no
`dsbp:evidenceRow`: a workbook row is not evidence (DSBP-DEC-0093), and the node's shape fits either outcome of the
vocabulary questions in `VOCABULARY.md`. Each node also gets the change note "Restored by batch B24 under
DSBP-DEC-0095.". The fact map's row for the baseline fact becomes `retained`, with the new IRI, and the removals list
loses the direct triple. The approved list gains each fact node and each source record added.

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map and the
removals list, and its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
`read_restored` refuses a row that breaks the rules below, and `apply` refuses a row that does not match B23's core.
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0095"
RESTORED = HERE / "restored.csv"
SOURCES = HERE / "sources.csv"
COLUMNS = ["fact_id", "baseline_iri", "subject", "predicate", "object", "sources", "companies", "support", "evidence",
           "term_check"]
FACT = "https://w3id.org/ds-bp/ontology/fact/"
FACT_ID = re.compile(r"DSBP-F-\d{6}")
PROCESS_ID = re.compile(r"DSBP-P-\d{6}")
HELD = ("governedBy", "dependsOnOutputOf", "informedBy", "enabledBy", "constrainedBy", "assuredBy", "requires")
QUOTE = re.compile(r'"([^"]+)"')
MIN_COMPANIES = 3  # a standard tied to operator work, or 3 or more independent companies (DSBP-DEC-0093)
NOTE = f"Restored by batch B24 under {DECISION}."


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B23 = _load("b23_build_candidate", "B23-scope-note-examples")
B22 = B23.B22
B7 = _load("b7_build_candidate", "B7-sources")
B5 = B7.B5
MAP_COLUMNS = B23.MAP_COLUMNS


def _split(text: str) -> list[str]:
    return [k.strip() for k in text.split(";") if k.strip()]


def source_keys(r: dict) -> list[str]:
    return _split(r["sources"])


def companies(r: dict) -> dict[str, str]:
    """The company each source stands for, by source key, in the row's order."""
    return dict(zip(source_keys(r), _split(r["companies"])))


def counted_companies(r: dict) -> set[str]:
    """The distinct companies whose sources state the link: the sources cited as support only are left out, and two
    sources of one company count once."""
    support = set(_split(r["support"]))
    return {c for k, c in companies(r).items() if k not in support}


def read_sources(path: Path = SOURCES) -> dict[str, dict]:
    """This batch's sources, refused as B5 refuses its own, and refused when a key is also a key of B5's or B7's list,
    since a key must name one source only."""
    sources = B5.read_sources(path)
    shared = sorted(set(sources) & (set(B5.read_sources()) | set(B7.read_sources())))
    if shared:
        raise ValueError(f"{', '.join(shared)}: a key of this batch's sources.csv is also a key of an earlier list")
    return sources


def held_facts() -> dict[str, dict]:
    """B22's held facts, by baseline IRI."""
    with (HERE.parent / "B22-fact-dispositions" / "dispositions.csv").open(newline="", encoding="utf-8") as fh:
        return {r["record"]: r for r in csv.DictReader(fh) if r["disposition"] == "held"}


def read_restored(path: Path = RESTORED, sources: dict[str, dict] | None = None) -> list[dict]:
    """The rows; refused when the columns differ, a fact ID is not neutral or repeats, the baseline fact is not one B22
    held or repeats, the ends or the predicate are not the held fact's, a row names a source that is neither a key of
    this batch's list nor a web address, does not name one company for each source, names as support a source it does
    not cite, rests on fewer than 3 distinct companies once the support is left out, gives no quotation from a source it
    names, quotes a source it does not name, or has no term check."""
    sources = read_sources() if sources is None else sources
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {COLUMNS}")
        rows = list(reader)
    held = held_facts()
    ids, records = set(), set()
    for r in rows:
        fid = r["fact_id"]
        if not FACT_ID.fullmatch(fid) or fid in ids:
            raise ValueError(f"{fid}: a fact needs its own neutral ID of the form DSBP-F-000001")
        ids.add(fid)
        if r["baseline_iri"] not in held or r["baseline_iri"] in records:
            raise ValueError(f"{fid}: {r['baseline_iri']} is not a fact B22 held, or is restored twice")
        records.add(r["baseline_iri"])
        h = held[r["baseline_iri"]]
        if (r["subject"], r["predicate"], r["object"]) != (h["subject"], h["predicate"], h["object"]) \
                or r["predicate"] not in HELD or not PROCESS_ID.fullmatch(r["subject"]) \
                or not PROCESS_ID.fullmatch(r["object"]):
            raise ValueError(f"{fid}: its ends and predicate are not those of the fact B22 held")
        keys = source_keys(r)
        for k in keys:
            if k not in sources and not k.startswith("https://"):
                raise ValueError(f"{fid}: {k!r} is neither a key of sources.csv nor a web address")
        if len(_split(r["companies"])) != len(keys) or len(set(keys)) != len(keys):
            raise ValueError(f"{fid}: a row names each source once and one company for each source")
        if not set(_split(r["support"])) <= set(keys):
            raise ValueError(f"{fid}: a source cited as support must be one of the row's sources")
        if len(counted_companies(r)) < MIN_COMPANIES:
            raise ValueError(f"{fid}: a fact needs the sources of 3 or more independent companies, support left out")
        quoted = {e.split(",", 1)[0].strip() for e in r["evidence"].split(" || ") if QUOTE.search(e)}
        named = {k if k in sources else _key_of(k) for k in keys}
        if quoted != named:
            raise ValueError(f"{fid}: each source the row names needs a quotation, and each quotation a named source")
        if not r["term_check"].strip():
            raise ValueError(f"{fid}: a row needs its term-by-term check")
    return rows


def _key_of(url: str) -> str:
    """The key an earlier list gives a source already in the core."""
    for k, src in {**B5.read_sources(), **B7.read_sources()}.items():
        if src["url"] == url:
            return k
    raise ValueError(f"{url} is in no earlier source list")


def cite_existing(g: rdflib.Graph, node: URIRef, url: str) -> None:
    """Cites a source already in the core, as it is; refused unless it is there and its work was read."""
    iri = URIRef(url)
    if (iri, RDF.type, DCTERMS.BibliographicResource) not in g or g.value(iri, d.DSBP.accessDate) is None:
        raise ValueError(f"{url} is not a source of B23's core with an access date")
    g.add((node, DCTERMS.source, iri))


def apply(g: rdflib.Graph, restored: list[dict], sources: dict[str, dict], fact_rows: list[dict],
          removals: list[str]) -> tuple[set[str], list[dict], list[str]]:
    """Adds each row's direct triple and fact node to g, in place, and returns what check V3 must approve (each fact
    node and each source record added), the fact map with each restored row retained, and the removals less each
    restored triple. Refuses a row whose ends are not processes of B23's core, whose direct triple or node is already
    there, or whose fact-map row or removal is not B22's."""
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
            raise ValueError(f"{r['fact_id']}: an end is not a process of B23's core")
        if (s, p, o) in g or (node, None, None) in g:
            raise ValueError(f"{r['fact_id']}: the direct triple or the node is already in B23's core")
        row = by_iri.get(r["baseline_iri"])
        if row is None or row["status"] != "excluded" or not row["note"].startswith("held: "):
            raise ValueError(f"{r['fact_id']}: the fact map does not hold {r['baseline_iri']} as held by B22")
        old = d.local_id(r["baseline_iri"]).split("--")
        removal = f"{old[0]} {r['predicate']} {old[2]}"
        if removal not in removals:
            raise ValueError(f"{r['fact_id']}: B22's removals do not list {removal}")
        g.add((s, p, o))
        g.add((node, RDF.type, d.DSBP.CanonicalFact))
        g.add((node, d.DSBP.factSubject, s))
        g.add((node, d.DSBP.factPredicate, p))
        g.add((node, d.DSBP.factObject, o))
        g.add((node, SKOS.changeNote, Literal(NOTE, lang="en")))
        for key in source_keys(r):
            if key in sources:
                if URIRef(sources[key]["url"]) in before:
                    raise ValueError(f"{key}: {sources[key]['url']} is already in B23's core; cite it by its address")
                approved.add(B5.cite(g, node, sources[key]))
            else:
                cite_existing(g, node, key)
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
    return [k if not k.startswith("https://") else _key_of(k) for k in source_keys(r)]


def build() -> tuple:
    """B23's core with the restored facts back, each recorded by a fact node that cites its public sources, and the
    files that record it."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals = B23.build()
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
    a.removals_out.write_text("# Direct triples batch B22 removes and batch B24 does not restore, as `subject predicate "
                              "object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095)\n"
                              + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
