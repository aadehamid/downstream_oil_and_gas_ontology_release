"""Write `fixtures/core-targets-b047fd9.ttl`: the processes batch B51 re-points to, as the core on ds-business-process/1.0
at b047fd9 (PR 121) holds them: notation, label, parent and level. The tests merge it into the working core of batch
B35's branch, whose core predates the processes, so the re-points are tested against the core they will land on.

Run from the repository: `python ds_business_process/batches/B51-kpi-waiting-links/make_fixture.py`. It reads the core
with `git show`, so the commit must be present.
"""
from __future__ import annotations

import csv
import subprocess
from pathlib import Path

import rdflib
from rdflib.namespace import RDF, SKOS

HERE = Path(__file__).resolve().parent
COMMIT = "b047fd902144a479a66669e0d6be1018ffd4b240"
CORE = "ds_business_process/ontology/core/core.ttl"
FIXTURE = HERE / "fixtures" / "core-targets-b047fd9.ttl"
DS = rdflib.Namespace("https://w3id.org/ds-bp/ontology/")
PROC = "https://w3id.org/ds-bp/ontology/process/"


def targets() -> list[str]:
    out = set()
    for name in ("repoints.csv", "held.csv"):
        with (HERE / name).open(newline="", encoding="utf-8") as fh:
            out |= {r["new_process"] for r in csv.DictReader(fh)}
    return sorted(out)


def build(core: rdflib.Graph, ids: list[str]) -> rdflib.Graph:
    g = rdflib.Graph()
    g.bind("skos", SKOS)
    g.bind("dsbp", DS)
    for i in ids:
        s = rdflib.URIRef(PROC + i)
        if (s, SKOS.notation, None) not in core:
            continue  # a held row's process, on a branch not yet merged
        for p in (RDF.type, SKOS.notation, SKOS.prefLabel, SKOS.broader, SKOS.inScheme, DS.taxonomyLevel):
            for o in core.objects(s, p):
                g.add((s, p, o))
    return g


if __name__ == "__main__":
    root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
    text = subprocess.check_output(["git", "show", f"{COMMIT}:{CORE}"], cwd=root)
    core = rdflib.Graph().parse(data=text, format="turtle")
    FIXTURE.parent.mkdir(exist_ok=True)
    FIXTURE.write_text(build(core, targets()).serialize(format="turtle"), encoding="utf-8", newline="\n")
