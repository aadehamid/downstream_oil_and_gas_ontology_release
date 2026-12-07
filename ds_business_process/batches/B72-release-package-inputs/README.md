# Assemble the file-only preview

Run the assembly command from a clean source commit. It reads the working modules and their declared dependencies, [stages Core identity and metadata](../B70-core-release-shapes/README.md), and builds the complete package selection. It checks the packages and records the source commit in the preview index.

```sh usage=ds_business_process/batches/B72-release-package-inputs/assemble_preview.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/assemble_preview.py --out "$preview"
```

Use the [viewer builders](../B69-offline-viewer/README.md) and [rights check](../B75-release-rights/README.md) with the resulting index. This assembly uses the packaging tools in the source checkout. The [shipped skills](../B71-skill-bundle/README.md) have their own reviewed source pin and staging step.

## Run the package questions

With the preview built, run the regression from the same clean commit. The [case register](../../regression/cases.json) names the packaged module graphs and fixtures for each question. It keeps the Party provenance question in a named graph and adds deliberately broken examples for the unresolved-assignment and replacement-cycle checks.

```sh usage=ds_business_process/batches/B72-release-package-inputs/replay_questions.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/replay_questions.py --release-tree "$preview" --index "$preview/preview-index.json" --preview
```

The command checks that every query has one case and a saved answer. For the release rehearsal, supply the full release tree and its reviewed index without the preview option. The fixture questions use synthetic records.

To list available queries or inspect a single answer, use the [competency regression guide](../../regression/README.md).

## Check the impact of a module change

The [dependency report](package_impact.py) shows the changed module first, then each module that directly or indirectly pins it. It checks the working manifests and follows the same dependency order as the assembler.

## Rehearse a version change

Use the previous verified preview as the starting selection. The command below proposes a higher candidate version for KPI, modules whose dependency lists changed, and the packages that depend on any of them. It preserves the other exact pins. Use a clean checkout of the proposed source. Set `previous` to the earlier preview directory, `pins` to a new text file, and `proposed` to a new directory outside the checkout.

```sh usage=ds_business_process/batches/B72-release-package-inputs/package_impact.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python \
  ds_business_process/batches/B72-release-package-inputs/package_impact.py kpi \
  --from-preview "$previous" --candidate 1.0.0-rc.3 > "$pins"
```

Build the new preview from the reviewed pins. Each package records the exact version selected for every required module. For a reviewed change, add an entry to [the preview changelog records](preview-change-notes.json) keyed by the module and candidate version. Record the complete dependency pins and describe the change, reason and classification. For a rebuild that changes only dependencies, name the pins that changed. Assembly checks the pins before adding the entry to the package changelog.

```sh usage=ds_business_process/batches/B72-release-package-inputs/assemble_preview.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python \
  ds_business_process/batches/B72-release-package-inputs/assemble_preview.py --pins "$pins" --out "$proposed"
```

Compare the verified selections as an upgrade. A package with changed bytes or dependency pins must advance in version. If an unrelated module changed, record its version change in the pin file and assemble again in a new directory. The comparison reports the changed versions and files. Retain the report with the two indexes and run the package questions on the proposed selection.

```sh usage=ds_business_process/batches/B72-release-package-inputs/compare_bundles.py
uv run --no-project --with rdflib==7.6.0 python \
  ds_business_process/batches/B72-release-package-inputs/compare_bundles.py \
  --preview --upgrade --previous "$previous" --proposed "$proposed"
```

For two issued bundles, omit `--preview`. Issued packages keep their bytes. The package ordering treats an issued correction as later than its base release and earlier than the next patch, extending the SemVer ordering used for candidates. When comparing a rollback, omit `--upgrade` and use the recorded rollback procedure for the target environment. [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html)

```sh usage=ds_business_process/batches/B72-release-package-inputs/package_impact.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/package_impact.py kpi
```

Run the full assembly after changing any module. The [package builder](../../../skills/ontology/scripts/build_package.py) writes the versioned graphs, shapes, package catalog, changelog and manifest. The [catalog builder](../../../skills/ontology/scripts/build_catalog.py) reads those package catalog records and creates the collection catalog. Consumers use the index's exact module and version pins.
