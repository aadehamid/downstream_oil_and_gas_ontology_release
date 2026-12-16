# core: the process tree

The core module defines the downstream business processes: each process's stable identifier, label, definition, place in the hierarchy, relationships, lifecycle status and sources. Its terms use the namespace `https://w3id.org/ds-bp/ontology/`, and each process has an IRI under `https://w3id.org/ds-bp/ontology/process/`. The tree has two top concepts, Downstream Operations (DSBP-P-000676) and Enabling Functions (DSBP-P-000677). Core depends on no other module, and each of the other 12 module manifests names core as a dependency. The regression's `core` case runs competency questions 1, 2, 8 and 18 against Core alone. It also runs two Core checks. [q38c](../../regression/queries/q38c-same-name-processes.rq) asks which current or former English names more than one active Core process has used. [q40b](../../regression/queries/q40b-core-definition-gaps.rq) asks which active named members of the Core scheme lack an English definition. [Module guide](../MODULES.md) · [Competency regression](../../regression/README.md)

Start here to find a process and its identifier. Follow that identifier into the other modules to reach a measure, a responsibility, a system capability or a value-stream step. The [process map export](../../process-authority/downstream_process_map.json) lists the same processes for readers who do not query RDF. The process ID map, in the migration records that stay with the release owner ([why](../../README.md#change-the-ontology)), pairs each predecessor process IRI with its new identifier, or records why the process was excluded.

## Files

| File | What |
|---|---|
| [core.ttl](core.ttl) | The process tree: 622 SKOS concepts under the `process/` path, with their code lists, relationship vocabulary and cited sources. |
| [core-shapes.ttl](core-shapes.ttl) | 24 SHACL node shapes. Each shape's name says what it checks, such as `ProcessIdentifiers`, `LifecycleStatus` and `RelationshipEnds`. |
| [mappings.sssom.tsv](mappings.sssom.tsv) | Four SSSOM rows that relate Core processes to IOF process classes with `skos:relatedMatch`, accepted under DSBP-DEC-0330. [Mapping checks](../../batches/B198-approved-integration-iof/README.md) |
| README.md | This page. The HTML builder makes README.html from it. |

Batch B3 set the process structure and the new identifiers. Later batches added definitions, evidence and relationships. [Process structure batch](../../batches/B3-structure/README.md)

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. Core has no working manifest in this folder, and the ontology header in core.ttl still carries the predecessor's version, 2.4.0. The package assembly gives Core its release identity: see the [package assembly](../../batches/B72-release-package-inputs/README.md) and the [Core release metadata](../../batches/B70-core-release-shapes/README.md).
