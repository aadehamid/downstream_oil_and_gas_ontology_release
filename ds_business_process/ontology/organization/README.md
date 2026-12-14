# organization: role types and responsibility

The Organization module defines organization role types and the terms for assigning responsibility to a Core process. A responsibility assignment names the process, the role and a RACI level: Responsible, Accountable, Consulted or Informed. A role type describes a function that an organization can use in its own design. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/organization`, which the manifest marks as provisional, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names one dependency, core. Its manifest lists the competency queries for question 60. The [regression cases](../../regression/cases.json) also use the module for other questions.

Accountable means that a role answers for the process outcome. The applicable procedure establishes who signs off. A control record names the controlling and controlled entities, the source and the date the source describes. It includes an ownership share when the source supports that share for those entities and that date. [Organization evidence and decisions](../../batches/B186-organization-evidence/README.md)

The reference graph lists the role types and their public sources. The module has no typical process assignments yet. The [owed list](../../batches/B31-organization-module/owed-raci.csv) records them as outstanding. Until those assignments land, use the role type query to inspect coverage. Use a company's own assignment graph to answer who is accountable in that company. Load it with Organization and Core.

## Files and checks

| File | What |
|---|---|
| [organization.ttl](organization.ttl) | Read the role types, control relationships and responsibility assignment terms. |
| [organization-shapes.ttl](organization-shapes.ttl) | Validate records with Core loaded. |
| [manifest.json](manifest.json) | Check dependencies, questions and pending decisions. |
| [mappings.sssom.tsv](mappings.sssom.tsv) | Eight SSSOM rows that match local role types to O*NET occupation identifiers. |
| [CHANGELOG.md](CHANGELOG.md) | The working change log since the predecessor's organization module. It still has its pre-release heading and does not list every later decision. |
| README.md | This page. The HTML builder makes README.html from it. |

The [Organization migration batch](../../batches/B31-organization-module/README.md) traces the generalized roles, evidence and worked RACI tests.

[Question 60a](../../regression/queries/q60a-role-types.rq) returns each role type with its label and source, and its `skos:closeMatch` where one is recorded.

## Responsibility queries

| Query | Result |
|---|---|
| [Question 3a](../../regression/queries/q03a-raci.rq) | Lists the process, RACI level and named role of each assignment whose process has a taxonomy level. |
| [Question 3b](../../regression/queries/q03b-assignments-resolve.rq) | Finds assignments whose process has no taxonomy level, whose role has no label, or whose process is a structural anchor. |
| [Question 4a](../../regression/queries/q04a-no-accountable.rq) | Lists processes with a taxonomy level that are not deprecated, are not structural anchors and have no accountable assignment. |
| [Question 4b](../../regression/queries/q04b-raci-has-accountable.rq) | Lists processes that have an assignment but no accountable one. |
| [Question 5](../../regression/queries/q05-roles.rq) | Lists the named roles assigned to each process. |

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest. The [change log](CHANGELOG.md) in this folder is the working draft. It does not list every decision applied before the release. The manifest lists the decision IDs.
