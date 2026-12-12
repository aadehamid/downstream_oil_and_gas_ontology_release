# Source register

The sources DS_Business_Process lists and cites, in one place. `build_source_register.py` writes this page and `sources.csv` from the lists below and the working release, the core and the modules after it; edit those lists, never this page. Its test fails when the register is stale, or when the working release cites a source that no list holds.

The [source log](source-log.csv) lists the records with a source citation in the working release. Each record keeps its aliases, bibliographic fields, status and any verification flag.

Use [Core source trace](core-source-trace.csv) to find the Core process IDs that cite or compare a source. The relation column separates source statements from comparisons. A source statement carries the register's status and any flag. An APQC element comparison can lack a source key because the survey register inventories those elements.

978 rows. The working release cites 852 of them. A row's count of citations is the number of terms and records that link to it through `dcterms:source`. The ontology records comparisons, such as the ASCM shipping references, through `dcterms:references`. The standards-by-module rows follow the survey register. APQC's process elements, which the core links as a crosswalk by `dcterms:references`, are counted in the survey register, not here.

| Listed in | Rows |
|---|---|
| `batches/B101-innovation-planning-evidence/sources.csv` | 2 |
| `batches/B103-market-sensing-evidence/sources.csv` | 2 |
| `batches/B108-regulatory-credit-evidence/sources.csv` | 2 |
| `batches/B121-argus-crude-differentials/sources.csv` | 4 |
| `batches/B122-differential-price-trace/sources.csv` | 3 |
| `batches/B123-chicago-biofuel-prices/sources.csv` | 4 |
| `batches/B124-biofuel-financial-price-definitions/sources.csv` | 4 |
| `batches/B125-credit-and-ngl-price-scopes/sources.csv` | 6 |
| `batches/B126-refined-price-trace/sources.csv` | 2 |
| `batches/B129-petrochemical-production/sources.csv` | 4 |
| `batches/B135-business-process-excellence/sources.csv` | 3 |
| `batches/B140-lubricants-manufacturing/sources.csv` | 6 |
| `batches/B151-enterprise-risk/sources.csv` | 4 |
| `batches/B154-lubricants-sourcing-evidence/sources.csv` | 6 |
| `batches/B158-internal-marketing-definition/sources.csv` | 3 |
| `batches/B159-domain-register-evidence/sources.csv` | 1 |
| `batches/B160-nomination-timing/sources.csv` | 2 |
| `batches/B161-external-affairs/sources.csv` | 7 |
| `batches/B162-procurement-transactions/sources.csv` | 7 |
| `batches/B164-strategic-opportunities/sources.csv` | 1 |
| `batches/B165-supplier-payables/sources.csv` | 1 |
| `batches/B166-it-delivery-and-support/sources.csv` | 4 |
| `batches/B169-refinery-scheduling-definition/sources.csv` | 3 |
| `batches/B170-power-trading/sources.csv` | 7 |
| `batches/B171-ngl-fractionation/sources.csv` | 5 |
| `batches/B172-public-incident-updates/sources.csv` | 3 |
| `batches/B173-it-strategy-and-architecture/sources.csv` | 3 |
| `batches/B174-market-sensing-definition/sources.csv` | 1 |
| `batches/B175-product-development-parent/sources.csv` | 3 |
| `batches/B177-value-stream-structure/sources.csv` | 1 |
| `batches/B178-kpi-property-evidence/sources.csv` | 2 |
| `batches/B179-office-tool-evidence/sources.csv` | 1 |
| `batches/B180-party-identity-details/sources.csv` | 4 |
| `batches/B182-safety-reporting-boundaries/sources.csv` | 1 |
| `batches/B183-finance-energy-statistics/sources.csv` | 4 |
| `batches/B184-core-relationship-bibliography/sources.csv` | 3 |
| `batches/B185-party-transfer-roles/sources.csv` | 1 |
| `batches/B186-organization-evidence/sources.csv` | 4 |
| `batches/B187-party-context-evidence/sources.csv` | 4 |
| `batches/B189-core-definition-evidence/sources.csv` | 4 |
| `batches/B190-party-classification-evidence/sources.csv` | 1 |
| `batches/B191-core-party-reference-evidence/sources.csv` | 7 |
| `batches/B192-party-commercial-evidence/sources.csv` | 4 |
| `batches/B193-lane-kpi-evidence/sources.csv` | 1 |
| `batches/B195-lane-classification-scope/sources.csv` | 1 |
| `batches/B196-renewable-fuel-transfer-evidence/sources.csv` | 2 |
| `batches/B197-coverage-boundaries/sources.csv` | 1 |
| `batches/B199-kpi-mapping-rehearsal/sources.csv` | 1 |
| `batches/B200-refinery-plan-approval-boundary/sources.csv` | 2 |
| `batches/B201-workforce-reporting-evidence/sources.csv` | 1 |
| `batches/B202-process-excellence-peer-evidence/sources.csv` | 3 |
| `batches/B203-refinery-qudt-units/sources.csv` | 4 |
| `batches/B204-refinery-throughput-rollup/sources.csv` | 1 |
| `batches/B205-ethanol-qudt-units/sources.csv` | 5 |
| `batches/B206-international-air-water-waste/sources.csv` | 3 |
| `batches/B207-international-safety-and-spills/sources.csv` | 4 |
| `batches/B208-mandatory-oil-stockholding/sources.csv` | 6 |
| `batches/B209-effluent-measures/sources.csv` | 2 |
| `batches/B210-party-code-citations/sources.csv` | 1 |
| `batches/B211-party-address-citations/sources.csv` | 4 |
| `batches/B212-grease-manufacturing/sources.csv` | 4 |
| `batches/B214-party-transaction-definitions/sources.csv` | 8 |
| `batches/B215-commercial-deal-context/sources.csv` | 3 |
| `batches/B216-party-agreement-definitions/sources.csv` | 5 |
| `batches/B218-trading-accounting-domain/sources.csv` | 2 |
| `batches/B219-business-domain-evidence/sources.csv` | 2 |
| `batches/B220-finance-domain-evidence/sources.csv` | 1 |
| `batches/B221-aviation-fuel-production-examples/sources.csv` | 3 |
| `batches/B222-distribution-allocation-evidence/sources.csv` | 2 |
| `batches/B223-process-cadence-evidence/sources.csv` | 2 |
| `batches/B224-regional-plan-release-evidence/sources.csv` | 3 |
| `batches/B225-party-role-definitions/sources.csv` | 2 |
| `batches/B226-planning-level-evidence/sources.csv` | 1 |
| `batches/B228-operating-mode-evidence/sources.csv` | 1 |
| `batches/B229-financial-reporting-scope/sources.csv` | 4 |
| `batches/B230-enterprise-trading-risk/sources.csv` | 1 |
| `batches/B231-party-tax-identifier/sources.csv` | 2 |
| `batches/B232-party-industry-code/sources.csv` | 2 |
| `batches/B233-enterprise-tax/sources.csv` | 7 |
| `batches/B234-party-offboarding/sources.csv` | 2 |
| `batches/B235-enterprise-tax-peer-evidence/sources.csv` | 1 |
| `batches/B236-energy-reporting-standard/sources.csv` | 1 |
| `batches/B238-party-identifier-split/sources.csv` | 4 |
| `batches/B239-party-relationship-scope/sources.csv` | 2 |
| `batches/B24-relationships/sources.csv` | 4 |
| `batches/B240-continuous-operating-mode/sources.csv` | 6 |
| `batches/B241-value-stream-measure-placements/sources.csv` | 3 |
| `batches/B242-system-application-kind/sources.csv` | 2 |
| `batches/B243-party-legacy-identifier/sources.csv` | 3 |
| `batches/B244-measure-relationship-vocabulary/sources.csv` | 3 |
| `batches/B245-workforce-reporting-scope/sources.csv` | 1 |
| `batches/B246-process-kind-cadence/sources.csv` | 1 |
| `batches/B247-publisher-version-evidence/sources.csv` | 27 |
| `batches/B248-crude-gathering/sources.csv` | 2 |
| `batches/B249-evidence-rank-definition/sources.csv` | 1 |
| `batches/B25-relationships-2/sources.csv` | 4 |
| `batches/B251-refinery-material-movements/sources.csv` | 3 |
| `batches/B252-refinery-utility-systems/sources.csv` | 2 |
| `batches/B256-engine-oil-qualification/sources.csv` | 2 |
| `batches/B257-petroleum-specialty-manufacturing/sources.csv` | 4 |
| `batches/B258-petrochemical-feedstock-sourcing/sources.csv` | 2 |
| `batches/B259-it-data-governance/sources.csv` | 2 |
| `batches/B26-relationship-vocabulary/sources.csv` | 2 |
| `batches/B260-forecourt-market-sensing/sources.csv` | 1 |
| `batches/B262-research-partner-scope/sources.csv` | 3 |
| `batches/B263-collaboration-agreement-authority/sources.csv` | 3 |
| `batches/B265-base-oil-production-measure/sources.csv` | 1 |
| `batches/B266-ethylene-production-measure/sources.csv` | 3 |
| `batches/B267-placement-standards-evidence/sources.csv` | 9 |
| `batches/B29-lane-module/sources.csv` | 1 |
| `batches/B30-system-module/sources.csv` | 13 |
| `batches/B31-organization-module/sources.csv` | 12 |
| `batches/B32-party-module/sources.csv` | 12 |
| `batches/B33-market-data-module/sources.csv` | 38 |
| `batches/B34-value-stream-module/sources.csv` | 3 |
| `batches/B35-kpi-module/sources.csv` | 181 |
| `batches/B36-ehs-processes/sources.csv` | 29 |
| `batches/B37-core-c2-processes/sources.csv` | 16 |
| `batches/B40-finance-tax/sources.csv` | 3 |
| `batches/B41-hr-it-additions/sources.csv` | 5 |
| `batches/B42-logistics-operations/sources.csv` | 14 |
| `batches/B43-procurement-lubricants/sources.csv` | 6 |
| `batches/B46-transport-lanes/sources.csv` | 9 |
| `batches/B48-refining-depth/sources.csv` | 9 |
| `batches/B49-renewable-fuels/sources.csv` | 4 |
| `batches/B5-definitions/sources.csv` | 27 |
| `batches/B50-lact-boundary/sources.csv` | 3 |
| `batches/B56-core-review-corrections/sources.csv` | 3 |
| `batches/B57-order-to-cash/sources.csv` | 39 |
| `batches/B58-commercial-hydrocarbon-lifecycle/sources.csv` | 18 |
| `batches/B60-data-product/sources.csv` | 1 |
| `batches/B61-logical-model/sources.csv` | 2 |
| `batches/B62-technical-graph/sources.csv` | 5 |
| `batches/B63-integration/sources.csv` | 1 |
| `batches/B7-sources/sources.csv` | 65 |
| `batches/B87-nomination-information-flow/sources.csv` | 3 |
| `batches/B89-fuel-ethanol-production/sources.csv` | 3 |
| `batches/B90-plant-dispatch/sources.csv` | 4 |
| `batches/B91-feedstock-arrival-sources/sources.csv` | 2 |
| `batches/B92-marketing-boundaries/sources.csv` | 2 |
| `batches/B93-feedstock-evidence-scope/sources.csv` | 4 |
| `batches/B94-supplier-performance/sources.csv` | 3 |
| `batches/B97-service-development-pilots/sources.csv` | 3 |
| `batches/B6-sources/register.csv` | 47 |
| `foundations/survey-register.md` | 43 |

