# integration: placement and source rules

The integration module holds the rules that apply across modules. It defines what kind of claim a placement link makes, how a review adopts a definition source, where a term's official wording is published, and the four evidence tiers that set the review order for sources. Its ontology IRI is `https://w3id.org/ds-bp/ontology/modules/integration`, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names five dependencies: core, kpi, lane, market-data and value-stream. Its two guides use competency questions 7, 37, 38, 40 and 44.

## Files

| File | What |
|---|---|
| [integration.ttl](integration.ttl) | The vocabulary: the adopted-source decision, the evidence tier and its rank, the official wording link, the placement kind annotation, and two code lists. The process placement kinds are owning process and context. The evidence tiers are the four listed in the authority guide. |
| [integration-shapes.ttl](integration-shapes.ttl) | 12 SHACL node shapes. They check tier assignments, source decisions, official wording links and the placement claims on measures, products and value-stream steps. |
| [manifest.json](manifest.json) | The version, ontology IRI, dependencies and file hashes. |
| [authority.md](authority.md) (and authority.html) | How a reviewer reads a definition source, records the chosen source and its publication, and checks what an answer can claim. |
| [placement.md](placement.md) (and placement.html) | How to read each kind of placement claim, and the saved answers that check them. |
| README.md | This page. The HTML builder makes README.html from it. |

Batch B63 recovered the working ontology and shapes from the verified 12-module preview and holds the module's checks. Batch B198 records what happened to each predecessor Integration term: 9 have successors and 24 were excluded. [Integration checks](../../batches/B63-integration/README.md) · [Integration term trace](../../batches/B198-approved-integration-iof/README.md)

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest.
