# Competency regression

Competency questions state what the ontology must answer. The [question register](../foundations/competency-questions.md) records their scope and status. The [case register](cases.json) assigns each executable query to exactly one set of package graphs and, where needed, synthetic fixtures. It identifies which graphs must be loaded by name. A case can require the replay to check its default graph against selected packaged shapes before it runs any queries. When a case declares a local fixture namespace, the replay checks the fixture against the reference vocabulary before loading it.

Each SPARQL file in [queries](queries/) has a CSV in [answers](answers/) with the same base name. The CSV gives the expected column names and rows. For an ASK query, use one column named `answer` and one row with `true` or `false`. The release replay compares column names and matches rows regardless of order, including duplicate counts. Keep a new or changed query, its expected answer and its case entry in the same change. Record questions that still need data or a decision in the question register.

For a violation query that should return zero rows, save its column names in the answer CSV. Give it an `empty_result_controls` entry in the same case. The full replay applies any packaged shapes to the original case. It adds the synthetic fixture to a fresh copy of the case and checks the exact rows from [control-answers](control-answers/). The fixture can deliberately break a shape. The replay then runs the same query against the original case. Zero rows show that the query found no match in that case. [SPARQL 1.1 Query Language](https://www.w3.org/TR/sparql-query/#queryDataset)

A query can have a SPARQL CONSTRUCT file with the same name under [preparations](preparations/). It can also name a shared file in its opening `# Prepare:` comment. Q47a, Q47c and Q46b–Q46d share a preparation that selects eligible recorded derivations between named asset versions. It also selects report links, check observations, source-system links, explicit product membership and the deployment's scoped governance evidence. To run these questions in a SPARQL client, run the CONSTRUCT against the selected source graphs and use its result as the SELECT's default graph. [Q47a preparation](preparations/q47a-observed-technical-impact.rq) · [SPARQL graph construction](https://www.w3.org/TR/sparql-query/#construct)

## Process names

Q16 checks the preferred labels, aliases, former preferred labels and scope notes for two named processes in the assembled Core. Set the query's process identifiers to inspect other Core concepts. Each row identifies the field and the language. A former preferred label records the concept's naming history. The scope note shows any exclusions as written.

## Strategy and procurement handoffs

[Q93b](queries/q93b-strategy-handoffs.rq) checks the recorded scopes for strategic planning, opportunity evaluation, annual budgeting and regional planning. [Q94b](queries/q94b-procurement-payables-handoffs.rq) checks the scopes for order confirmation, receiving, invoice processing and hydrocarbon procurement. The replay compares each scope note with its expected answer in the assembled Core graph.

## APQC comparison

Q11 uses all 2,012 elements of the APQC Downstream Petroleum Process Classification Framework, edition 7.2.2. The [pinned APQC workbook](../reference/APQC-PCF-Downstream-Petroleum-v7.2.2.xlsx) supplies the identifier, name and hierarchy identifier from its Combined sheet. The [survey register](../foundations/survey-register.md) records the comparison with the 1.2 copy. The replay checks the assembled Core and edition graphs against the packaged Core shapes before running the questions. The replay loads the [attributed edition graph](../batches/B82-apqc-coverage/apqc-elements.ttl) alongside the packaged Core graph. The edition graph stays outside the Core package.

Q11a gives each active process reference, its predicate and the process's historical decision. Its final column gives the outcome from the [reviewed pair record](fixtures/apqc-review.ttl) when one exists. An empty outcome means the replay has no separate review record for that pair.

Q11b lists the edition elements with no recorded counterpart. An explicit SKOS exact, close, broad or narrow match counts. A documentary reference counts when the review records the specific process, element, edition and reason for comparison or adoption. An explicitly unsuitable or unresolved reference supplies no counterpart evidence. The result measures coverage recorded in this reference. It leaves open whether a suitable counterpart exists in industry. [DCMI References](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/references/) · [SKOS mappings](https://www.w3.org/TR/skos-reference/#mapping)

Q12 shows documented departures and rejected or unavailable candidates recorded for this edition. It reports the decision basis and shows a missing reason explicitly. Generic edit notes and notes inherited from merged concepts remain in the historical record. The [survey register](../foundations/survey-register.md#boundary-notes) gives the hierarchy decisions and industry evidence. Review of the remaining historical pairs and decisions is open under DSBP-DEC-0183.

Verify the edition graph from the pinned workbook. Set `core_turtle` to the Core Turtle file from the selected package. The check compares its APQC records with the edition. The edition graph carries the APQC and IBM copyright, license and attribution.

```sh usage=ds_business_process/batches/B82-apqc-coverage/build_apqc_elements.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/batches/B82-apqc-coverage/build_apqc_elements.py --verify --core "$core_turtle"
```

Use `--write` to rebuild the replay file from that workbook.

### Predecessor APQC review

The predecessor's crosscheck report described a 680-node process map. Replaying its archived script against the protected 1.2 map reads 707 nodes and all 2,012 elements of the APQC edition. The replay confirms five of the six original citations. It also confirms element 20085 for Manage Customer Service and the absence of the earlier identifier 10006 in edition 7.2.2.

The old output groups elements by their APQC hierarchy and scores the word overlap with process labels and paths. The protected-map replay matches the archive's 74 groups. Average scores change in 19 groups, and gap details change in 48 groups. Keep the archived report, script and scores together as historical review evidence. Use the edition check and Q11 and Q12 above for the current reference. [APQC survey and attribution](../foundations/survey-register.md)

These rows preserve the earlier scope decisions. The current coverage records govern the reference release. Use the current review path when a team needs to revisit a boundary.

| Predecessor decision | Earlier APQC area | Earlier scope | Current review path |
| --- | --- | --- | --- |
| 1 | 6.4 Product recalls and regulatory audits | In scope | Check product conformity, recall obligations and the handoff to regulatory reporting. [Coverage register](../registers/coverage.md) |
| 2 | 7.2, 7.3 and 7.5 Human capital | In scope | Check recruitment, onboarding, development and reward in the current workforce scope. [HR and IT additions](../batches/B41-hr-it-additions/README.md) |
| 3 | 8.4 Information and data governance | In scope | Check the scope of information management and the boundary between IT and deployment responsibilities. [HR and IT additions](../batches/B41-hr-it-additions/README.md) |
| 4 | 9.4 Fixed-asset project accounting | Outside scope | Review accounting boundaries and the evidence needed for capital project and maintenance handoffs. [Finance and tax](../batches/B40-finance-tax/README.md) |
| 5 | 11.3 Remediation | In scope | Review incident response, the remediation boundary and the handoff to corrective maintenance. [Environment, health and safety](../batches/B36-ehs-processes/README.md) |
| 6 | 12.2, 12.3 and 12.5 External relationships | Outside scope | Review the current Legal and External Affairs boundary and the evidence for government, board and public relations. [Coverage register](../registers/coverage.md) |
| 7 | 10.x Asset maintenance | In scope | Check maintenance planning and execution and the turnaround boundary. [Core process additions](../batches/B37-core-c2-processes/README.md) · [Coverage register](../registers/coverage.md) |

## Shared names

Q15a lists the resource identifiers that share an English preferred label or alias. Q15b reports recorded realization, replacement and mapping links between resources with a shared label. Read the predicate to see what the link asserts. A shared label alone supplies no identity assertion. [SKOS lexical labels](https://www.w3.org/TR/skos-reference/#labels) · [SKOS mapping properties](https://www.w3.org/TR/skos-reference/#mapping)

Q38c counts active Core processes and their direct parents for current or former names that more than one process has used. Former names remain available for this audit through `priorPreferredLabel`.

## Process inputs and outputs

Q08a lists active processes missing either planned SIPOC field. It keeps the predecessor's scope, which excludes capability and structural concepts. Q08b reports complete input and output pairs and identifies whether the pair uses the planned SIPOC fields or the current governed flow fields.

Q08c lists missing declarations of named data products. It reads the population from the packaged Core graph and includes eligible capabilities. A named data product counts when Core links to it directly or a placed, active value-stream step realizes Core and links to the product. The replay uses synthetic data products. A row shows a missing link in the selected graph. [Data Product module](../ontology/data-product/README.md)

## Measure catalogue references

Q35 uses a synthetic catalogue record. It points to a measure through `dcterms:references`. Before adding the reference, resolve the exact IRI to an active measure definition in the selected KPI package. The replay checks for the KPI ontology header, the measure type and scheme, and the stable measure identifier in the named package. It selects active catalogue records with exactly one named primary topic that differs from the record and the measure. A deployment separately records which view supplies values and, when available, the output version and its lineage. [DCMI References](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/references/) · [DCAT 3 Catalog Record](https://www.w3.org/TR/vocab-dcat-3/#Class:Catalog_Record)

## Measure grain

Q29 reports the time and dimensions stated on each active measure definition. A blank cell flags a definition with no recorded grain. Check the definition and cited methodology before adding a grain. For example, EIA publishes both monthly and annual refiner acquisition cost tables. The reporting period of one table belongs to that publication. The fenceline benzene measure states the facility-level rolling calculation in DSBP-DEC-0188. Its calculation updates when the next sampling result arrives. The reporting period belongs to the report. Q77 and Q79 distinguish EIA-819 production volume, operable capacity and shipment volume. [EIA-819 workbook](https://www.eia.gov/survey/form/eia_819/form.xlsx) · [EIA monthly table](https://www.eia.gov/dnav/pet/pet_pri_rac2_a_epc0_pdt_dpbbl_m.htm) · [EIA annual table](https://www.eia.gov/dnav/pet/pet_pri_rac2_a_epc0_pdt_dpbbl_a.htm) · [40 CFR 63.658(f)](https://www.ecfr.gov/current/title-40/section-63.658)

## Change impact

Q39a checks output, trigger and information dependencies. Read each row from the referenced process in the first column to the process that depends on it in the third column. The preview has no qualifying links. The synthetic control exercises all nine canonical Core relationship predicates to check that only the three flow predicates return rows. [Core relationship vocabulary](../batches/B24-relationships/VOCABULARY.md)

Q39b distinguishes three kinds of recorded links. Definition links show a measure's named components, the process it measures, and the market prices and series that represent it. A process or value-stream step can use a measure. A process or step can also declare consumption of a data product. The replay uses synthetic records for the value-stream measure link and data product consumption. The links identify records to review after a change. Operational failures and indirect effects require evidence from the deployment. [SPARQL graph patterns](https://www.w3.org/TR/sparql-query/#BasicGraphPatterns) · [EIA crack-spread definition](https://www.eia.gov/todayinenergy/includes/crackspread_explain.php)

## Verify or inspect the answers

1. [Assemble the preview](../batches/B72-release-package-inputs/README.md) from a clean checkout.
2. Run the full replay from that checkout. Use its [package verification command](../batches/B72-release-package-inputs/README.md#run-the-package-questions).
3. To inspect individual results, list the registered queries. Then run one by name.

```sh usage=ds_business_process/batches/B72-release-package-inputs/replay_questions.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/replay_questions.py --list
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/replay_questions.py --release-tree "$preview" --index "$preview/preview-index.json" --preview --question q01a-children --limit 5
```

Inspection prints the total row count and displays up to the requested limit. It displays a term's label when the case graphs agree on one, or the IRI when the label is missing or ambiguous. Use the full replay to compare results with the saved answers. For a reviewed release, use its index and omit `--preview`. Run the replay from a clean Git checkout of the exact source commit named in that index.