## Sources to confirm or replace

23 sources. Check V6 asks each new or changed definition for one complete public source, and it does not count any of these but the paywalled ones; those it counts, though only the publisher's page for each was read. It refuses a new or changed definition that cites one of the source author's answers at all; since batch B22 (DSBP-DEC-0093) removed the scoped sequences, their only citers, the core cites none and the register lists none. Each keeps its flag while its list records it so.

| Key | Title | Status | Citations | Why it is flagged |
|---|---|---|---|---|
| `src-ei-hm32-001` | HM 32. Guide to hydrocarbon management at petroleum product marketing and distribution terminals | verified-paywalled | 29 | Its text is sold or for members, so only the publisher's page for it was read; check V6 counts it, but the claims it is cited for were not read in it |
| `src-ascm-cscp-001` | CSCP Exam Content Manual | unverified | 23 | Its page refused an automated read, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-orp-dpsc-001` | Integrated planning of downstream petroleum supply chain: a multi-objective stochastic approach | unverified | 22 | Its page refused an automated read, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-pmpa-001` | Petroleum Marketing Practices Act, 15 U.S.C. 2801 et seq. | unverified | 18 | Its page refused an automated read, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-api-mpms-001` | API Publications Catalog 2025: Petroleum Measurement (Manual of Petroleum Measurement Standards) | partial | 14 | Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-ccro-002a` | Risk Management Standards for Energy Market Participants, Version 1.0 | not-found | 17 | No public copy found yet; the core still cites it by a minted IRI, 1.2's moved to the new namespace; check V6 does not count it as the public source a new or changed definition needs |
| `src-lnl-t2s-001` | Downstream Oil Products Distribution Planning: A Portuguese Case Study | verified-paywalled | 16 | Its text is sold or for members, so only the publisher's page for it was read; check V6 counts it, but the claims it is cited for were not read in it |
| `src-isda-ma-001` | ISDA Master Agreements and User Guides | unverified | 15 | Its page refused an automated read, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-ftc-adm-001` | Advertising and Marketing | partial | 12 | Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-eia-steo-001` | Short-Term Energy Outlook | partial | 10 | Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-ei-hm31-001` | HM 31. Guide to hydrocarbon management in petroleum refinery operations | verified-paywalled | 10 | Its text is sold or for members, so only the publisher's page for it was read; check V6 counts it, but the claims it is cited for were not read in it |
| `src-ccro-001` | Energy Credit Industry Standards | partial | 8 | Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-pci-dss-001` | PCI Data Security Standard (PCI DSS) | partial | 7 | Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-cftc-p45-001` | Data Recordkeeping (Dodd-Frank rulemaking: 17 CFR Part 45, Swap Data Recordkeeping and Reporting Requirements) | partial | 6 | Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-fasb-asc815-001` | FASB Accounting Standards Codification | unverified | 4 | Its page refused an automated read, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-fmcsa-001` | Regulations (Federal Motor Carrier Safety Regulations, 49 CFR Parts 300 to 399) | partial | 3 | Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-iea-omr-001` | Oil Market Report | unverified | 3 | Its page refused an automated read, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-ferc-rto-001` | RTOs and ISOs | unverified | 2 | Its page refused an automated read, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-naesb-wgq-001` | Wholesale Gas Quadrant Standards | verified-paywalled | 1 | Its text is sold or for members, so only the publisher's page for it was read; check V6 counts it, but the claims it is cited for were not read in it |
| `src-ofac-001` | Office of Foreign Assets Control | partial | 1 | Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `src-fasb-asc326-001` | ASU 2016-13, Financial Instruments: Credit Losses (Topic 326) | not-found | 1 | No public copy found yet; the core still cites it by a minted IRI, 1.2's moved to the new namespace; check V6 does not count it as the public source a new or changed definition needs |
| `src-api-653-001` | API 653 Aboveground Storage Tank Inspector (certification program for API Standard 653) | partial | 1 | Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access date; check V6 does not count it as the public source a new or changed definition needs |
| `survey-apqc-pcf-downstream-petroleum` | APQC PCF, Downstream Petroleum | crosswalk only | 278 | A crosswalk only (DSBP-DEC-0005); the core cites it by a minted IRI, 1.2's moved to the new namespace, with no address or access date; check V6 does not count it as the public source a new or changed definition needs |

The full register, with each source's address, version, access date and note, is `sources.csv`.
