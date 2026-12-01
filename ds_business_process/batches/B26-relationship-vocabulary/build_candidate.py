"""Batch B26: the relationship vocabulary cleaned up for public evidence, applied on top of batch B25 by script
(DSBP-DEC-0097).

The owner chose, on the decision card of 2026-12-01, to apply the proposal of batch B24's `VOCABULARY.md` as proposed,
dropping the terms it names rather than deprecating them. This batch applies it, delegated under DSBP-DEC-0040:

* It drops the scoped-sequence class, its six properties and the scope-unit list with its 10 values: no fact in the
  core is a scoped sequence, and `sourceRow` pointed into 1.2's relationship workbook.
* It drops `evidenceRow`, whose value was a workbook row, and adds `dsbp:evidenceSource`, which points at a source
  record (`dcterms:BibliographicResource`).
* It replaces the evidence-basis list's two values, which judged the evidence by 1.2's source author, with two kinds of
  public evidence, `regulator-or-standard` and `three-companies`.
* It rewrites the definitions of `CanonicalFact`, `linksToAncestor`, `evidenceBasis` and the evidence-basis list, and
  gives `linksToAncestor` and `evidenceBasis` the canonical fact as their domain.
* It moves the two restored fact nodes onto the new terms: each names its basis, `three-companies`, and each source it
  rests on with `dsbp:evidenceSource`. A source cited as support only keeps its `dcterms:source` and gets no
  `dsbp:evidenceSource`. Every `dcterms:source` stays, since it is how the core cites every source and what checks V5
  and V6 and the source register read.

`terms.csv` lists each change: a dropped term (`scope-unit/*` stands for every value of the scope-unit list), a revised
one with its new label, definition and sources, and an added one. A new or rewritten definition cites a public source
(check V6): a key of `sources.csv` or the address of a source record already in the core. Each new term gets a label,
a definition and a change note; the new property also gets `rdfs:isDefinedBy`, as `dsbp:accessDate` has it. The term map's row for a dropped
term turns `excluded`, with no new IRI and a reason; a revised term's row turns `modified`. An added term gets no row:
check V2 reads the term map as the baseline's terms, and refuses a row for a term the baseline lacks.

The batch refuses a dropped term that anything outside the dropped terms still uses, a revised or dropped term that is
not in B25's core, an added one that is, and a fact node whose sources it cannot resolve.

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map and the
removals list, and its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import RDF, RDFS, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0097"
TERMS = HERE / "terms.csv"
SOURCES = HERE / "sources.csv"
ADDED_NOTE = f"Added by batch B26 under {DECISION}."
REVISED_NOTE = f"Revised by batch B26 under {DECISION}."
ONTOLOGY = URIRef("https://w3id.org/ds-bp/ontology")
BASIS = "three-companies"  # the basis of each restored fact: 3 or more independent companies (DSBP-DEC-0093)
CHANGES = ("drop", "revise", "add")
KINDS = {"class": OWL.Class, "object property": OWL.ObjectProperty, "datatype property": OWL.DatatypeProperty,
         "code list": SKOS.ConceptScheme, "code-list value": SKOS.Concept}


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B25 = _load("b25_build_candidate", "B25-relationships-2")
B24, B5 = B25.B24, B25.B5
MAP_COLUMNS = B25.MAP_COLUMNS


def iri(term: str) -> URIRef:
    return URIRef(str(d.DSBP) + term)


def earlier_sources() -> dict[str, dict]:
    """The sources of B5's, B7's, B24's and B25's lists, by key."""
    return {**B25.earlier_sources(), **B25.read_sources()}


def read_sources(path: Path = SOURCES) -> dict[str, dict]:
    """This batch's sources, refused as B5 refuses its own, and refused when a key or an address is also an earlier
    list's."""
    sources = B5.read_sources(path)
    earlier = earlier_sources()
    shared = sorted(set(sources) & set(earlier))
    shared += sorted({s["url"] for s in sources.values()} & {s["url"] for s in earlier.values()})
    if shared:
        raise ValueError(f"{', '.join(shared)}: a key or address of this batch's sources.csv is also an earlier list's")
    return sources


