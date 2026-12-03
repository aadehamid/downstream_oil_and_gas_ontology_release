"""Batch B47: the refinery handoff chain's link from certified fuel to shipment loading, added on public evidence on
top of batch B40 by script (DSBP-DEC-0127). It was built and reviewed on batch B37 and chained on B40, the last core
batch before it, when it was integrated on 2026-12-02.

The owner approved, on 2026-12-02 in the project chat, restoring the main process chain from crude supply to planning,
scheduling, blending and dispatch, with ISA-95 accepted as evidence ("All as recommended"). A link enters the core
only on the evidence rule of DSBP-DEC-0093: a tier-1 standard or regulator's rule tied to an operator's work, or the
public disclosures of 3 or more independent companies, checked term by term (the subject's work, the object's work and
the predicate's meaning).

This batch was built to add 1 fact, a new relationship with no record among 1.2's facts, under a neutral ID:

* DSBP-F-000012: Administer Scheduled Shipment Loading (DSBP-P-000106) requires Blend and Certify Finished Fuels
  (DSBP-P-000734), on EPA's rule 40 CFR 1090.1310(b): a fuel manufacturer must make the gasoline and diesel
  measurements before fuel from a batch leaves the facility.

Since 2026-12-03 that row is on hold, as DSBP-F-000010 and DSBP-F-000011 are: the rule bars the fuel leaving, not
the loading, and has two exceptions, so `requires` would overstate it (the pull-request reviewer's finding; the
owner has been asked on a card). A row whose limits start "Held: " stays in its file with its evidence and is not
applied, so the batch adds nothing to the core.

`facts.csv` has one row for each fact: its ID, ends and predicate, its evidence basis (a value of the core's
evidence-basis list), its sources (a key of this folder's `sources.csv`, or the web address of a source already in
the core), the sources cited as support only, each quotation with its source and section, the term-by-term check and
the limits of the evidence. `sources.csv` lists the sources this batch adds: none.

`held.csv` holds, in the same columns, the two links read for the chain that do not pass, DSBP-F-000010 (Production
Scheduling on Refinery Planning and Optimization) and DSBP-F-000011 (Blend and Certify Finished Fuels on Production
Scheduling): ISA-95's own text, as a NIST chapter gives it, does not state them, and only a NIST contractor report
(tier 2) does. `held-sources.csv` lists those two NIST sources. Neither file enters the core; the IDs stay reserved.

For each row of `facts.csv` that is not on hold the batch adds the direct triple and a fact node at
`https://w3id.org/ds-bp/ontology/fact/<ID>`, shaped as batch B26 left the restored facts' nodes: typed
`dsbp:CanonicalFact`, naming its subject, predicate and object, citing every source with `dcterms:source`, each source
it rests on (its sources less the support) with `dsbp:evidenceSource`, its basis with `dsbp:evidenceBasis`, the
change note "Added by batch B47 under DSBP-DEC-0127." and, as its one scope note, the row's limits, so the limits of
the evidence reach the graph (the pull request's review, 2026-12-03). The approved list gains each node and each source record added.
The fact map, the removals list and the other maps do not change: no fact of 1.2 is restored. A row on hold adds
nothing.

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
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0127"
FACTS = HERE / "facts.csv"
SOURCES = HERE / "sources.csv"
HELD = HERE / "held.csv"
HELD_SOURCES = HERE / "held-sources.csv"
REGISTER = HERE.parents[1] / "registers" / "sources.csv"
NOTE = f"Added by batch B47 under {DECISION}."
COLUMNS = ["fact_id", "subject", "predicate", "object", "basis", "sources", "support", "evidence", "term_check",
           "limits"]
FACT = "https://w3id.org/ds-bp/ontology/fact/"
BASIS = "https://w3id.org/ds-bp/ontology/evidence-basis/"
FACT_ID = re.compile(r"DSBP-F-(\d{6})")
FIRST_ID, LAST_ID = 10, 19  # the block the integrator assigned this batch (wave1/NUMBER-BLOCKS-2026-12-02.md)
PROCESS_ID = re.compile(r"DSBP-P-\d{6}")
PREDICATES = ("dependsOnOutputOf", "informedBy", "enabledBy", "governedBy", "constrainedBy", "assuredBy", "requires",
              "precedes", "triggeredBy")
BASES = ("regulator-or-standard", "three-companies")
MIN_COMPANIES = 3  # DSBP-DEC-0093
QUOTE = re.compile(r'"([^"]+)"')


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# The core batch below this one. Re-chaining the batch on another changes this line only.
BELOW = _load("b40_build_candidate", "B40-finance-tax")
B24 = _load("b24_build_candidate", "B24-relationships")
B5 = B24.B5
MAP_COLUMNS = B24.MAP_COLUMNS


def _split(text: str) -> list[str]:
    return [k.strip() for k in text.split(";") if k.strip()]


def source_keys(r: dict) -> list[str]:
    return _split(r["sources"])


def evidence_keys(r: dict) -> list[str]:
    """The sources the fact rests on: its sources less those cited as support only."""
    support = set(_split(r["support"]))
    return [k for k in source_keys(r) if k not in support]


def earlier_sources() -> dict[str, dict]:
    """Every earlier batch's source list, by key: the lists of the batches before this one that have one."""
    found: dict[str, dict] = {}
    for folder in sorted(p for p in HERE.parent.iterdir() if p.is_dir() and (p / "sources.csv").exists()
                         and p != HERE):
        with (folder / "sources.csv").open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("key") and r.get("url"):
                    found.setdefault(r["key"], r)
    return found


