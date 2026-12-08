"""Build the Order to Cash public-evidence rewrite on top of the frozen B34 module."""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import io
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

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


# B189 moves these records to Core after the historical Value Stream batches replay.
MOVED_TO_CORE = {"bpmn-2.0.2", "chs-branded-fuels"}

REVIEW_DECISIONS = tuple(f"DSBP-DEC-{n:04d}" for n in range(137, 145))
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
        "The seller starts commercial work on a prospective or agreed sale. Reference-data setup, work on "
        "commercial terms and credit policy, and period close are supporting work that can start separately where it occurs.", datatype=XSD.string,
    ),
    b34.d.DSBP.outcome: Literal(
        "Sales and receivables are accounted for under the applicable rules. Payments received are applied "
        "where possible. Outstanding and unapplied amounts and any open disputes have a recorded status.",
        datatype=XSD.string,
    ),
    SKOS.note: Literal(
        "Evidence class I (interpretation). The grouping of work into stages and the stages' sorting order "
        "are the model's arrangement, not a sequence every sale follows. Public evidence for the linked processes "
        "varies. The Order to Cash review is complete across DSBP-DEC-0137 through DSBP-DEC-0143, as amended by "
        "DSBP-DEC-0144. The Commercial Hydrocarbon Lifecycle review is owed separately. The inherited stage "
        "structure follows DSBP-DEC-0109 and decision pack 2, MV-S-4 and MV-S-6.",
        lang="en",
    ),
}


def update_stream_metadata(module: Graph) -> None:
    for predicate, value in STREAM_METADATA.items():
        old = list(module.objects(ORDER_TO_CASH, predicate))
        if len(old) != 1 or old[0].datatype != value.datatype or old[0].language != value.language:
            raise ValueError(f"{ORDER_TO_CASH}: expected one inherited value of the same type at {predicate}")
        module.set((ORDER_TO_CASH, predicate, value))


def public_sources(module: Graph, core: Graph) -> dict[str, URIRef]:
    # The core already describes the World Fuel Services source.
    if (WFS, RDF.type, DCTERMS.BibliographicResource) not in core:
        raise ValueError("the core's World Fuel Services record is missing")
    urls = {"wfs-refined-products": WFS}
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            if not all(row[field].strip() for field in ("key", "url", "title", "publisher", "version", "passages",
                                                        "access_date")):
                raise ValueError("incomplete public source record")
            key = row["key"]
            address = urlsplit(row["url"])
            if (address.scheme not in {"http", "https"} or not address.hostname
                    or address.hostname.lower() in {"w3id.org", "apqc.org", "www.apqc.org"}):
                raise ValueError(f"{key}: public source URL expected")
            url = URIRef(row["url"])
            if key in urls or url in urls.values() or (url, None, None) in module:
                raise ValueError(f"{key}: duplicate bibliographic record")
            for raw in (row["access_date"], row["issued"]):
                if raw and date.fromisoformat(raw).isoformat() != raw:
                    raise ValueError(f"{key}: expected source dates as YYYY-MM-DD")
            urls[key] = url
            record = {(RDF.type, DCTERMS.BibliographicResource)}
            for predicate, field in (
                (DCTERMS.title, "title"), (DCTERMS.publisher, "publisher"),
                (DCTERMS.hasVersion, "version"), (DCTERMS.description, "passages"),
            ):
                record.add((predicate, Literal(row[field], lang="en")))
            if row["issued"]:
                record.add((DCTERMS.issued, Literal(row["issued"], datatype=XSD.date)))
            record.add((b34.d.DSBP.accessDate, Literal(row["access_date"], datatype=XSD.date)))
            existing_core_record = set(core.predicate_objects(url))
            if existing_core_record and (key not in MOVED_TO_CORE or existing_core_record != record):
                raise ValueError(f"{key}: duplicate bibliographic record")
            for predicate, value in record:
                module.add((url, predicate, value))
    return urls


