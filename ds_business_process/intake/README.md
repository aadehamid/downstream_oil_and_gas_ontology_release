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
