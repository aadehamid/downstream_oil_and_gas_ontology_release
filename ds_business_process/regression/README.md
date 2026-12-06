# Competency regression

Competency questions state what the ontology must answer. The [question register](../foundations/competency-questions.md) records their scope and status. The [case register](cases.json) assigns each executable query to exactly one set of package graphs and, where needed, synthetic fixtures. It identifies which graphs must be loaded by name. A case can require the replay to check its default graph against selected packaged shapes before it runs any queries. When a case declares a local fixture namespace, the replay checks the fixture against the reference vocabulary before loading it.

Each SPARQL file in [queries](queries/) has a CSV in [answers](answers/) with the same base name. The CSV gives the expected column names and rows. The release replay compares column names and matches rows regardless of order, including duplicate counts. Keep a new or changed query, its expected answer and its case entry in the same change. Record questions that still need data or a decision in the question register.

For a violation query that should return zero rows, save its column names in the answer CSV. Give it an `empty_result_controls` entry in the same case. The full replay applies any packaged shapes to the original case. It adds the synthetic fixture to a fresh copy of the case and checks the exact rows from [control-answers](control-answers/). The fixture can deliberately break a shape. The replay then runs the same query against the original case. Zero rows show that the query found no match in that case. [SPARQL 1.1 Query Language](https://www.w3.org/TR/sparql-query/#queryDataset)

A query can have a SPARQL CONSTRUCT file with the same name under [preparations](preparations/). It can also name a shared file in its opening `# Prepare:` comment. The preparation shared by Q47a and Q46b selects named asset versions and eligible recorded derivations. It also carries the report links and check observations that Q46b uses. To run either question in a SPARQL client, run the CONSTRUCT against the selected source graphs and use its result as the SELECT's default graph. [Q47a preparation](preparations/q47a-observed-technical-impact.rq) · [SPARQL graph construction](https://www.w3.org/TR/sparql-query/#construct)

## Process names

Q16 checks the preferred labels, aliases, former preferred labels and scope notes for two named processes in the assembled Core. Set the query's process identifiers to inspect other Core concepts. Each row identifies the field and the language. A former preferred label records the concept's naming history. The scope note shows any exclusions as written.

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
