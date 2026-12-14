# transport-mode: how product moves

The transport-mode module classifies the methods that move crude oil and petroleum products, and places Core processes in them. Its code list has five values: Pipeline, Marine, Rail, Truck and Terminal Transfer, the transfer between methods at a terminal. A process carries a mode only when its work is specific to that method or transfer. A process's children do not inherit the placement. Its ontology IRI is `https://w3id.org/ds-bp/ontology/modules/transport-mode`, which the manifest marks as provisional, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names three dependencies: core for the processes, and organization and party for public source records. The manifest lists no competency question for this module. The regression loads it in the four cases that test the whole reference. The `crude-gathering-boundaries` case also names it, and its [query](../../regression/queries/q120-crude-gathering-boundaries.rq) reads the module's graph. [Module guide](../MODULES.md) · [Competency regression](../../regression/README.md)

The module stands beside the office lanes. A lane says which office performs a process. A transport mode says which method of transportation the process is specific to. It is a new module with no predecessor in the 1.2 baseline, so it has no migration map. [Lane module](../lane/README.md)

## Files

| File | What |
|---|---|
| [transport-mode.ttl](transport-mode.ttl) | The `transportMode` property, the five modes with their definitions and public sources, and 13 placements of Core processes. |
| [transport-mode-shapes.ttl](transport-mode-shapes.ttl) | Three SHACL node shapes. A placement must use a value from the transport modes code list, each mode must sit in that list only, and a placed process must be a labelled process in Core's hierarchy. |
| [manifest.json](manifest.json) | The version, ontology IRI, dependencies, decision IDs, evidence summary and file hashes. |
| README.md | This page. The HTML builder makes README.html from it. |

Batch B46 built the module from public evidence. The manifest records 12 tier 1 sources and 20 quoted passages in that batch's evidence file. [Transport mode batch](../../batches/B46-transport-lanes/README.md) · [Decision register](../../registers/decision-register.md)

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest.