def read_terms(path: Path = TERMS) -> list[dict]:
    """The changes, refused when a term is listed twice, a change or kind is unknown, a dropped term carries a label,
    definition or source, or a revised or added term lacks one, or a dropped one lacks its reason."""
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    seen = set()
    for r in rows:
        t = r["term"]
        if t in seen:
            raise ValueError(f"{t}: listed twice")
        seen.add(t)
        if r["change"] not in CHANGES or r["kind"] not in KINDS:
            raise ValueError(f"{t}: unknown change {r['change']!r} or kind {r['kind']!r}")
        filled = [bool(r[c].strip()) for c in ("label", "sources", "definition")]
        if r["change"] == "drop" and (any(filled) or not r["note"].strip()):
            raise ValueError(f"{t}: a dropped term takes only a reason")
        if r["change"] != "drop" and not all(filled):
            raise ValueError(f"{t}: a revised or added term needs a label, a definition and a source")
        if r["change"] == "revise" and not r["note"].strip():
            raise ValueError(f"{t}: a revised term needs a note saying what changed")
    return rows


def dropped(g: rdflib.Graph, rows: list[dict]) -> list[URIRef]:
    """The IRIs the drop rows name, `scope-unit/*` read as every value of the scope-unit list."""
    out = []
    for r in rows:
        if r["change"] != "drop":
            continue
        if r["term"].endswith("/*"):
            values = sorted(s for s in g.subjects(SKOS.inScheme, iri("ScopeUnits"))
                            if str(s).startswith(str(iri(r["term"][:-1]))))
            if not values:
                raise ValueError(f"{r['term']}: no such values in B25's core")
            out += values
        else:
            out.append(iri(r["term"]))
    return out


def _cite(g: rdflib.Graph, s: URIRef, keys: str, sources: dict[str, dict]) -> set[str]:
    """Cites each source on s: a key of this batch's list gets a new record, an address an existing record as it is."""
    approved = set()
    for k in B24._split(keys):
        if k in sources:
            approved.add(B5.cite(g, s, sources[k]))
        else:
            B24.cite_existing(g, s, k)
    return approved


def _term_row(term_rows: list[dict], term: URIRef) -> dict:
    old = str(d.CORE) + str(term)[len(str(d.DSBP)):]
    hits = [r for r in term_rows if r["baseline_iri"] == old]
    if len(hits) != 1:
        raise ValueError(f"{term}: the term map has {len(hits)} rows for it")
    return hits[0]


