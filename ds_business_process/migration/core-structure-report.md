# Core identity and taxonomy

This report describes working Core and the dispositions of predecessor process identities.
The Core process map links each predecessor identity to its disposition.
[Core process map](core-process-map.csv) · [Working Core](../ontology/core/core.ttl)

## Process identity

| Predecessor disposition | Processes |
| --- | ---: |
| Retained | 475 |
| Relabeled | 19 |
| Modified | 31 |
| Deprecated | 0 |
| Excluded | 182 |
| Total | 707 |

## Verified predecessor snapshots

The earlier Step 2 snapshot retains 683 process IRIs in the curated predecessor map.
The curated map adds 24 identities and assigns notations to 4 existing identities.
Those assignments preserve the earlier process IRIs and hierarchy.
The current migration map records one disposition for every curated identity.

| Identity count | Earlier snapshot | Curated snapshot |
|---|---:|---:|
| Processes | 683 | 707 |
| Processes with a notation | 669 | 697 |
| Processes with a generated identifier | 14 | 10 |
| Deprecated processes | 1 | 1 |

Every process ID in the current tree comes from the Core notation.
The exports use the IRI to connect a process across modules.
[Process map export](../process-authority/downstream_process_map.json)

## Taxonomy

| Working Core measure | Count |
| --- | ---: |
| Triples | 17114 |
| Process concepts | 605 |
| Active processes | 605 |
| Deprecated process concepts | 0 |
| Roots | 2 |
| Asserted direct parent links on active processes | 603 |
| Active processes with a notation | 605 |
| Active processes with a definition | 605 |
| Active processes with an alternative label | 230 |

Roots

- Downstream Operations (`DSBP-P-000676`)
- Enabling Functions (`DSBP-P-000677`)

The [Core checks](../validation/README.md) verify identity and hierarchy.
The [coverage register](../registers/coverage.md) records the remaining work on definitions and evidence.
