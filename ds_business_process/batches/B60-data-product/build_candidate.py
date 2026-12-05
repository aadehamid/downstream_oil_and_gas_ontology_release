"""Write the data product profile manifest and its legacy term map."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from rdflib import Graph, RDF, URIRef
from rdflib.namespace import OWL

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
MODULE = PROJECT / "ontology" / "data-product"
BASELINE = "business_architecture/ontology/releases/data-product/1.2.0/data-product.ttl"


def manifest() -> dict:
    ontology = MODULE / "data-product.ttl"
    shapes = MODULE / "data-product-shapes.ttl"
    graph = Graph().parse(ontology, format="turtle")
    iri = URIRef("https://w3id.org/ds-bp/ontology/modules/data-product")
    if set(graph.subjects(RDF.type, OWL.Ontology)) != {iri}:
        raise ValueError("The profile must declare exactly its own ontology IRI.")
    return {
        "module": "data-product",
        "version": "1.0.0",
        "release_candidate": True,
        "released": False,
        "ontology_iri": str(iri),
        "ontology_iri_status": "provisional pending the release namespace decision",
        "requires": {
            "core": {
                "path": "ds_business_process/ontology/core/core.ttl",
                "version": "the working core",
                "purpose": "Core process identifiers and the source access-date property.",
            },
        },
        "baseline": {"module": "data-product", "version": "1.2.0", "path": BASELINE},
        "proposed_decisions": ["DSBP-DEC-0153"],
        "owed": {
            "owner": [
                "Adopt the named DPROD beta for this profile.",
                "Approve the file map's company portfolio and pricing exclusions.",
            ],
            "value-stream": [
                "Update the production and consumption property declarations for both process placements.",
            ],
            "package": ["README.html", "CHANGELOG.md", "catalog.ttl", "data-product.jsonld"],
        },
        "questions": {
            "7": ["q07a-process-data-products", "q07b-no-owning-process"],
            "59": ["q59a-declared-input-status-domain"],
        },
        "reference_vocabulary": {
            "version_iri": "https://www.omg.org/spec/DPROD/2026-06-01/",
            "status": "1.0 beta 2",
        },
        "triples": len(graph),
        "approved_by": None,
        "files": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (shapes, ontology)
        },
    }


def build(destination: Path) -> None:
    manifest_path = destination / "ontology" / "data-product" / "manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest(), indent=2) + "\n", encoding="utf-8")
    term_map = destination / "migration" / "data-product-term-map.csv"
    term_map.parent.mkdir(parents=True, exist_ok=True)
    with (HERE / "dispositions.csv").open(encoding="utf-8", newline="") as source, term_map.open(
        "w", encoding="utf-8", newline=""
    ) as target:
        rows = csv.DictReader(source)
        columns = ("baseline_iri", "new_iri", "status", "note", "reference_successor")
        output = csv.DictWriter(target, fieldnames=columns, lineterminator="\n")
        output.writeheader()
        for row in rows:
            output.writerow({
                "baseline_iri": row["baseline_iri"],
                "new_iri": "",
                "status": "excluded",
                "note": row["reason"],
                "reference_successor": row["reference_successor"],
            })
        with (HERE / "source-dispositions.csv").open(encoding="utf-8", newline="") as sources:
            output.writerows(csv.DictReader(sources))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=PROJECT)
    build(parser.parse_args().out_dir)
