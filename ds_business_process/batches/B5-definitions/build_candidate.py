"""Batch B5: definitions, scope notes and public sources, applied on top of batch B3, by script, never by hand.

B3's script builds the structure from 1.2 (DSBP-DEC-0045 and 0050); this script takes that result and applies
changes.csv, with the sources in sources.csv. It writes the working core, the migration map and the approved list
(DSBP-DEC-0053), and the tests fail when a committed file differs by one byte from a fresh run.

What a row of changes.csv does, by its `change`:
- rewrite, add: sets the definition (when the row has one) and the scope note, and cites the row's sources;
- scope, reciprocal: changes only the scope note, by `scope_mode` (replace it, or append a sentence);
- sources: changes only the sources, and appends to the scope note when the row has one;
- exclude: the concept leaves the release, with its reason in the migration map.
A row's `editorial_note`, when it has one, is added as a skos:editorialNote: the decision behind a boundary, or work a
later batch will do, which is for the ontology's maintainers rather than its readers. `read_changes` refuses a row
that breaks the rules of its kind (RULES).
Every changed concept loses the predecessor's private workbook as a source (check V6 and DSBP-DEC-0002) and gets a
change note naming this batch's decision.
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0053"
CHANGES = HERE / "changes.csv"
SOURCES = HERE / "sources.csv"
KINDS = {"rewrite", "add", "scope", "reciprocal", "sources", "exclude"}
MODES = {"replace", "append", "none"}


def _load_b3():
    """B3's script and check module, loaded by path, since both batches name their script build_candidate.py."""
    b3 = HERE.parent / "B3-structure"
    sys.path.insert(0, str(b3))
    spec = importlib.util.spec_from_file_location("b3_build_candidate", b3 / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, mod.ce


B3, CE = _load_b3()


DECISION_IDS = re.compile(r"DSBP-DEC-\d{4}(; DSBP-DEC-\d{4})*")
# What each kind of row may carry: whether it needs a definition (True), may not have one (False); whether it needs
# sources; and the scope modes it may use.
RULES = {
    "rewrite": dict(definition=True, sources=True, modes={"replace"}),
    "add": dict(definition=True, sources=True, modes={"replace"}),
    "scope": dict(definition=False, sources=False, modes={"replace", "append"}),
    "reciprocal": dict(definition=False, sources=False, modes={"replace", "append"}),
    "sources": dict(definition=False, sources=True, modes={"append", "none"}),
    "exclude": dict(definition=False, sources=False, modes={"none"}),
}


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
        rule = RULES[r["change"]]
        if bool(r["definition"]) != rule["definition"]:
            raise ValueError(f"{cid}: a {r['change']} row {'needs' if rule['definition'] else 'may not carry'} "
                             f"a definition")
        if bool(source_keys(r)) != rule["sources"]:
            raise ValueError(f"{cid}: a {r['change']} row {'needs' if rule['sources'] else 'may not carry'} sources")
        if r["scope_mode"] not in rule["modes"]:
            raise ValueError(f"{cid}: a {r['change']} row may not use scope mode {r['scope_mode']!r}")
        if (r["scope_mode"] == "none") == bool(r["scope_note"]):
            raise ValueError(f"{cid}: scope mode {r['scope_mode']!r} "
                             f"{'may not carry' if r['scope_mode'] == 'none' else 'needs'} a scope note")
        if not DECISION_IDS.fullmatch(r["decision"]):
            raise ValueError(f"{cid}: decision {r['decision']!r} is not a list of DSBP-DEC IDs")
    return rows


def read_sources(path: Path = SOURCES) -> dict[str, dict]:
    """The source list, refused when two rows share a key or a web address, or a date is not a real one."""
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    keys, urls = [r["key"] for r in rows], [r["url"] for r in rows]
    if len(keys) != len(set(keys)) or len(urls) != len(set(urls)):
        raise ValueError("two sources share a key or a web address")
    for r in rows:
        if not d._is_date(r["access_date"]):
            raise ValueError(f"{r['key']}: access date {r['access_date']!r} is not a date such as 2026-11-28")
        if r["issued"]:
            issued(r["issued"])
    return {r["key"]: r for r in rows}


def source_keys(r: dict) -> list[str]:
    return [k.strip() for k in r["sources"].split(";") if k.strip()]


def issued(text: str) -> Literal:
    """An issue date, typed: a full date as xsd:date, a month (such as ISO 31000's 2018-02) as xsd:gYearMonth.
    Anything else, such as 2026-13 or 2026-02-31, is refused."""
    if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        return Literal(text, datatype=XSD.gYearMonth)
    if d._is_date(text):
        return Literal(text, datatype=XSD.date)
    raise ValueError(f"issue date {text!r} is neither a month (2018-02) nor a date (2018-02-15)")


def build_b3() -> tuple[rdflib.Graph, list[dict], set[str]]:
    baseline, expected = d.load(d.BASELINE_CORE), CE.read_expected()
    g, rows = B3.build(baseline, expected)
    return g, rows, CE.approved_ids(baseline, expected, g, rows)


def cite(g: rdflib.Graph, s: URIRef, src: dict) -> str:
    """Cites src on s, with the facts check V6 asks of a public source; returns the source's IRI for check V3."""
    iri = URIRef(src["url"])
    g.add((s, DCTERMS.source, iri))
    g.set((iri, RDF.type, DCTERMS.BibliographicResource))
    g.set((iri, DCTERMS.title, Literal(src["title"], lang="en")))
    g.set((iri, DCTERMS.publisher, Literal(src["publisher"], lang="en")))
    g.set((iri, DCTERMS.hasVersion, Literal(src["version"], lang="en")))
    if src["issued"]:
        g.set((iri, DCTERMS.issued, issued(src["issued"])))
    g.set((iri, d.DSBP.accessDate, Literal(src["access_date"], datatype=XSD.date)))
    return str(iri)


def apply(g: rdflib.Graph, rows: list[dict], changes: list[dict], sources: dict[str, dict]) -> set[str]:
    """Applies the changes to g and rows in place; returns the IDs this batch changes, in old local IDs (check V3)."""
    new_to_old = {r["new_iri"]: d.local_id(r["baseline_iri"]) for r in rows if r["new_iri"] and r["baseline_iri"]}
    approved = set()
    for c in changes:
        s = URIRef(d.NEW_PROC + c["id"])
        if (s, RDF.type, SKOS.Concept) not in g:
            raise ValueError(f"{c['id']} is not a concept of the B3 core")
        if str(g.value(s, SKOS.prefLabel)) != c["label"]:
            raise ValueError(f"{c['id']} is {g.value(s, SKOS.prefLabel)!r} in the B3 core, not {c['label']!r}")
        approved.add(new_to_old.get(str(s), c["id"]))
        if c["change"] == "exclude":
            g.remove((s, None, None))
            g.remove((None, None, s))
            for r in rows:
                if r["new_iri"] == str(s):
                    r.update(new_iri="", status="excluded", note=f"{c['decision']}: {c['evidence']}")
            continue
        if c["definition"]:
            g.set((s, SKOS.definition, Literal(c["definition"], lang="en")))
        if c["scope_mode"] == "replace":
            g.remove((s, SKOS.scopeNote, None))
            g.add((s, SKOS.scopeNote, Literal(c["scope_note"], lang="en")))
        elif c["scope_mode"] == "append":
            g.add((s, SKOS.scopeNote, Literal(c["scope_note"], lang="en")))
        if c["editorial_note"]:
            g.add((s, SKOS.editorialNote, Literal(c["editorial_note"], lang="en")))
        for src in list(g.objects(s, DCTERMS.source)):
            if d.INTERNAL_SOURCE.search(str(src)):
                g.remove((s, DCTERMS.source, src))
        for key in source_keys(c):
            approved.add(cite(g, s, sources[key]))
        g.add((s, SKOS.changeNote, Literal(f"Revised by batch B5 under {DECISION} ({c['decision']}).", lang="en")))
    return approved


def declare_access_date(g: rdflib.Graph, sources: dict[str, dict]) -> set[str]:
    """Declares dsbp:accessDate, which Dublin Core lacks (validation/README.md), the first time a batch uses it.

    It is an annotation property, as Dublin Core's own terms are when an OWL file uses them: it says something about
    a cited source, not about the domain. That also keeps it out of the reasoner's sight (check V8). HermiT reasons
    only over the OWL 2 datatype map, which has no xsd:date, so a datatype property with that range stops it."""
    p = d.DSBP.accessDate
    g.add((p, RDF.type, OWL.AnnotationProperty))
    g.add((p, RDFS.label, Literal("access date", lang="en")))
    g.add((p, SKOS.definition, Literal("The day on which a cited source was last opened and found to hold what it "
                                       "is cited for, so that a reader of the ontology can judge how current the "
                                       "citation is and when to check it again.", lang="en")))
    g.add((p, SKOS.scopeNote, Literal("ISO 690 calls it the date of citation. Dublin Core has no term for it, so "
                                      "this ontology defines one. Its value is an xsd:date, such as 2026-11-28 "
                                      "(check V6).", lang="en")))
    g.add((p, RDFS.isDefinedBy, URIRef(str(d.DSBP).rstrip("/"))))
    return {str(p), cite(g, p, sources["iso-690"])}


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = build_b3()
    sources = read_sources()
    approved |= apply(g, rows, read_changes(), sources)
    approved |= declare_access_date(g, sources)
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
