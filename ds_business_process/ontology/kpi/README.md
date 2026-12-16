# kpi: measure definitions

The KPI module defines measures and the processes they describe or inform. A measure's nature describes what it measures. Its roles show how people use it. A measure can serve several roles. The typical KPI role identifies a candidate that can track an objective. An organization selects its own KPI, owner and target. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/kpi`, which the manifest marks as provisional, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names two dependencies, core and party. Its manifest lists the competency queries for questions 13, 27, 28, 29, 32, 33, 34, 77 and 79. The [regression cases](../../regression/cases.json) also use the module for other questions. [Measurement evidence and predecessor trace](../../research/measurement-and-market-evidence.md)

Use the measure's identifier to join it to other modules. Follow `isMeasureOf` to the primary Core process. Follow `informsProcess` to other processes that use it. The [link decision ledger](../../batches/B51-kpi-waiting-links/link-results.csv) records which waiting links the migration re-pointed to a new Core process. For the four links the owner declined, it records that the link stayed on its existing Core process.

## Files and checks

| File | What |
|---|---|
| [kpi.ttl](kpi.ttl) | Read measure definitions, relationships, code lists and sources. |
| [kpi-shapes.ttl](kpi-shapes.ttl) | Validate measure records and their components. Load the dependencies listed in the manifest. |
| [manifest.json](manifest.json) | Find the working dependencies and competency queries. |
| [mappings.sssom.tsv](mappings.sssom.tsv) | Two SSSOM rows that associate KPI classes with KPIOnto 2.0.0 classes as metadata only, approved in DSBP-DEC-0332. |
| [CHANGELOG.md](CHANGELOG.md) | The working change log since the predecessor's kpi module. It still has its pre-release heading and does not list every later decision. |
| README.md | This page. The HTML builder makes README.html from it. |

The migration records, which stay with the release owner ([why](../../README.md#change-the-ontology)), hold two KPI maps. The Measure identifier map pairs a measure key with its `DSBP-M` notation and IRI. It ends at DSBP-M-000175, so it does not cover the later measures in kpi.ttl. The term map pairs each predecessor KPI term with its new IRI or the reason it left. The [Measure build](../../batches/B35-kpi-module/README.md) gives the construction rules and source checks for the measure definitions. The [Process link build](../../batches/B51-kpi-waiting-links/README.md) shows how the working module applies the approved process link decisions.

Use the [primary process query](../../regression/queries/q33b-measure-of-process.rq) to inspect process coverage. Use the [component query](../../regression/queries/q34b-measure-components.rq) to inspect the measures that make up a calculation.

## Construction and population

Read the construction kind to distinguish a base measure, an aggregate, a ratio or a derived measure. Component records name other measures and their roles, such as numerator and denominator. A published formula belongs with its cited source. Use the unit and additivity when deciding whether values can be rolled up across a reporting dimension.

A population record states what the cited publication includes, excludes or both. Read the scope and source with the boundary. For example, the EIA refiner acquisition cost tables include transportation and other fees paid by the refiner and exclude crude oil bought for the Strategic Petroleum Reserve. That boundary applies to those tables. The [population query](../../regression/queries/q28-measure-population.rq) asks what each cited boundary states the measure includes or excludes. An absent population record leaves that boundary unspecified.

## Record types in projection

The classification, component, public formula and population links each name their record type through an RDFS range. The source graph can carry these records without asserting their types. The existing shapes check the linked records by their fields. A projection that labels the records by class uses the inferred types (DSBP-DEC-0184). [RDFS range](https://www.w3.org/TR/rdf-schema/#ch_range)

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest. The [change log](CHANGELOG.md) in this folder is the working draft. It does not list every decision applied before the release. The manifest's decision list is also incomplete. The [decision register](../../registers/decision-register.md) holds every decision.
