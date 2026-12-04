"""Build the Order to Cash public-evidence rewrite on top of the frozen B34 module."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
BELOW = HERE.parent / "B34-value-stream-module" / "build_candidate.py"

spec = importlib.util.spec_from_file_location("b57_b34_build_candidate", BELOW)
b34 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b34)

OUT = {key: b34.OUT[key] for key in ("module", "manifest", "map", "approved", "changelog")}
WFS = URIRef(
    "https://www.worldfuel.com/wp-content/uploads/2026/09/"
    "202609_GSD_OTH_NAM_PDF_land-refined-products-north-america-general-terms-and-conditions.pdf"
)


ORDER_TO_CASH = URIRef(str(b34.d.DSBP) + "stream/order-to-cash")
REVIEW_CREDIT = URIRef(str(b34.d.DSBP) + "value-stream-process/otc-review-credit-limit-risk-code")
REVIEW_CREDIT_SCOPE = Literal(
    "Realizes Establish Credit Limit & Risk Code (DSBP-P-000620), whose scope includes periodic and event-triggered "
    "reviews of the limit and risk code (1.2's decision of 2026-10-23). Monitor Credit Against Limit (DSBP-P-000621) "
    "watches exposure against a limit and does not revise it.",
    lang="en",
)
STREAM_METADATA = {
    b34.d.DSBP.trigger: Literal(
        "The seller starts commercial work on a prospective or agreed sale. Reference-data setup and "
        "period-close work can start separately.", datatype=XSD.string,
    ),
    b34.d.DSBP.outcome: Literal(
        "Sales and receivables are accounted for under the applicable rules. Payments received are applied "
        "where possible. Outstanding and unapplied amounts and any open disputes have a recorded status.",
        datatype=XSD.string,
    ),
    SKOS.note: Literal(
        "Evidence class I (interpretation). The grouping of work into stages and the stages' sorting order "
        "are the model's arrangement, not a sequence every sale follows. Public evidence for the linked processes "
        "varies. VS-3 reviewed the inherited Order to Cash definitions under DSBP-DEC-0143.",
        lang="en",
    ),
}


def update_stream_metadata(module: Graph) -> None:
    for predicate, value in STREAM_METADATA.items():
        old = list(module.objects(ORDER_TO_CASH, predicate))
        if len(old) != 1 or old[0].datatype != value.datatype or old[0].language != value.language:
            raise ValueError(f"{ORDER_TO_CASH}: expected one inherited value of the same type at {predicate}")
        module.set((ORDER_TO_CASH, predicate, value))


def public_sources(module: Graph) -> dict[str, URIRef]:
    # The core already describes the World Fuel Services source.
    urls = {"wfs-refined-products": WFS}
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            url = URIRef(row["url"])
            key = row["key"]
            if key in urls or url in urls.values() or (url, None, None) in module:
                raise ValueError(f"{key}: duplicate bibliographic record")
            urls[key] = url
            module.add((url, RDF.type, DCTERMS.BibliographicResource))
            for predicate, field in (
                (DCTERMS.title, "title"), (DCTERMS.publisher, "publisher"),
                (DCTERMS.hasVersion, "version"), (DCTERMS.description, "passages"),
            ):
                module.add((url, predicate, Literal(row[field], lang="en")))
            if row["issued"]:
                module.add((url, DCTERMS.issued, Literal(row["issued"], datatype=XSD.date)))
            module.add((url, b34.d.DSBP.accessDate, Literal(row["access_date"], datatype=XSD.date)))
    return urls


def rewrite_definitions(module: Graph, urls: dict[str, URIRef]) -> dict[str, str]:
    terms = {}
    with (HERE / "definitions.csv").open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            term = URIRef(str(b34.d.DSBP) + row["term"])
            definition = Literal(row["definition"], lang="en")
            old = list(module.objects(term, SKOS.definition))
            if str(term) in terms or len(old) != 1 or old[0].language != "en" or not row["definition"].strip():
                raise ValueError(f"{term}: expected one replacement for one inherited English definition")
            if definition == old[0]:
                raise ValueError(f"{term}: the replacement still has the inherited wording")
            terms[str(term)] = row["decision"]
            module.set((term, SKOS.definition, definition))
            if row["scope_note"]:
                inherited_scope = {REVIEW_CREDIT_SCOPE} if term == REVIEW_CREDIT else set()
                if set(module.objects(term, SKOS.scopeNote)) != inherited_scope:
                    raise ValueError(f"{term}: unexpected inherited scope note")
                module.set((term, SKOS.scopeNote, Literal(row["scope_note"], lang="en")))
            for source_key in row["sources"].split():
                module.add((term, DCTERMS.source, urls[source_key]))
    return terms


def term_map(baseline: str, changed: dict[str, str]) -> str:
    reader = csv.DictReader(io.StringIO(baseline))
    rows = list(reader)
    mapped = set()
    for row in rows:
        if row["new_iri"] in changed:
            if row["status"] not in {"retained", "relabeled", "modified"}:
                raise ValueError(f"{row['new_iri']}: unexpected term-map status {row['status']}")
            row["status"] = "modified"
            decision = changed[row["new_iri"]]
            row["note"] += f"; public-evidence definition and provenance ({decision})"
            mapped.add(row["new_iri"])
    if mapped != changed.keys():
        raise ValueError(f"rewritten terms missing from the inherited map: {sorted(changed.keys() - mapped)}")
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=reader.fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def build() -> dict[str, str]:
    below = b34.build()
    module = Graph().parse(data=below["module"], format="turtle")
    sources = public_sources(module)
    changed = rewrite_definitions(module, sources)
    approved = set(below["approved"].splitlines()) | changed.keys()
    approved |= {str(url) for url in sources.values() if url != WFS}
    update_stream_metadata(module)
    module_text = module.serialize(format="turtle")
    manifest = json.loads(below["manifest"])
    manifest["decisions"].extend(sorted(set(changed.values())))
    manifest["triples"] = len(module)
    manifest["files"]["value-stream.ttl"] = hashlib.sha256(module_text.encode("utf-8")).hexdigest()
    return {
        "module": module_text,
        "manifest": json.dumps(manifest, indent=2) + "\n",
        "map": term_map(below["map"], changed),
        "approved": "".join(f"{item}\n" for item in sorted(approved)),
        "changelog": below["changelog"] + (
            "- Batch B57 (DSBP-DEC-0137 to DSBP-DEC-0143): Order to Cash definitions and scope use public evidence. "
            "The model retains the existing terms and links. "
            "See `batches/B57-order-to-cash/README.md`.\n"
        ),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, help="write the module and manifest under this folder")
    args = parser.parse_args()
    paths = OUT if args.out_dir is None else {
        key: args.out_dir / path.relative_to(DSBP_ROOT) for key, path in OUT.items()
    }
    b34.write(build(), paths)
