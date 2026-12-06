# Verify feedstock sources and process-move traces

The publisher's overview of HM 32 explicitly excludes the storage and handling of crude oil. This batch removes the citation from three crude and feedstock entries. [Energy Institute HM 32, third edition, Overview](https://www.energyinst.org/technical/publications/topics/hydrocarbon-management/hm-32.-guide-to-hydrocarbon-management-at-petroleum-product-marketing-and-distribution-terminals)

In Plan Feedstock Arrival, the IMO and Singapore Refining Company documents support berth and cargo coordination before arrival. Core cites the January 2021 edition. The January 2023 edition corroborates the practice and describes the crude jetty and requests estimated arrival time, vessel dimensions, manifold information and cargo quantities. [Singapore Refining Company, Berth Regulations, January 2023, MSP-5.04.03 and MSP-5.05.04](https://src.com.sg/wp-content/uploads/2023/01/SRCBerthRegulations2023.pdf)

The three operator disclosures corroborate physical purchasing and supply continuity in Crude/Feed Supply Management. EIA-810 Part 5 supports measured custody stocks in Manage Feedstock Inventory within the form's reporting scope. The Petrobras paper remains a research example for a projected shortage. [Source scope and passages](../../research/module-coverage-review.md#cross-company-evidence-for-supply-and-stock-positions)

The removed statements record the earlier citation and editorial wording. The added change notes name the evidence policy in DSBP-DEC-0002. Core keeps the process names, definitions and hierarchy from B90.

The parent-trace table records four approved moves that were missing their migration notes. Each row identifies the old and current process by IRI and requires the prior note before applying its replacement. The existing direct-parent tests compare all 11 changes with the frozen process map and current Core. [Parent trace tests](../B78-core-structure-regression/README.md)

B91 runs after B90. Its test builds Core and six migration files in a temporary directory and compares every byte with the recorded B91 snapshot. B92 builds the working files. B90 still replays the dispatch snapshot.
