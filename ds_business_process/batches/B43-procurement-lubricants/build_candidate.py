"""Batch B43: four new processes for Procurement and for Lubricants & Specialties, applied on top of the previous core
batch by script (DSBP-DEC-0118).

The owner's additions card of 2026-12-02 ("Add the 29 ready ones now") approved the balance sweep's ready additions,
and its consequence says the near ones join as each gets its source. This batch adds the four of batch C10's rows that
have a standard or three or more companies behind every clause, read on the companies' own sites:

* E-P1 Source and Contract Goods and Services and E-P2 Manage Suppliers and Contractors, under Procurement & Supply
  Chain (Goods and Services), DSBP-P-000686;
* E-LS3 Market and Distribute Lubricants and Specialties, under Lubricants & Specialties, DSBP-P-000712, and E-LS3a
  License Engine Oils to Industry Marks under it.

The changes are declarative: `expected-changes.csv` lists each new process with its parent (a neutral ID, or the key of
another row of the file), level, label, definition, scope note, an optional editorial note, the clauses its evidence
is counted by (`evidence.csv`) and the web addresses of its sources. `sources.csv`
lists the sources the core does not yet hold, in batch B5's columns, and each becomes a source record. The build
applies the list to the previous core batch's build(), named once in PREVIOUS, so re-chaining the batch onto another
core batch changes that one line.

Each new process takes the next neutral ID of the range the integrator reserved for this batch, DSBP-P-000820 to
DSBP-P-000834, in the file's order (DSBP-DEC-0031), as its IRI and its one notation (DSBP-DEC-0048). Parallel core
batches each hold their own range, so their IDs never clash when the integrator chains them. The approved list gains each new ID and each new
source record. The maps and the removals list are the previous batch's: a new process has no baseline row.

The script refuses a parent that is neither in the core nor an earlier row, a level that is not the parent's plus one,
a label another concept already has (in any letter case), a key used twice, more rows than the range holds, an ID the core already uses, a process with no source, and a source that has no record in
the core and no row in `sources.csv` (or a row with a blank title, publisher, version or access date).

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map and the
removals list, and its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0118"
PREVIOUS = "B41-hr-it-additions"  # the core batch this one applies on; re-chaining changes this line only
# (built on B28; chained on B41, the last core batch before it in merge order, when integrated on 2026-12-02)
CHANGES = HERE / "expected-changes.csv"
SOURCES = HERE / "sources.csv"
CHANGE_NOTE = f"Added by batch B43 under {DECISION}."
RANGE = (820, 834)  # the integrator's reserved range for this batch (C10), first and last


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PREV = _load("b43_previous_build_candidate", PREVIOUS)
MAP_COLUMNS = PREV.MAP_COLUMNS


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def source_record(g: rdflib.Graph, row: dict) -> None:
    """A source record in the form the core's records take (README.md, "How a source is recorded")."""
    for field in ("url", "title", "publisher", "version", "access_date"):
        if not row.get(field, "").strip():
            raise ValueError(f"source {row.get('key')!r} has a blank {field}")
    s = URIRef(row["url"])
    g.add((s, RDF.type, DCTERMS.BibliographicResource))
    g.add((s, DCTERMS.title, Literal(row["title"], lang="en")))
    g.add((s, DCTERMS.publisher, Literal(row["publisher"], lang="en")))
    g.add((s, DCTERMS.hasVersion, Literal(row["version"], lang="en")))
    if row.get("issued", "").strip():
        g.add((s, DCTERMS.issued, Literal(row["issued"], datatype=XSD.date)))
    g.add((s, d.DSBP.accessDate, Literal(row["access_date"], datatype=XSD.date)))


def apply(g: rdflib.Graph, changes: list[dict], sources: list[dict]) -> tuple[rdflib.Graph, list[dict]]:
    """The core with each row of ``changes`` added as a new process. Returns the core and one row per new process:
    its key, new IRI, parent IRI and level."""
    labels = {str(o).casefold() for s in g.subjects(RDF.type, SKOS.Concept) for o in g.objects(s, SKOS.prefLabel)}
    by_url = {r["url"]: r for r in sources}
    records = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    n, last = RANGE
    held = {d.local_id(str(p)) for p in d.processes(g)}
    made: dict[str, URIRef] = {}
    table = []
    for r in changes:
        key = r["key"]
        if key in made:
            raise ValueError(f"{key}: the key is used twice")
        parent = made.get(r["new_parent"]) or URIRef(d.NEW_PROC + r["new_parent"])
        if parent not in d.processes(g):
            raise ValueError(f"{key}: parent {r['new_parent']} is neither a process of the core nor an earlier row")
        lvl = int(r["expected_level"])
        if lvl != d.level(g, parent) + 1:
            raise ValueError(f"{key}: level {lvl} is not its parent's level plus one ({d.level(g, parent)} + 1)")
        if r["new_label"].casefold() in labels:
            raise ValueError(f"{key}: the label {r['new_label']!r} is already another concept's")
        urls = r["sources"].split()
        if not urls:
            raise ValueError(f"{key}: no source")
        for url in urls:
            if URIRef(url) in records:
                continue
            if url not in by_url:
                raise ValueError(f"{key}: source {url} has no record in the core and no row in sources.csv")
            source_record(g, by_url[url])
            records.add(URIRef(url))
        if n > last:
            raise ValueError(f"{key}: the batch's range ends at DSBP-P-{last:06d}")
        new = URIRef(f"{d.NEW_PROC}DSBP-P-{n:06d}")
        if d.local_id(str(new)) in held:
            raise ValueError(f"{key}: DSBP-P-{n:06d} is already a process of the core")
        n += 1
        g.add((new, RDF.type, SKOS.Concept))
        g.add((new, SKOS.prefLabel, Literal(r["new_label"], lang="en")))
        g.add((new, SKOS.definition, Literal(r["draft_definition"], lang="en")))
        g.add((new, SKOS.scopeNote, Literal(r["scope_note"], lang="en")))
        if r.get("editorial_note", "").strip():
            g.add((new, SKOS.editorialNote, Literal(r["editorial_note"], lang="en")))
        g.add((new, SKOS.changeNote, Literal(CHANGE_NOTE, lang="en")))
        g.add((new, SKOS.broader, parent))
        for scheme in g.objects(parent, SKOS.inScheme):
            g.add((new, SKOS.inScheme, scheme))
        g.add((new, SKOS.notation, Literal(d.local_id(str(new)))))
        g.add((new, d.DSBP.taxonomyLevel, Literal(lvl)))
        for url in urls:
            g.add((new, DCTERMS.source, URIRef(url)))
        made[key] = new
        labels.add(r["new_label"].casefold())
        table.append({"key": key, "iri": str(new), "parent": str(parent), "level": lvl, "sources": urls})
    return g, table


def build() -> tuple:
    """The previous core batch's core with this batch's new processes and their new source records; its approved list
    with each new ID and new record; its maps and removals list unchanged."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, *_ = PREV.build()
    before = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    g, table = apply(g, read_csv(CHANGES), read_csv(SOURCES))
    added = set(g.subjects(RDF.type, DCTERMS.BibliographicResource)) - before
    approved = set(approved) | {d.local_id(t["iri"]) for t in table} | {str(s) for s in added}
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
    # header are the previous batch's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
