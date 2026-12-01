"""Batch B7: public sources for processes that cite none, applied on top of batch B6 by script, never by hand.

B6's script builds the core with 1.2's sources moved to their web addresses (DSBP-DEC-0054); 206 processes still
cite no source, because they cited only the private workbook, or nothing even in 1.2. This script takes B6's result
and applies changes.csv, with the new sources in sources.csv (part 1: DSBP-DEC-0062; part 2: DSBP-DEC-0063; part 3: DSBP-DEC-0064; part 4, which adds no row: DSBP-DEC-0065; part 5: DSBP-DEC-0067; part 6: DSBP-DEC-0068; part 7: DSBP-DEC-0071; part 8: DSBP-DEC-0072; part 9: DSBP-DEC-0073; part 10: DSBP-DEC-0074; part 11: DSBP-DEC-0075; part 12, which changes part 7's row: DSBP-DEC-0076; part 13: DSBP-DEC-0078; part 14, which changes the rows of parts 1 and 7: DSBP-DEC-0079; part 15, which changes part 7's row: DSBP-DEC-0080; part 16, which changes part 7's row: DSBP-DEC-0099). It wrote the working core, the
migration map and the approved list, and its tests failed when a committed file differed by one byte from a fresh run
(DSBP-DEC-0050), until batch B8's script took over those files on top of this one's result (DSBP-DEC-0069); batch B9's script
wrote them next (DSBP-DEC-0077), batch B10's next (DSBP-DEC-0081), batch B11's next (DSBP-DEC-0082), and batch B12's now does (DSBP-DEC-0083).

What a row of changes.csv does, by its `change`:
- sources: cites the row's sources and leaves the definition as it is, since the sources say what it says;
- rewrite: also sets the definition, where the sources support a narrower or plainer wording than the old one;
  a term fewer than three companies name becomes an example or leaves.
Either kind may replace the scope note or append a sentence to it (`scope_mode`), or leave it (`none`).
A row's `sources` are keys of this batch's sources.csv (a source new to the core), keys of B5's sources.csv, or the
web address of another source already in B6's core whose work was read (it has an access date); a source already in
the core is cited as it is, and never changed. Every changed concept gets a change note
naming this batch's decision. `read_changes` refuses a row that breaks these rules.
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0062 to DSBP-DEC-0065, DSBP-DEC-0067, DSBP-DEC-0068, DSBP-DEC-0071 to DSBP-DEC-0076, DSBP-DEC-0078 to DSBP-DEC-0080 and DSBP-DEC-0099"
CHANGES = HERE / "changes.csv"
SOURCES = HERE / "sources.csv"
KINDS = {"sources", "rewrite"}
MODES = {"none", "replace", "append"}


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B6 = _load("b6_build_candidate", "B6-sources")
B5 = B6.B5


def source_keys(r: dict) -> list[str]:
    return [k.strip() for k in r["sources"].split(";") if k.strip()]


def read_changes(path: Path = CHANGES) -> list[dict]:
    """The change list, refused when a row breaks the rules of its kind, so that a typo cannot be applied silently."""
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    seen = set()
    for r in rows:
        cid = r["id"]
        if r["change"] not in KINDS or r["scope_mode"] not in MODES:
            raise ValueError(f"{cid}: unknown change {r['change']!r} or scope mode {r['scope_mode']!r}")
        if cid in seen:
            raise ValueError(f"{cid}: two rows change the same concept")
        seen.add(cid)
        if bool(r["definition"]) != (r["change"] == "rewrite"):
            raise ValueError(f"{cid}: a {r['change']} row {'needs' if r['change'] == 'rewrite' else 'may not carry'} "
                             f"a definition")
        if (r["scope_mode"] == "none") == bool(r["scope_note"]):
            raise ValueError(f"{cid}: scope mode {r['scope_mode']!r} "
                             f"{'may not carry' if r['scope_mode'] == 'none' else 'needs'} a scope note")
        if not source_keys(r):
            raise ValueError(f"{cid}: a row needs at least one source")
        if not r["evidence"].strip():
            raise ValueError(f"{cid}: a row needs its evidence, saying which source names what")
    return rows


def read_sources(path: Path = SOURCES, earlier: dict[str, dict] | None = None) -> dict[str, dict]:
    """The new sources, refused as B5 refuses its own (a shared key or web address, or a date that is not one), and
    refused when a key is also one of B5's, since a row's key must name one source only."""
    sources = B5.read_sources(path)
    earlier = B5.read_sources() if earlier is None else earlier
    shared = sorted(set(sources) & set(earlier))
    if shared:
        raise ValueError(f"{', '.join(shared)}: a key of this batch's sources.csv is also a key of B5's")
    return sources


def cite_existing(g: rdflib.Graph, s: URIRef, url: str) -> str:
    """Cites a source already in the core, as it is; refused unless it is there and its work was read."""
    iri = URIRef(url)
    if (iri, RDF.type, DCTERMS.BibliographicResource) not in g:
        raise ValueError(f"{url} is neither a key of sources.csv nor a source of B6's core")
    if g.value(iri, d.DSBP.accessDate) is None:
        raise ValueError(f"{url} has no access date in B6's core, so its work was not read (check V6)")
    g.add((s, DCTERMS.source, iri))
    return str(iri)


def apply(g: rdflib.Graph, changes: list[dict], sources: dict[str, dict],
          earlier: dict[str, dict] | None = None) -> set[str]:
    """Applies the changes to g in place; returns what check V3 must approve: the changed processes' IDs and the IRIs
    of the sources this batch adds. B3's map gives every process the same local ID in 1.2 and here."""
    earlier = B5.read_sources() if earlier is None else earlier
    before = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    approved = set()
    for c in changes:
        s = URIRef(d.NEW_PROC + c["id"])
        if (s, RDF.type, SKOS.Concept) not in g:
            raise ValueError(f"{c['id']} is not a concept of B6's core")
        if str(g.value(s, SKOS.prefLabel)) != c["label"]:
            raise ValueError(f"{c['id']} is {g.value(s, SKOS.prefLabel)!r} in B6's core, not {c['label']!r}")
        if list(g.objects(s, DCTERMS.source)):
            raise ValueError(f"{c['id']} already cites a source in B6's core; this batch is for those that cite none")
        approved.add(c["id"])
        if c["definition"]:
            g.set((s, SKOS.definition, Literal(c["definition"], lang="en")))
        if c["scope_mode"] == "replace":
            g.remove((s, SKOS.scopeNote, None))
        if c["scope_mode"] in {"replace", "append"}:
            g.add((s, SKOS.scopeNote, Literal(c["scope_note"], lang="en")))
        for key in source_keys(c):
            if key in sources:
                if URIRef(sources[key]["url"]) in before:
                    raise ValueError(f"{key}: {sources[key]['url']} is already in B6's core; cite it by its B5 key")
                approved.add(B5.cite(g, s, sources[key]))
            elif key in earlier:
                cite_existing(g, s, earlier[key]["url"])
            elif key.startswith("https://"):
                cite_existing(g, s, key)
            else:
                raise ValueError(f"{c['id']}: {key!r} is neither a key of sources.csv or B5's, nor a web address")
        g.add((s, SKOS.changeNote, Literal(f"Sources added by batch B7 under {DECISION}.", lang="en")))
    return approved


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B6.build()
    approved |= apply(g, read_changes(), read_sources())
    return g, rows, approved


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    a = ap.parse_args()
    g, rows, approved = build()
    g.serialize(a.out, format="turtle")
    with a.map_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["baseline_iri", "new_iri", "status", "note"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