def read_sources(path: Path = SOURCES) -> dict[str, dict]:
    """This batch's sources, refused as B5 refuses its own, and refused when a key or a web address is also an
    earlier list's, since a key and an address must each name one source only."""
    sources = B5.read_sources(path)
    earlier = earlier_sources()
    shared = sorted(set(sources) & set(earlier))
    shared += sorted({s["url"] for s in sources.values()} & {s["url"] for s in earlier.values()})
    if shared:
        raise ValueError(f"{', '.join(shared)}: a key or address of this batch's sources.csv is also an earlier list's")
    return sources


def registered_tiers(path: Path = REGISTER) -> dict[str, str]:
    """The tier of each source the source register lists, by web address."""
    with path.open(newline="", encoding="utf-8") as fh:
        return {r["address"]: r["tier"] for r in csv.DictReader(fh) if r["address"]}


def read_facts(path: Path = FACTS, sources: dict[str, dict] | None = None) -> list[dict]:
    """The rows; refused when the columns differ, a fact ID is not in the batch's block or repeats, an end is not a
    neutral process ID or both ends are one process, the predicate is not one of the core's nine, the basis is not a
    value of the evidence-basis list, a row names a source that is neither a key of this batch's list nor a web
    address, names a source twice, names as support a source it does not cite, rests on no source once the support is
    left out, gives no quotation from a source it names or quotes a source it does not name, or has no term check or
    no limits. A three-companies row must name a company for each source it rests on, which this batch's rows do not
    use. A regulator-or-standard row must rest on at least one tier-1 source: a key of the list with tier 1, or an
    address the source register lists with tier 1."""
    sources = read_sources() if sources is None else sources
    tiers = registered_tiers()
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {COLUMNS}")
        rows = list(reader)
    ids, triples = set(), set()
    for r in rows:
        fid = r["fact_id"]
        m = FACT_ID.fullmatch(fid)
        if not m or not FIRST_ID <= int(m.group(1)) <= LAST_ID or fid in ids:
            raise ValueError(f"{fid}: a fact needs its own neutral ID in this batch's block, DSBP-F-000010 to "
                             f"DSBP-F-000019")
        ids.add(fid)
        if not PROCESS_ID.fullmatch(r["subject"]) or not PROCESS_ID.fullmatch(r["object"]) \
                or r["subject"] == r["object"]:
            raise ValueError(f"{fid}: a fact links two different processes by their neutral IDs")
        if r["predicate"] not in PREDICATES:
            raise ValueError(f"{fid}: {r['predicate']!r} is not one of the core's nine predicates")
        if (r["subject"], r["predicate"], r["object"]) in triples:
            raise ValueError(f"{fid}: the same link is listed twice")
        triples.add((r["subject"], r["predicate"], r["object"]))
        if r["basis"] not in BASES:
            raise ValueError(f"{fid}: {r['basis']!r} is not a value of the evidence-basis list")
        keys = source_keys(r)
        if len(set(keys)) != len(keys):
            raise ValueError(f"{fid}: a row names each source once")
        for k in keys:
            if k not in sources and not k.startswith("https://"):
                raise ValueError(f"{fid}: {k!r} is neither a key of sources.csv nor a web address")
        if not set(_split(r["support"])) <= set(keys):
            raise ValueError(f"{fid}: a source cited as support must be one of the row's sources")
        if not evidence_keys(r):
            raise ValueError(f"{fid}: a fact rests on at least one source that is not support only")
        if r["basis"] == "regulator-or-standard" and not any(
                (sources[k]["tier"] if k in sources else tiers.get(k, "")) == "1" for k in evidence_keys(r)):
            raise ValueError(f"{fid}: a regulator-or-standard fact rests on at least one tier-1 source")
        if r["basis"] == "three-companies":
            raise ValueError(f"{fid}: this batch's script does not count companies; a three-companies fact needs "
                             f"B24's rules, with a company for each source and {MIN_COMPANIES} or more of them")
        quoted = [e.split(",", 1)[0].strip() for e in r["evidence"].split(" || ") if QUOTE.search(e)]
        if sorted(quoted) != sorted(keys):
            raise ValueError(f"{fid}: each source the row names needs one quotation part, and each part a named source")
        for col in ("term_check", "limits"):
            if not r[col].strip():
                raise ValueError(f"{fid}: a row needs its {col.replace('_', ' ')}")
    return rows


