"""Batch B6: 1.2's cited sources, each checked at its web address, applied on top of batch B5 by script.

B5's script builds the core from B3's result (DSBP-DEC-0053); this script takes that result and applies
register.csv (DSBP-DEC-0054). It writes the working core, the migration map and the approved list, and the tests fail
when a committed file differs by one byte from a fresh run (DSBP-DEC-0050).

What a row of register.csv does, by its `disposition`:
- verified, verified-paywalled, corrected: the source's web address, opened on its access date, becomes the source's
  IRI, with the title, publisher, version and issue date as the page shows them, and the access date. Every citation
  of 1.2's minted source IRI moves to it, and the minted node leaves.
- partial: the same move, but the page is a hub or catalogue for the work, not the work, so the node gets no access
  date (the date the page was read goes in its comment): check V6 refuses it for any new or changed definition until
  someone reads the work itself.
- unverified: the same move, with no access date, since the page could not be read.
1.2's use limits on each moved source (its dcterms:rights notes) move to the new node unchanged.
- not-found: nothing changes; 1.2's minted node stays until a public copy is found. (Note of 2026-12-01: batch B21,
  DSBP-DEC-0092, moves both nodes to `https://w3id.org/ds-bp/ontology/source/`; they are still the minted records,
  with no public copy.)
The private Step 3c workbook leaves every concept that cites it (DSBP-DEC-0002, check V6), and its node leaves too.
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, XSD

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0054"
REGISTER = HERE / "register.csv"
OLD_SOURCE = "https://w3id.org/mpc/ontology/source/"
WORKBOOK = URIRef(OLD_SOURCE + "step3c-definition-workbook")
READ = {"verified", "verified-paywalled", "corrected"}  # the work itself was read: the node gets its access date
MOVES = READ | {"partial", "unverified"}
DISPOSITIONS = MOVES | {"not-found"}


def _load_b5():
    """B5's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location("b5_build_candidate", HERE.parent / "B5-definitions" / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B5 = _load_b5()


def read_register(path: Path = REGISTER) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        if r["disposition"] not in DISPOSITIONS:
            raise ValueError(f"{r['id']}: unknown disposition {r['disposition']!r}")
        if r["disposition"] not in MOVES:
            continue
        if (r["disposition"] == "unverified") == bool(r["access_date"]):
            raise ValueError(f"{r['id']}: an unverified source has no access date, and every other moved one has one")
        if r["access_date"] and not d._is_date(r["access_date"]):
            raise ValueError(f"{r['id']}: access date {r['access_date']!r} is not a date")
        for field in ("title", "publisher") + (("version",) if r["disposition"] in READ else ()):
            if not r[field].strip():
                raise ValueError(f"{r['id']}: a {r['disposition']} source needs a {field}")
        if not r["url"].startswith(("https://", "http://")) or r["url"].startswith(OLD_SOURCE):
            raise ValueError(f"{r['id']}: {r['url']!r} is not a public web address")
        if r["issued"]:
            issued(r["issued"], r["id"])
    urls = [r["url"] for r in rows if r["disposition"] in MOVES]
    if len(urls) != len(set(urls)):
        raise ValueError("two sources in the register share a web address")
    return rows


def apply(g: rdflib.Graph, register: list[dict]) -> set[str]:
    """Applies the register and drops the workbook, in place; returns what check V3 must approve."""
    approved = set()
    for r in register:
        old = URIRef(OLD_SOURCE + r["id"])
        if (old, RDF.type, DCTERMS.BibliographicResource) not in g:
            raise ValueError(f"{r['id']} is not a source of the B5 core")
        if r["disposition"] not in MOVES:
            continue
        new = URIRef(r["url"])
        if (new, None, None) in g:
            raise ValueError(f"{r['id']}: {new} is already in the core")
        rights = list(g.objects(old, DCTERMS.rights))
        for s in list(g.subjects(DCTERMS.source, old)):
            g.remove((s, DCTERMS.source, old))
            g.add((s, DCTERMS.source, new))
            approved.add(d.local_id(str(s)) if str(s).startswith(d.NEW_PROC) else str(s))
        g.remove((old, None, None))
        approved |= {str(old), str(new)}
        g.add((new, RDF.type, DCTERMS.BibliographicResource))
        g.add((new, DCTERMS.title, Literal(r["title"], lang="en")))
        g.add((new, DCTERMS.publisher, Literal(r["publisher"], lang="en")))
        if r["version"]:
            g.add((new, DCTERMS.hasVersion, Literal(r["version"], lang="en")))
        if r["issued"]:
            g.add((new, DCTERMS.issued, issued(r["issued"], r["id"])))
        if r["disposition"] in READ:
            g.add((new, d.DSBP.accessDate, Literal(r["access_date"], datatype=XSD.date)))
        note = r["note"]
        if r["disposition"] == "partial":
            note = f"{note.rstrip('.')}. The page was read on {r['access_date']}; the work itself was not."
        if note:
            g.add((new, rdflib.RDFS.comment, Literal(note, lang="en")))
        for o in rights:
            g.add((new, DCTERMS.rights, o))
    for s in list(g.subjects(DCTERMS.source, WORKBOOK)):
        g.remove((s, DCTERMS.source, WORKBOOK))
        approved.add(d.local_id(str(s)) if str(s).startswith(d.NEW_PROC) else str(s))
    g.remove((WORKBOOK, None, None))
    approved.add(str(WORKBOOK))
    return approved


def issued(text: str, where: str = "") -> Literal:
    """A year as xsd:gYear, a month as xsd:gYearMonth, a full date as xsd:date."""
    if re.fullmatch(r"\d{4}", text):
        return Literal(text, datatype=XSD.gYear)
    if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        return Literal(text, datatype=XSD.gYearMonth)
    if d._is_date(text):
        return Literal(text, datatype=XSD.date)
    raise ValueError(f"{where}: issued {text!r} is neither a year, a month nor a date")


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B5.build()
    approved |= apply(g, read_register())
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
