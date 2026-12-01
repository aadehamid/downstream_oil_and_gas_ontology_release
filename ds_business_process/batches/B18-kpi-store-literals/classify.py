"""Batch B18: the literals of the core that use "KPI Store" for the KPI governance of 1.2's measurement rule
(DSBP-DEC-0089).

B17's description introduces the predecessor once, as "KPI Store 1.2", called "1.2". The core's other literals that
say "KPI Store" use it for the product's own KPI governance, the route that 1.2's playbook states as its
measurement/KPI rule: process metrics are evidence-layer, and candidate KPIs become enterprise KPIs only through the
KPI Store (Enterprise Measurement Catalog, Candidate KPI Register, Enterprise KPI Catalog). None of them names the
predecessor as a past model, so none can say "1.2" instead. The core does hold "enterprise KPI governance (KPI Store
workstream)" and "(KPI Store)" on DSBP-P-000545, and "KPI workstream" 36 times, but those name the governance or the
workstream that owns it, while "KPI Store" names the thing KPIs route through, so a swap would change the claims, and
none is replaced. The batch changes no text of the core. It writes `kpi-store-literals.csv`, one row per
literal, so that a later batch, the one that migrates the KPI Store (GOAL.md, done line 5), finds them all.

Usage: classify.py CORE_TTL [--out kpi-store-literals.csv]
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef

TERM = "KPI Store"
CORE_IRI = URIRef("https://w3id.org/mpc/ontology/modules/core")
HEADER = ["id", "field", "occurrences"]


def local(iri: rdflib.term.Node) -> str:
    text = str(iri)
    return text.rsplit("#", 1)[-1].rsplit("/", 1)[-1]


def rows(core: Path) -> list[list[str]]:
    """One row per literal that says "KPI Store", leaving out the core's description, which names KPI Store 1.2."""
    g = rdflib.Graph()
    g.parse(core)
    found = []
    for s, p, o in g:
        if not isinstance(o, Literal) or TERM not in str(o):
            continue
        if s == CORE_IRI:
            continue
        found.append([local(s), local(p), str(str(o).count(TERM))])
    return sorted(found)


def write(core: Path) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(HEADER)
    w.writerows(rows(core))
    return out.getvalue()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("core", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    text = write(a.core)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