def apply(g: rdflib.Graph, facts: list[dict], sources: dict[str, dict]) -> set[str]:
    """Adds each row's direct triple and fact node to g, in place, and returns what check V3 must approve (each fact
    node and each source record added). Refuses a row whose ends are not processes of the core below, whose direct
    triple or node is already there, whose basis is not in the core's evidence-basis list, or that cites a source of
    this batch's list the core already holds, or a web address that is not a source of the core with an access date."""
    procs = d.processes(g)
    before = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    approved: set[str] = set()
    for r in facts:
        s, o = URIRef(d.NEW_PROC + r["subject"]), URIRef(d.NEW_PROC + r["object"])
        p = d.DSBP[r["predicate"]]
        node = URIRef(FACT + r["fact_id"])
        basis = URIRef(BASIS + r["basis"])
        if s not in procs or o not in procs:
            raise ValueError(f"{r['fact_id']}: an end is not a process of the core below")
        if (s, p, o) in g or (node, None, None) in g:
            raise ValueError(f"{r['fact_id']}: the direct triple or the node is already in the core below")
        if (basis, SKOS.inScheme, None) not in g and (basis, SKOS.topConceptOf, None) not in g:
            raise ValueError(f"{r['fact_id']}: {basis} is not a value of the core's evidence-basis list")
        g.add((s, p, o))
        g.add((node, RDF.type, d.DSBP.CanonicalFact))
        g.add((node, d.DSBP.factSubject, s))
        g.add((node, d.DSBP.factPredicate, p))
        g.add((node, d.DSBP.factObject, o))
        g.add((node, d.DSBP.evidenceBasis, basis))
        g.add((node, SKOS.changeNote, Literal(NOTE, lang="en")))
        g.add((node, SKOS.scopeNote, Literal(r["limits"], lang="en")))
        rests = set(evidence_keys(r))
        for key in source_keys(r):
            if key in sources:
                if URIRef(sources[key]["url"]) in before:
                    raise ValueError(f"{key}: {sources[key]['url']} is already in the core below; "
                                     "cite it by its address")
                iri = URIRef(B5.cite(g, node, sources[key]))
                approved.add(str(iri))
            else:
                B24.cite_existing(g, node, key)
                iri = URIRef(key)
            if key in rests:
                g.add((node, d.DSBP.evidenceSource, iri))
        approved.add(str(node))
    return approved


def on_hold(r: dict) -> bool:
    """A row the owner holds, or is asked to hold, out of the core: its limits start "Held: "."""
    return r["limits"].startswith("Held: ")


def build() -> tuple:
    """The core below with the handoff chain's facts added, each recorded by a fact node that cites its public sources;
    its maps and removals list, and its approved list with what this batch adds."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = BELOW.build()
    sources = read_sources()
    added = apply(g, [r for r in read_facts(sources=sources) if not on_hold(r)], sources)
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
    # The removals are check V7's: direct triples between processes. This batch removes none, so the list and its
    # header are the core below's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
