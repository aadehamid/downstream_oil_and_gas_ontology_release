"""Batch B41 (C6): new Human Resources and Information Technology processes, applied on top of batch B37 by script
(DSBP-DEC-0116). It was built on batch B28 and chained on B37, the last core batch before it in merge order, when
it was integrated.

The balance sweep found Human Resources and Information Technology with no process below their L1, though SEC rules
and the refiners' annual reports name the work (wave 1, COMBINED.md, rows 11 to 18). The owner chose to add the ready
rows (card of 2026-12-02 02:19 UTC, "Add the 29 ready ones now"). This batch adds the 8 ready rows of C6: five L2
processes under Human Resources, one L2 under Information Technology and its two L3 parts. Rows 19 and 20, under
Legal & External Affairs, were Near and are not built.

expected-changes.csv holds the additions as a declarative list, in batch B3's columns (`key`, `baseline_id`, `change`,
`new_label`, `new_parent`, `expected_level`, `decision`, `evidence`, `draft_definition`) and two more: `scope_note`
and `sources`. Each row's `change` is `new`. `new_parent` is a process of the core by its neutral ID, or another row
of the file as `NEW:<key>`. `sources` lists the row's sources, separated by `;`: a key of this batch's sources.csv (a
source new to the core), a key of an earlier batch's sources.csv, or the web address of a source already in the core
whose work was read (it has an access date).

Each new concept gets the next neutral ID of this batch's reserved range, DSBP-P-000780 to DSBP-P-000794, in the
file's order, so that batches built in parallel never take the same number (the integrator's ID ranges, 2026-12-02
02:27 UTC) and the numbers stay the same whichever batch this one is chained on; its notation is that ID; it joins its parent's scheme; its level is
its parent's plus one. The script refuses a row whose parent is missing, whose level is not its parent's plus one,
whose label another concept already has, whose ID the core already holds or that falls outside the range, or that cites
no source or a source whose work was not read.

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map and the
removals list. The maps and the removals list are B37's: a new concept has no 1.2 predecessor, so no map row. The
approved list gains the new IDs and the new sources' web addresses (check V3). Its test fails when a written file
differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0116"
CHANGES = HERE / "expected-changes.csv"
SOURCES = HERE / "sources.csv"
B3_COLUMNS = ["key", "baseline_id", "change", "new_label", "new_parent", "expected_level", "decision", "evidence",
              "draft_definition"]
COLUMNS = B3_COLUMNS + ["scope_note", "sources"]
ID = re.compile(r"DSBP-P-(\d{6})")
RANGE = (780, 794)  # this batch's reserved neutral IDs, first and last


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PREVIOUS = _load("b37_build_candidate", "B37-core-c2-processes")
B5 = _load("b5_build_candidate", "B5-definitions")
MAP_COLUMNS = PREVIOUS.MAP_COLUMNS


def source_keys(r: dict) -> list[str]:
    return [k.strip() for k in r["sources"].split(";") if k.strip()]


def read_changes(path: Path = CHANGES) -> list[dict]:
    """The additions, refused when a row breaks the file's rules, so that a typo cannot be applied silently."""
    with path.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name}: the columns must be {COLUMNS}")
        rows = list(reader)
    keys = [r["key"] for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("two rows share a key")
    for r in rows:
        k = r["key"]
        if r["change"] != "new" or r["baseline_id"]:
            raise ValueError(f"{k}: this batch only adds concepts (change `new`, no baseline ID)")
        if r["decision"] != DECISION:
            raise ValueError(f"{k}: the decision must be {DECISION}")
        for col in ("new_label", "new_parent", "expected_level", "evidence", "draft_definition", "scope_note"):
            if not r[col].strip():
                raise ValueError(f"{k}: {col} is blank")
        if not source_keys(r):
            raise ValueError(f"{k}: a row needs at least one source")
        parent = r["new_parent"]
        if parent.startswith("NEW:"):
            if parent[4:] not in keys[:keys.index(k)]:
                raise ValueError(f"{k}: its parent {parent} is not an earlier row")
        elif not ID.fullmatch(parent):
            raise ValueError(f"{k}: its parent {parent!r} is neither a neutral ID nor NEW:<key>")
    return rows


def read_sources(path: Path = SOURCES) -> dict[str, dict]:
    """This batch's new sources, refused as B5 refuses its own (a shared key or web address, or a date that is not
    one), and when a key is also an earlier batch's, since a key must name one source only."""
    sources = B5.read_sources(path)
    shared = sorted(set(sources) & set(earlier_sources()))
    if shared:
        raise ValueError(f"{', '.join(shared)}: a key of this batch's sources.csv is also an earlier batch's")
    return sources


def earlier_sources() -> dict[str, dict]:
    """Every earlier batch's sources.csv, by key; an earlier batch's key names its web address."""
    out = {}
    for path in sorted(HERE.parent.glob("B*/sources.csv")):
        if path.parent == HERE:
            continue
        with path.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if "key" in r and "url" in r:
                    out.setdefault(r["key"], r)
    return out


def cite_existing(g: rdflib.Graph, s: URIRef, url: str) -> None:
    """Cites a source already in the core, as it is; refused unless it is there and its work was read."""
    iri = URIRef(url)
    if (iri, RDF.type, DCTERMS.BibliographicResource) not in g:
        raise ValueError(f"{url} is neither a key of this batch's sources.csv nor a source of the core")
    if g.value(iri, d.DSBP.accessDate) is None:
        raise ValueError(f"{url} has no access date in the core, so its work was not read (check V6)")
    g.add((s, DCTERMS.source, iri))


def numbers(g: rdflib.Graph, count: int) -> list[int]:
    """The first ``count`` numbers of the reserved range. Refused when they do not fit in it, or when the core already
    holds one of them as a concept."""
    first, last = RANGE
    if count > last - first + 1:
        raise ValueError(f"{count} new concepts do not fit in the reserved range {first} to {last}")
    taken = [n for n in range(first, first + count)
             if (URIRef(f"{d.NEW_PROC}DSBP-P-{n:06d}"), None, None) in g]
    if taken:
        raise ValueError(f"the core already holds DSBP-P-{taken[0]:06d}, which this batch's range reserves")
    return list(range(first, first + count))


def apply(g: rdflib.Graph, changes: list[dict], sources: dict[str, dict]) -> tuple[set[str], list[dict]]:
    """Adds the rows' concepts to g in place. Returns what check V3 must approve (the new IDs and the new sources'
    web addresses) and a table of the new concepts: key, ID, label, parent ID and level."""
    earlier = earlier_sources()
    before = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    labels = {str(o) for s in g.subjects(RDF.type, SKOS.Concept) for o in g.objects(s, SKOS.prefLabel)}
    reserved = iter(numbers(g, len(changes)))
    nodes: dict[str, URIRef] = {}
    approved, table = set(), []
    for r in changes:
        parent = nodes.get(r["new_parent"][4:]) if r["new_parent"].startswith("NEW:") else \
            URIRef(d.NEW_PROC + r["new_parent"])
        if parent not in d.processes(g):
            raise ValueError(f"{r['key']}: its parent {r['new_parent']} is not a process of the core")
        level = d.level(g, parent) + 1
        if int(r["expected_level"]) != level:
            raise ValueError(f"{r['key']}: expected level {r['expected_level']}, but its parent is at {level - 1}")
        if r["new_label"] in labels:
            raise ValueError(f"{r['key']}: another concept is already labelled {r['new_label']!r}")
        labels.add(r["new_label"])
        ident = f"DSBP-P-{next(reserved):06d}"
        s = URIRef(d.NEW_PROC + ident)
        nodes[r["key"]] = s
        g.add((s, RDF.type, SKOS.Concept))
        g.add((s, SKOS.prefLabel, Literal(r["new_label"], lang="en")))
        g.add((s, SKOS.definition, Literal(r["draft_definition"], lang="en")))
        g.add((s, SKOS.scopeNote, Literal(r["scope_note"], lang="en")))
        g.add((s, SKOS.broader, parent))
        g.add((s, SKOS.notation, Literal(ident)))
        g.add((s, d.DSBP.taxonomyLevel, Literal(level)))
        for scheme in g.objects(parent, SKOS.inScheme):
            g.add((s, SKOS.inScheme, scheme))
        g.add((s, SKOS.changeNote, Literal(f"Added by batch B41 under {DECISION}.", lang="en")))
        for key in source_keys(r):
            if key in sources:
                if URIRef(sources[key]["url"]) in before:
                    raise ValueError(f"{key}: {sources[key]['url']} is already in the core; cite it by its earlier key")
                approved.add(B5.cite(g, s, sources[key]))
            elif key in earlier:
                cite_existing(g, s, earlier[key]["url"])
            elif key.startswith("https://"):
                cite_existing(g, s, key)
            else:
                raise ValueError(f"{r['key']}: {key!r} is neither a source key nor a web address")
        approved.add(ident)
        table.append({"key": r["key"], "id": ident, "label": r["new_label"], "parent": d.local_id(str(parent)),
                      "level": level})
    return approved, table


def build() -> tuple:
    """B37's core with this batch's concepts added, B37's maps and removals list, and B37's approved list with the new
    IDs and sources added. The last item is the table of the new concepts."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = PREVIOUS.build()
    added, table = apply(g, read_changes(), read_sources())
    return g, rows, approved | added, term_rows, source_rows, fact_rows, removals, table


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
    # The removals are check V7's. This batch removes none, so the list and its header are B37's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
