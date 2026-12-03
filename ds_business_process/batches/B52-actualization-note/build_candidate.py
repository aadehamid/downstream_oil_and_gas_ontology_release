"""Batch B52: a scope note on actualization in the lane module (DSBP-DEC-0132).

The owner kept DSBP-P-000295, Record Actual Quantities on Trades, in the operations lane, so batch B29's placement
does not move. Batch B29 is frozen, so this build step runs B29's build() unchanged and adds one triple to the lane
module: a skos:scopeNote on the operations lane, saying that the CCRO white paper (2002) lists actualization among the
back office's functions and that, by the owner's choice, operations enters the actual quantities and settlement uses
them. It then writes the module and its manifest, with the module's new hash, its triple count and this decision.
B29's other outputs (shapes, maps, approved list, files map, queries and answers) are unchanged and stay B29's.

Its test compares the two written files with a fresh run, byte for byte (DSBP-DEC-0050), taking that comparison over
from B29's test for these two files.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import rdflib
from rdflib import Literal
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
BELOW = HERE.parent / "B29-lane-module" / "build_candidate.py"

_spec = importlib.util.spec_from_file_location("b29_build_candidate", BELOW)
b29 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b29)
d = b29.d

DECISION = "DSBP-DEC-0132"
OPERATIONS = b29.new_iri(b29.OLD_NS["lane/operations"])
NOTE = ("The cited white paper of the Committee of Chief Risk Officers (2002) lists actualization among the back "
        "office's functions (Section I, 3.3, and Section II, 1.4.1). DSBP-P-000295, Record Actual Quantities on Trades, "
        "stays in this lane by the owner's choice recorded in DSBP-DEC-0132: operations enters the actual quantities "
        "on the trades, and settlement (Settlements & Accounting, DSBP-P-000305, in the back office lane) uses them.")
OUT = {k: b29.OUT[k] for k in ("module", "manifest")}


def add_note(module_text: str) -> rdflib.Graph:
    g = rdflib.Graph()
    g.parse(data=module_text, format="turtle")
    if (OPERATIONS, None, None) not in g:
        raise ValueError(f"{OPERATIONS}: not in B29's module")
    if list(g.triples((None, SKOS.scopeNote, None))):
        raise ValueError("B29's module already holds a scope note")
    g.add((OPERATIONS, SKOS.scopeNote, Literal(NOTE, lang="en")))
    return g


def manifest(b29_manifest: str, module_text: bytes, triples: int) -> str:
    """B29's manifest with the module's new hash and triple count, and this decision after B29's."""
    data = json.loads(b29_manifest)
    data["decisions"] = data["decisions"] + [DECISION]
    data["triples"] = triples
    data["files"][f"{b29.MODULE}.ttl"] = hashlib.sha256(module_text).hexdigest()
    return json.dumps(data, indent=2, sort_keys=False) + "\n"


def build() -> dict:
    """The two outputs this batch changes, as the text written to their paths."""
    below = b29.build()
    g = add_note(below["module"])
    module_text = g.serialize(format="turtle").encode("utf-8")
    return {"module": module_text.decode("utf-8"), "manifest": manifest(below["manifest"], module_text, len(g))}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path,
                    help="write the outputs under this folder, by their paths under ds_business_process/, instead of "
                         "in place (the test's fresh run)")
    a = ap.parse_args()
    paths = OUT if a.out_dir is None else {k: a.out_dir / p.relative_to(DSBP_ROOT) for k, p in OUT.items()}
    b29.write(build(), paths)
