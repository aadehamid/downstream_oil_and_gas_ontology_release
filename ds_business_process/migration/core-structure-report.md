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

## Verified predecessor taxonomy

The two archived Step 3 taxonomy files contain the same graph bytes.
The archived report counts below were checked against that graph.
The Core process map records a disposition for each of its process IRIs.

| Archived Step 3 measure | Count |
|---|---:|
| Process concepts | 683 |
| Triples | 14496 |
| Direct parent links | 681 |
| Processes with a notation | 669 |
| Processes with a definition | 680 |
| Untagged prose literals | 0 |
| Roots | 2 |
| Workbook-approved processes | 503 |
| Workbook alternative labels | 317 |
| Workbook APQC references | 500 |
| Blocked processes | 1 |
| Retired processes | 1 |

## Archived inputs

Protected source commit: `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0`.

| Source path | Bytes | SHA-256 |
|---|---:|---|
| `business_architecture/ontology/step4/baseline/step2-identity-map.json` | 269501 | `915653d6bc0017156bc267b17c537fd7955e4bdad8b27e6a04a062209952658a` |
| `business_architecture/ontology/build/output/step2-identity-map.json` | 276737 | `d9466cce768a4dd29df6fc6ee81bc5c589e5b5e5ddb5b77faaca64108e62f091` |
| `business_architecture/ontology/build/output/step2-identity-report.md` | 3617 | `c0e83860726d966d3568f6defc9ec19b9f021e766c5a7c31051da3343452722d` |
| `business_architecture/ontology/build/output/step3-taxonomy.ttl` | 1940237 | `f72289fd0af828f2653c9a47733ceb68859731a7bf2661ec2bc40c820a593489` |
| `business_architecture/ontology/step4/baseline/step3-taxonomy.ttl` | 1940237 | `f72289fd0af828f2653c9a47733ceb68859731a7bf2661ec2bc40c820a593489` |
| `business_architecture/ontology/build/output/step3-taxonomy-report.md` | 3307 | `2a6018be14b261d327ef5782b7976f44e3fd4a616e7738bc39506160522e49b7` |
| `business_architecture/ontology/build/step2-identity-map.py` | 6840 | `1d03f861f844cb87197c7579c8512d163ef95ce6555ca9de88b81bbed04e30be` |
| `business_architecture/ontology/build/step3-skos-taxonomy.py` | 27291 | `92ffae83d4a61b50f9d1d696f86def7117941f77b071f0c234272064bd7d3147` |
| `business_architecture/ontology/release/frozen/b75fd991e243-downstream_process_map.json` | 412430 | `a727129925ec96a232d654ba233f9f29a7c4aba22cea4cc74e712cdf4b03a2d2` |
| `business_architecture/ontology/build/output/step3b-adoptions.json` | 631 | `037377e94b38e4d88c4ea2120b20b3542a49eec14297b22ebdefed45766ebd37` |
| `business_architecture/ontology/build/output/step3c-definition-authoring-workbook.xlsx` | 469492 | `6ed0d99b802b069090ee3c94bd04643dc1b4f7ae77b6a41829f43a814924ea35` |

Every process ID in the current tree comes from the Core notation.
The exports use the IRI to connect a process across modules.
[Process map export](../process-authority/downstream_process_map.json)

## Taxonomy

| Working Core measure | Count |
| --- | ---: |
| Triples | 18029 |
| Process concepts | 617 |
| Active processes | 617 |
| Deprecated process concepts | 0 |
| Roots | 2 |
| Asserted direct parent links on active processes | 615 |
| Active processes with a notation | 617 |
| Active processes with a definition | 617 |
| Active processes with an alternative label | 230 |

Roots

- Downstream Operations (`DSBP-P-000676`)
- Enabling Functions (`DSBP-P-000677`)

The [Core checks](../validation/README.md) verify identity and hierarchy.
The [coverage register](../registers/coverage.md) records the remaining work on definitions and evidence.
