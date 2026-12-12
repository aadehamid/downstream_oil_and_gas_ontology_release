# Assemble the file-only preview

Run the assembly command from a clean source commit. It reads the working modules and their declared dependencies, [stages Core identity and metadata](../B70-core-release-shapes/README.md), and builds the complete package selection. It checks the packages and records the source commit in the preview index.

```sh usage=ds_business_process/batches/B72-release-package-inputs/assemble_preview.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/assemble_preview.py --out "$preview"
```

Use the [viewer builders](../B69-offline-viewer/README.md) and [rights check](../B75-release-rights/README.md) with the resulting index. This assembly uses the packaging tools in the source checkout. The [shipped skills](../B71-skill-bundle/README.md) have their own reviewed source pin and staging step.

A module can include `mappings.sssom.tsv` beside its Turtle file. Assembly validates the table and copies it into the versioned package. The package manifest records its hash. The migration audit compares its bytes with the source commit, and the issued cut checks that it matches the approved preview. The table stays separate from the RDF graph.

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

### Plan a correction to an issued bundle

Start with the latest issued bundle in the release line. Set `issued` to its directory and `module` to the module that needs a correction. Set `pins` to a new output file for the proposed selections.

```sh usage=ds_business_process/batches/B72-release-package-inputs/package_impact.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python \
  ds_business_process/batches/B72-release-package-inputs/package_impact.py "$module" \
  --from-issued "$issued" > "$pins"
```

The command verifies the issued index and preserves the pins for unaffected modules. It advances the selected module, modules with changed dependency lists, and their direct and indirect dependents. Each advances from its own issued version. A plain version advances to the next patch with the suffix `-correction.1`. A correction advances its correction number. For example, `1.2.0` gives `1.2.1-correction.1`, then `1.2.1-correction.2`. The next ordinary patch is `1.2.2`.

Review the proposed pins against the issued version history before using them. This plan leaves the issued bundle untouched and creates no package. Use candidate pins to rehearse a change through the preview command above. Use the approval and release procedures before creating an issued package. [Update guide](../../HOW-TO-UPDATE.md#classify-the-change-before-editing)

### Plan an ordinary version change to an issued bundle

Use the same issued index. Set `version` to the proposed plain version for the selected module.

```sh usage=ds_business_process/batches/B72-release-package-inputs/package_impact.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python \
  ds_business_process/batches/B72-release-package-inputs/package_impact.py "$module" \
  --from-issued "$issued" --issued-version "$version" > "$pins"
```

The selected module must advance from its indexed version. Each additional affected module advances to the next ordinary patch of its own current version. For example, a dependent at `1.2.1-correction.2` advances to `1.2.2`. Save the proposed pins beside the verified issued index. Record the reasons and approvals with the change request. Use the preview and package comparison steps above to verify the candidate before submitting it for release approval.

### Trace to the predecessor version helper

Read the current Core version and path from the verified bundle index. The assembler's working input list names its Core source explicitly. The predecessor derived both from directory or builder names. The version ordering still uses numeric components and correction numbers. The package builder refuses to write into an existing issued version directory. A release correction takes a new version, and the approved issued package remains available for comparison and rollback.

### Trace to the predecessor release and dependency workflow

| Predecessor step | Current procedure |
| --- | --- |
| Start | Record the approved change and its version, update the working graphs and manifests, and record the dependency pins and changes in the preview changelog record. |
| Current | Read the module's version and paths from the verified issued index. |
| Finish | Assemble and verify the proposed bundle in a separate directory. Compare both indexes. After approval, give each consumer the new verified index. Keep the previous bundle available for rollback. |
| Cascade | Use the dependency plan to find every affected module and propose its next pin. Assemble the full selection and verify its dependency closure, shapes and competency questions. |

The assembler stages the complete candidate before making the proposed directory available. If a build check fails, keep using the previous bundle. Correct the input or the failing check and retry with an unused output path. Compare the completed bundle with the starting index before routing it for approval. Each package's evidence and rights checks apply to the proposed files. Historical exceptions stay with the historical package.

## Build the approved issued selection

Build the issued packages after the release owner approves the exact preview.
Use the clean source checkout named in that preview's index. Keep the
approved preview and approval record available for comparison and rollback.

Record the full repository check and hosted CI results for the source
commit in the release pull request. Record the disposable Neo4j and Fuseki
results separately, with the same source commit and preview-index hash.
Use the indexed-package [store runbook](../../projection/ontology-stores-runbook.md)
for that rehearsal. The optional hosted stores job exercises predecessor
procedures. Its result applies to those procedures. Before target
rehearsal, obtain authorization for the selected package, target stores
and permitted operations. Submit the rehearsal results for the owner's
final publication approval. [Approval sequence](../../GOAL.md#approval-sequence)

Save the approval as a JSON cut plan. Include `format` with value `1`,
`sourceCommit` from the approved index, `previewIndexSha256` for the exact
index file, and `issued` as the approved cut date in `YYYY-MM-DD` form.
Under `approval`, record the owner's name in `who`, the location of the
approval in `recorded_in`, and the owner's exact approval `words`.
Under `modules`, give each selected module its issued `version`, the
`requires` map of issued dependency pins, the `changes` list for its
changelog, and `knownGaps` as `none` or the recorded gap entries.
The issued version must belong to the same version line as the reviewed
candidate.

Set `preview` to the approved preview directory, `cut_plan` to the saved
approval, and `issued` to a new local output directory.

```sh usage=ds_business_process/batches/B72-release-package-inputs/assemble_issued.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python \
  ds_business_process/batches/B72-release-package-inputs/assemble_issued.py \
  --preview "$preview" --index "$preview/preview-index.json" --approval "$cut_plan" --out "$issued"
```

The command stages the packages, records the cut plan by hash and makes the
issued index available after the graph, shapes, rights and APQC attribution
checks pass. It verifies that the approved preview and the issued packages
have the same graph content after accounting for version, dates, dependency
version pins and licence metadata. It regenerates the Core reports. If
validation fails, keep the approved inputs, fix the problem and retry in a
new directory.

Run the competency questions on the issued index and save the results with
the release evidence. The release owner controls publication and
authorization for target store loads.
