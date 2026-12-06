# Measure and ontology intake

Use the browser form or Excel workbook to record a measure or request a change to
the ontology. See the [offline guide](how-to-use-the-form.html) for the steps.
Build the pack from the 1.0 source and the selected release packages. The
answer checker still needs the full repository while its 1.2 validation code
is being migrated.

## Build the pick lists

Build the intake choices from the reviewed 1.0 package index. Use the same
assembled package tree that the index was built from.

```sh usage=ds_business_process/intake/build_picklists.py
uv run --with rdflib python ds_business_process/intake/build_picklists.py \
  --source /path/to/assembled-candidate \
  --index /path/to/package-index.json \
  --out /path/to/intake-picklists.json
```

The command checks the package inventory, versions and file hashes before
writing the JSON. It records the assembly commit, selected versions, graph hashes and exact reviewed index hash alongside the choices. Write the output outside the assembled tree. Pass `--verify` to compare it with a fresh build. It reads local files and needs no graph store.

Each measure lists its measured process in `process`, the processes it informs
in `informs`, its measure nature in `nature` and all of its roles in `roles`. Use
the IDs to join each field to the corresponding choices. A process entry
carries its taxonomy level, parent and business domain where present.

For a local file preview, pass `--preview` with a marked package index. The output records the preview marker. The release build requires the complete unmarked package index. The reference-table choices use the classes, properties and instances in the selected packages.

## Build the offline forms

The [catalogue](catalogue.toml) supplies the question text and routing for all six forms. The [settings](settings.toml) give editable examples for workflow roles, domains, deployment layers and product classifications. The verified package selection supplies ontology choices. It offers a system, data product or table only when the packages hold an instance. Use the form's missing-item options and routes for deployment records outside that selection. [DCAT 3](https://www.w3.org/TR/vocab-dcat-3/) · [DPROD](https://www.omg.org/spec/DPROD)

Use a new output directory. To include the built pack with the release, use an `intake` folder beside its `releases` folder. The workbook and browser form use the same questions and choices. The pack includes the answer schema, the offline guide, the interview guide and the architect’s map of questions to the ontology.

```sh usage=ds_business_process/intake/render_pack.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/render_pack.py \
  --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/intake"
```

For a marked file preview, pass `--preview` and select its index. Add `--verify` to check the existing pack. Verification compares the browser form and lists byte for byte and compares the workbook's sheets, cells, validation rules and hidden columns with a fresh build.

## Check a filled form

Run the checker from the checkout that supplied the form. Pass the assembled bundle as `--source`, with its package index and intake pack. The checker rebuilds the choices from the selected packages and compares them
with the pack. It then checks the answers, routing and signatures.

```sh usage=ds_business_process/intake/check_answers.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/check_answers.py \
  --source "$bundle" --index "$bundle/package-index.json" --pack "$bundle/intake" "$answers"
```

For an Excel workbook, pass `--form` to select a form other than the KPI intake.
For a marked file preview, pass `--preview` and its index. Exit status 0 means
the form is complete and signed. Status 1 means it needs work. Status 2 means
the checker could not read or verify its inputs. Save the printed report with
the answer file. A report records the intake disposition and applies no
ontology change.

## Practice with a filled form

Run the same check on any of these JSON files. The requests, source descriptions
and signatures are fictional. Choices that refer to the ontology use 1.0 terms.

- [Customer domain activation](examples/customer.domain-activation.json)
- [Blend planning process request](examples/sample-blend-planning.process-map-request.json)
- [Pricing coordinator role request](examples/sample-pricing-coordinator.process-map-request.json)
- [Equipment vocabulary module](examples/sample-equipment-terms.new-module.json)
- [Product reference table module](examples/sample-products.new-module.json)

The built pack also includes two measure examples in JSON and Excel. Open
`examples/crack-spreads-pricing.xlsx` to see a market benchmark. Open
`examples/rm-margin-per-barrel.xlsx` to see a financial measure. The renderer reads
their definitions and classifications from the selected KPI package. The
[example specification](examples/examples.toml) supplies the fictional deployment answers.

The financial example shows how Finance uses a result that measures Refining.
Section 1 checks the area that uses the measure. Section 4 records the work the
measure evaluates. [EIA financial terms](https://www.eia.gov/finance/performanceprofiles/terms.php) · [CVR Energy results](https://www.sec.gov/Archives/edgar/data/0001376139/000137613923000044/exhibit991-cviq22023earnin.htm)

A replica request on the Reference item form uses the `catalog.schema.table` naming convention and requires the source-system and source-table choices from a deployment pack. Those choices are absent from the company-neutral preview. If the choices are unavailable, send the table and source details to the deployment maintainer. [Databricks Unity Catalog object hierarchy](https://docs.databricks.com/aws/en/data-governance/unity-catalog/securable-objects)
