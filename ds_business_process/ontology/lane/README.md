# lane: the office lanes

The Lane module classifies selected commercial processes by the office function that performs the work. It defines four lanes: Front Office, Middle Office, Operations and Back Office. A process can carry at most one office lane. An unassigned process has no placement in this module. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/lane`, which the manifest marks as provisional, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names one dependency, core. Its manifest lists the competency queries for question 9. The [regression cases](../../regression/cases.json) also use the module for other questions.

## Files and checks

| File | What |
|---|---|
| [lane.ttl](lane.ttl) | Read the lane definitions and placements. Follow each process IRI into Core. |
| [lane-shapes.ttl](lane-shapes.ttl) | Validate the lane codes and process placements with Core loaded. |
| [manifest.json](manifest.json) | Find the dependency and competency queries. |
| README.md | This page. The HTML builder makes README.html from it. |

The [Lane migration batch](../../batches/B29-lane-module/README.md) traces the placements, evidence and build inputs from the predecessor.

[Question 9a](../../regression/queries/q09a-lane-processes.rq) lists the placed processes by lane. [Question 9b](../../regression/queries/q09b-thin-lanes.rq) counts placements in each lane, with the smallest counts first.

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest.
