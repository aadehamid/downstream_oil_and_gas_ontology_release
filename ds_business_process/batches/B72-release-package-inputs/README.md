# Assemble the file-only preview

Run the assembly command from a clean source commit. It reads the working modules and their declared dependencies, stages the neutral Core header, and builds the complete package selection. It checks the packages and records the source commit in the preview index.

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
