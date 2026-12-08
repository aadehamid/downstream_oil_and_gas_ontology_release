"""Replay two approved external affairs processes from the frozen working Core."""

import argparse
from pathlib import Path
import runpy
import subprocess

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = "1ba6c7900e7f4b2ed3749455578b81a047954c7d"
CORE = "ds_business_process/ontology/core/core.ttl"
APPROVED = "ds_business_process/migration/core-approved.txt"
TERMS = Namespace("https://w3id.org/ds-bp/ontology/process/")
PARENT = TERMS["DSBP-P-000681"]
ADDITIONS = ("DSBP-P-000901", "DSBP-P-000902")
BOUNDARIES = {
    "DSBP-P-000738": "Manage Government and Industry Relations handles policy consultation and ongoing relationships with government and industry representatives.",
    "DSBP-P-000531": "Manage Public Communications handles enterprise statements and media inquiries about the organization.",
    "DSBP-P-000479": "Manage Public Communications prepares approved enterprise statements and responds to media inquiries.",
    "DSBP-P-000539": "Manage Public Communications handles external enterprise statements and media inquiries.",
}


def read_base(path):
    return subprocess.run(
        ["git", "show", f"{BASE}:{path}"], cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout


def build():
    graph = Graph().parse(data=read_base(CORE), format="turtle")
    approved = set(read_base(APPROVED).splitlines())
    reuse = HERE.parent / "B129-petrochemical-production" / "build_candidate.py"
    apply_additions = runpy.run_path(str(reuse))["apply_process_additions"]
    approved = apply_additions(graph, approved, HERE, ADDITIONS, PARENT)
    for identifier, text in BOUNDARIES.items():
        if not any(graph.objects(TERMS[identifier], SKOS.prefLabel)):
            raise ValueError(f"Expected the reviewed boundary process {identifier}.")
        graph.add((TERMS[identifier], SKOS.scopeNote, Literal(text, lang="en")))
    return graph, approved


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--approved-out", type=Path, required=True)
    args = parser.parse_args()
    graph, approved = build()
    args.out.write_text(graph.serialize(format="turtle").rstrip() + "\n")
    args.approved_out.write_text("".join(f"{item}\n" for item in sorted(approved)))
