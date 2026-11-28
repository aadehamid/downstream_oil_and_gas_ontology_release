"""Batch B6: 1.2's cited sources, each checked at its web address, applied on top of batch B5 by script.

B5's script builds the core from B3's result (DSBP-DEC-0053); this script takes that result and applies
register.csv (DSBP-DEC-0054). It writes the working core, the migration map and the approved list, and the tests fail
when a committed file differs by one byte from a fresh run (DSBP-DEC-0050).

What a row of register.csv does, by its `disposition`:
- verified, verified-paywalled, corrected, partial: the source's web address, opened on its access date, becomes the
  source's IRI, with the title, publisher, version and issue date as the page shows them. Every citation of 1.2's
  minted source IRI moves to it, and the minted node leaves.
- unverified: the same move, but with no access date, since the page could not be read: check V6 then refuses the
  source for any new or changed definition until someone reads it.
- not-found: nothing changes; 1.2's minted node stays until a public copy is found.
The private Step 3c workbook leaves every concept that cites it (DSBP-DEC-0002, check V6), and its node leaves too.
"""
from __future__ import annotations

import csv
import importlib.util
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
MOVES = {"verified", "verified-paywalled", "corrected", "partial", "unverified"}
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
        if r["disposition"] in MOVES and (r["disposition"] == "unverified") == bool(r["access_date"]):
            raise ValueError(f"{r['id']}: an unverified source has no access date, and every other moved one has one")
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
        for s in list(g.subjects(DCTERMS.source, old)):
            g.remove((s, DCTERMS.source, old))
            g.add((s, DCTERMS.source, new))
            approved.add(d.local_id(str(s)) if str(s).startswith(d.NEW_PROC) else str(s))
        g.remove((old, None, None))
        approved |= {str(old), str(new)}
        g.add((new, RDF.type, DCTERMS.BibliographicResource))
        g.add((new, DCTERMS.title, Literal(r["title"], lang="en")))
        g.add((new, DCTERMS.publisher, Literal(r["publisher"], lang="en")))
        g.add((new, DCTERMS.hasVersion, Literal(r["version"], lang="en")))
        if r["issued"]:
            g.add((new, DCTERMS.issued, issued(r["issued"])))
        if r["access_date"]:
            g.add((new, d.DSBP.accessDate, Literal(r["access_date"], datatype=XSD.date)))
        if r["note"]:
            g.add((new, rdflib.RDFS.comment, Literal(r["note"], lang="en")))
    for s in list(g.subjects(DCTERMS.source, WORKBOOK)):
        g.remove((s, DCTERMS.source, WORKBOOK))
        approved.add(d.local_id(str(s)) if str(s).startswith(d.NEW_PROC) else str(s))
    g.remove((WORKBOOK, None, None))
    approved.add(str(WORKBOOK))
    return approved


def issued(text: str) -> Literal:
    """A year as xsd:gYear, a month as xsd:gYearMonth, a full date as xsd:date."""
    kind = {4: XSD.gYear, 7: XSD.gYearMonth, 10: XSD.date}[len(text)]
    return Literal(text, datatype=kind)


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
