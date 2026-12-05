# Assemble the file-only preview

Run the assembly command from a clean source commit. It reads the working modules and their declared dependencies, stages the neutral Core header, and builds the complete package selection. It checks the packages and records the source commit in the preview index.

```sh usage=ds_business_process/batches/B72-release-package-inputs/assemble_preview.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/assemble_preview.py --out "$preview"
```

Use the [viewer builders](../B69-offline-viewer/README.md) and [rights check](../B75-release-rights/README.md) with the resulting index. This assembly uses the packaging tools in the source checkout. The [shipped skills](../B71-skill-bundle/README.md) have their own reviewed source pin and staging step.