def rewrite_definitions(module: Graph, urls: dict[str, URIRef]) -> dict[str, dict[str, str]]:
    ns = b34.d.DSBP
    stages = set(module.objects(ORDER_TO_CASH, ns.hasStage))
    stream_terms = stages | {ORDER_TO_CASH} | set(module.objects(ORDER_TO_CASH, ns.usesCapabilityInStream))
    stream_terms |= {process for stage in stages for process in module.objects(stage, ns.hasProcess)}
    terms = {}
    used_sources = set()
    with (HERE / "definitions.csv").open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            term = URIRef(str(b34.d.DSBP) + row["term"])
            if term not in stream_terms:
                raise ValueError(f"{term}: outside the inherited Order to Cash stream")
            initial = row["initial_decision"]
            if initial not in REVIEW_DECISIONS[:-1] or row["decision"] not in {initial, REVIEW_DECISIONS[-1]}:
                raise ValueError(f"{term}: expected its original B57 decision and any applicable amendment")
            source_keys = row["sources"].split()
            if not source_keys or len(source_keys) != len(set(source_keys)) or set(source_keys) - urls.keys():
                raise ValueError(f"{term}: expected distinct known public sources")
            used_sources.update(source_keys)
            definition = Literal(row["definition"], lang="en")
            old = list(module.objects(term, SKOS.definition))
            if str(term) in terms or len(old) != 1 or old[0].language != "en" or not row["definition"].strip():
                raise ValueError(f"{term}: expected one replacement for one inherited English definition")
            if definition == old[0]:
                raise ValueError(f"{term}: the replacement still has the inherited wording")
            terms[str(term)] = row
            module.set((term, SKOS.definition, definition))
            inherited_scope = {REVIEW_CREDIT_SCOPE} if term == REVIEW_CREDIT else set()
            if set(module.objects(term, SKOS.scopeNote)) != inherited_scope or not row["scope_note"].strip():
                raise ValueError(f"{term}: expected a reviewed scope note and no other inherited value")
            module.set((term, SKOS.scopeNote, Literal(row["scope_note"], lang="en")))
            for source_key in source_keys:
                module.add((term, DCTERMS.source, urls[source_key]))
    if set(terms) != {str(term) for term in stream_terms}:
        raise ValueError("the decisions must cover the entire inherited Order to Cash stream")
    if urls.keys() - used_sources:
        raise ValueError(f"unused public sources: {sorted(urls.keys() - used_sources)}")
    return terms


def term_map(baseline: str, changed: dict[str, dict[str, str]]) -> str:
    reader = csv.DictReader(io.StringIO(baseline))
    rows = list(reader)
    mapped = set()
    for row in rows:
        if row["baseline_iri"] == str(b34.OLD_SOURCES[1]):
            row["note"] = ("1.2's internal slides and taxonomy file remain excluded under DSBP-DEC-0109. "
                           "The Order to Cash definitions now cite public evidence under DSBP-DEC-0137 to DSBP-DEC-0144.")
        if row["new_iri"] in changed:
            if row["status"] not in {"retained", "relabeled", "modified"}:
                raise ValueError(f"{row['new_iri']}: unexpected term-map status {row['status']}")
            row["status"] = "modified"
            term = URIRef(row["new_iri"])
            rewrite = changed[str(term)]
            changes = ["public-evidence definition and provenance"]
            if rewrite["scope_note"]:
                changes.append("replaced inherited scope note" if term == REVIEW_CREDIT else "added scope note")
            if term == ORDER_TO_CASH:
                changes.append("rewrote trigger, outcome and evidence note")
            prior = row["note"].removeprefix("kept as 1.2 has it; ")
            decision = rewrite["initial_decision"]
            if decision != rewrite["decision"]:
                decision += f", amended by {rewrite['decision']}"
            current = ", ".join(changes) + f" ({decision})"
            row["note"] = f"{prior}; {current}" if prior else current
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
    sources = public_sources(module, b34.d.load(b34.d.WORKING_CORE))
    changed = rewrite_definitions(module, sources)
    approved = set(below["approved"].splitlines()) | changed.keys()
    approved |= {str(url) for url in sources.values() if url != WFS}
    update_stream_metadata(module)
    module_text = module.serialize(format="turtle")
    manifest = json.loads(below["manifest"])
    manifest["decisions"].extend(decision for decision in REVIEW_DECISIONS if decision not in manifest["decisions"])
    manifest["evidence"] = (
        "Evidence class I. Order to Cash definitions reviewed under VS-3. "
        "Commercial Hydrocarbon Lifecycle definitions still await their public-evidence review. "
        "Each value-stream process realizes retained core processes. Public evidence varies by target."
    )
    manifest["owed"]["definition-review"] = (
        "Review the inherited Commercial Hydrocarbon Lifecycle definitions before release."
    )
    manifest["triples"] = len(module)
    manifest["files"]["value-stream.ttl"] = hashlib.sha256(module_text.encode("utf-8")).hexdigest()
    return {
        "module": module_text,
        "manifest": json.dumps(manifest, indent=2) + "\n",
        "map": term_map(below["map"], changed),
        "approved": "".join(f"{item}\n" for item in sorted(approved)),
        "changelog": below["changelog"] + (
            "- Batch B57 (DSBP-DEC-0137 to DSBP-DEC-0144): Order to Cash definitions and scope use public evidence. "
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