def apply(g: rdflib.Graph, rows: list[dict], sources: dict[str, dict], term_rows: list[dict]) -> tuple[set[str], list[dict]]:
    """Applies the changes to g, in place, and returns what check V3 must approve and the term map with each dropped
    term excluded and each revised one modified."""
    term_rows = [dict(r) for r in term_rows]
    approved: set[str] = set()
    drops = dropped(g, rows)
    for t in drops:
        if (t, None, None) not in g:
            raise ValueError(f"{t}: not a term of B25's core")
    for r in rows:
        t = iri(r["term"])
        if r["change"] == "revise" and (t, RDF.type, KINDS[r["kind"]]) not in g:
            raise ValueError(f"{r['term']}: not a {r['kind']} of B25's core")
        if r["change"] == "add" and ((t, None, None) in g or (None, None, t) in g):
            raise ValueError(f"{r['term']}: already in B25's core")

    # The vocabulary's own statements that name a dropped term change with it.
    g.set((iri("linksToAncestor"), RDFS.domain, iri("CanonicalFact")))
    g.add((iri("evidenceBasis"), RDFS.domain, iri("CanonicalFact")))
    for t in drops:
        g.remove((iri("EvidenceBases"), SKOS.hasTopConcept, t))
    g.remove((iri("CanonicalFact"), DCTERMS.bibliographicCitation, None))
    for t in drops:
        for triple in list(g.triples((t, None, None))):
            g.remove(triple)
    drop_set = set(drops)
    left = sorted({str(x) for s, p, o in g for x in (s, p, o) if x in drop_set})
    if left:
        raise ValueError(f"{', '.join(left)}: still used once the dropped terms are gone")

    approved |= {str(t) for t in drops}
    for r in rows:
        t = iri(r["term"])
        if r["change"] == "drop":
            continue
        approved.add(str(t))
        g.set((t, SKOS.definition, Literal(r["definition"], lang="en")))
        label = SKOS.prefLabel if r["kind"].startswith("code") else RDFS.label
        g.set((t, label, Literal(r["label"], lang="en")))
        approved |= _cite(g, t, r["sources"], sources)
        if r["change"] == "revise":
            g.add((t, SKOS.changeNote, Literal(REVISED_NOTE, lang="en")))
            continue
        g.add((t, RDF.type, KINDS[r["kind"]]))
        g.add((t, SKOS.changeNote, Literal(ADDED_NOTE, lang="en")))
        if r["kind"] == "code-list value":
            g.add((t, SKOS.inScheme, iri("EvidenceBases")))
            g.add((t, SKOS.topConceptOf, iri("EvidenceBases")))
            g.add((iri("EvidenceBases"), SKOS.hasTopConcept, t))
        else:
            g.add((t, RDFS.isDefinedBy, ONTOLOGY))
    g.add((iri("evidenceSource"), RDFS.domain, iri("CanonicalFact")))
    g.add((iri("evidenceSource"), RDFS.range, DCTERMS.BibliographicResource))

    for t in drops:
        row = _term_row(term_rows, t)
        why = next(r["note"] for r in rows if r["change"] == "drop" and (
            iri(r["term"]) == t or (r["term"].endswith("/*") and str(t).startswith(str(iri(r["term"][:-1]))))))
        row.update(new_iri="", status="excluded", note=f"{row['note'].split(';')[0]}; {why} ({DECISION})")
    for r in rows:
        if r["change"] == "revise":
            row = _term_row(term_rows, iri(r["term"]))
            row.update(status="modified", note=f"{row['note']}; {r['note']} ({DECISION})")
    return approved, term_rows


def evidence_sources(r: dict) -> list[str]:
    """The addresses of the sources a restored fact rests on: its sources less those cited as support only."""
    by_key = {k: s["url"] for k, s in earlier_sources().items()}
    support = set(B24._split(r["support"]))
    return [k if k.startswith("https://") else by_key[k] for k in B24.source_keys(r) if k not in support]


def move_facts(g: rdflib.Graph) -> set[str]:
    """Gives each restored fact node its basis and an evidence source for each source it rests on, and returns the
    nodes for check V3. Refuses a node that is not in B25's core or a source the node does not already cite."""
    nodes = set()
    for r in B24.read_restored() + B25.read_restored():
        node = URIRef(B24.FACT + r["fact_id"])
        if (node, RDF.type, d.DSBP.CanonicalFact) not in g:
            raise ValueError(f"{r['fact_id']}: not a fact node of B25's core")
        for url in evidence_sources(r):
            if (node, DCTERMS.source, URIRef(url)) not in g:
                raise ValueError(f"{r['fact_id']}: {url} is not a source the node cites")
            g.add((node, d.DSBP.evidenceSource, URIRef(url)))
        g.add((node, d.DSBP.evidenceBasis, iri(f"evidence-basis/{BASIS}")))
        g.add((node, SKOS.changeNote, Literal(REVISED_NOTE, lang="en")))
        nodes.add(str(node))
    return nodes


def build() -> tuple:
    """B25's core with the relationship vocabulary cleaned up, and the files that record it."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals = B25.build()
    added, term_rows = apply(g, read_terms(), read_sources(), term_rows)
    added |= move_facts(g)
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
    # The removals are check V7's: direct triples between processes. Dropping terms removes none, so the list and its
    # header are B25's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
