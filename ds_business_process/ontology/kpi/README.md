# KPI module

The KPI module defines measures and the processes they describe or inform. A measure's nature describes what it measures. Its roles show how people use it. A measure can serve several roles. The typical KPI role identifies a candidate that can track an objective. An organization selects its own KPI, owner and target. [Measurement evidence and predecessor trace](../../research/measurement-and-market-evidence.md)

Use the measure's identifier to join it to other modules. Follow `isMeasureOf` to the primary Core process. Follow `informsProcess` to other processes that use it. The [link decision ledger](../../batches/B51-kpi-waiting-links/link-results.csv) records how the migration resolved or withheld individual links.

## Construction and population

Read the construction kind to distinguish a base measure, an aggregate, a ratio or a derived measure. Component records name other measures and their roles, such as numerator and denominator. A published formula belongs with its cited source. Use the unit and additivity when deciding whether values can be rolled up across a reporting dimension.

A population record states what the cited publication includes, excludes or both. Read the scope and source with the boundary. For example, the EIA refiner acquisition cost tables include transportation and other fees paid by the refiner and exclude crude oil bought for the Strategic Petroleum Reserve. That boundary applies to those tables. The [population query](../../regression/queries/q28-measure-population.rq) returns the measure identifier, source and recorded boundaries. An absent population record leaves that boundary unspecified.

## Record types in projection

The classification, component, public formula and population links each name their record type through an RDFS range. The source graph can carry these records without asserting their types. The existing shapes check the linked records by their fields. A projection that labels the records by class uses the inferred types (DSBP-DEC-0184). [RDFS range](https://www.w3.org/TR/rdf-schema/#ch_range)

## Files and checks

| File | Use |
|---|---|
| [kpi.ttl](kpi.ttl) | Read measure definitions, relationships, code lists and sources. |
| [kpi-shapes.ttl](kpi-shapes.ttl) | Validate measure records and their components. Load the dependencies listed in the manifest. |
| [manifest.json](manifest.json) | Find the working dependencies and competency queries. |
| [Measure identifier map](../../migration/kpi-measure-ids.csv) | Trace predecessor measure identifiers. |
| [Measure build](../../batches/B35-kpi-module/README.md) | Read the construction rules and source checks for the measure definitions. |
| [Process link build](../../batches/B51-kpi-waiting-links/README.md) | Read how the working module applies the approved process link decisions. |

Use the [primary process query](../../regression/queries/q33b-measure-of-process.rq) to inspect process coverage. Use the [component query](../../regression/queries/q34b-measure-components.rq) to inspect the measures that make up a calculation.
