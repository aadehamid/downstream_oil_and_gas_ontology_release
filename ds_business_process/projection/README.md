# Projection preflight

The reference ontology uses RDF as its master format. The Neo4j projection uses qualified-relation nodes under Rule 4a (DSBP-DEC-0036). Run the projection design checks before preparing a store load.

The [reference profile](reference-profile.json) lists the required ends for each qualified record it checks. The profile uses the exact-one endpoints from the Market Data and Party shapes for series legs, party roles, party relationships and site brand assignments (DSBP-DEC-0177). It also uses the Party and Technical Graph shapes for customer classifications, reported measures and check observations (DSBP-DEC-0182).

The profile reads the object class for `consumes` and `produces` from the pinned Data Product shape. The checker verifies that the active shape targets all subjects of each link and requires an IRI of the expected class. It checks the types already in the RDF graph and leaves the global ranges absent (DSBP-DEC-0186).

Use an assembled bundle with its [staged skill files and receipt](../batches/B71-skill-bundle/README.md). Run this command from the source checkout. Set `preview` to the assembled preview folder.

```sh usage=ds_business_process/batches/B72-release-package-inputs/projection_preflight.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 python ds_business_process/batches/B72-release-package-inputs/projection_preflight.py --release-tree "$preview" --index "$preview/preview-index.json" --profile ds_business_process/projection/reference-profile.json --preview
```

For a reviewed prerelease selection, use its unmarked index and pass `--candidate`. For issued packages, omit both phase flags. The check verifies the package files and skill receipt. It runs the bundled checker against copies of the verified inputs in a temporary directory outside the bundle and source checkout. The version pins come from the index. The command checks that each Turtle graph names the ontology and version in its pin. The command examines files and never opens a store connection.

Exit status 0 means the selected packages pass the projection design rules. Status 1 reports design findings. Status 2 reports invalid inputs or a check that could not run to completion. A passing preflight is required before the projection rehearsal. Inference, Neo4j projection and store comparison are later rehearsal steps.

## Derived projection inputs

Set `authority` to your project's HTTPS authority for the generated identifiers. Set `derived` to a new directory beside the bundle. The RDF store tool assigns identifiers under `/.well-known/genid/` using RDF Dataset Canonicalization. [W3C RDF 1.1, replacing blank nodes with IRIs](https://www.w3.org/TR/rdf11-concepts/#section-skolemization) · [W3C RDF Dataset Canonicalization](https://www.w3.org/TR/rdf-canon/)

```sh usage=ds_business_process/batches/B72-release-package-inputs/projection_preflight.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python ds_business_process/batches/B72-release-package-inputs/projection_preflight.py --release-tree "$preview" --index "$preview/preview-index.json" --profile ds_business_process/projection/reference-profile.json --preview --skolem-authority "$authority" --derived-out "$derived"
```

The command proves that reversing the generated identifiers recovers the source graph. It treats plain strings as `xsd:string` and compares language tags in lowercase. It preserves lexical forms for numbers and other typed values. [RDF 1.1 literal terms](https://www.w3.org/TR/rdf11-concepts/#section-Graph-Literal) It checks the derived graphs with the packaged shapes and records the source and output hashes in `derived-inputs.json`. The manifest records the package phase and the projection design check's exit status. The directory includes the effective `projection-config.json` used for the check and the manifest records its hash. Use status 0 as the gate for projection design readiness.

The [Neo4j JSON Schema](neo4j-spec-schema-1.1.0.json) is the publisher's version 1.1.0, retained byte for byte for offline verification of the future graph specification export. [Neo4j Ontology Graph Specification](https://neo4j.com/docs/ontology-graph-spec/)
