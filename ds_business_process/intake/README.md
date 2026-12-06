# Intake pick lists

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

Use a new output directory. To include the built pack with the release, use an `intake` folder beside its `releases` folder. The workbook and browser form use the same questions and choices. The pack includes the answer schema and the offline guide.

```sh usage=ds_business_process/intake/render_pack.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/render_pack.py \
  --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/intake"
```

For a marked file preview, pass `--preview` and select its index. Add `--verify` to check the existing pack. Verification compares the browser form and lists byte for byte and compares the workbook's sheets, cells, validation rules and hidden columns with a fresh build.
