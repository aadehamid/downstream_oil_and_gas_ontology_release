# Build and check the offline viewers

Both viewers read the approved package selection and embed the verified Turtle, including the package shapes and catalogs. Readers can search by label or IRI, open a term directly and follow its stated relationships into another module. The pages show the assembly commit and the inputs they used.

Build both pages outside the selected package directories. Use an unmarked index that lists the complete release candidate.

```sh usage=ds_business_process/batches/B69-offline-viewer/build_candidate.py
uv run --with rdflib python ds_business_process/batches/B69-offline-viewer/build_candidate.py \
  --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/viewer/index.html"
```

```sh usage=ds_business_process/batches/B69-offline-viewer/build_reference.py
uv run --with rdflib python ds_business_process/batches/B69-offline-viewer/build_reference.py \
  --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/horoi_viewer"
```

Copy `assets/horoi-LICENSE.txt` and `assets/horoi-NOTICE.txt` from this batch beside the reference page as `LICENSE.txt` and `NOTICE.txt`. Repeat the build commands with `--check` to compare their outputs without rewriting them.

Use `test_candidate_browser.mjs` with local Chrome and playwright-core. Pass both page paths, `--source "$bundle"` and `--index "$bundle/package-index.json"`. The script checks the built files and notices before it opens Chrome. It checks search, direct links, keyboard navigation and cross-module links with network access blocked.

For a file preview, use a marked preview index and add `--preview` to both build commands and the browser check. A partial preview can exercise readers' navigation before the complete candidate exists. The [viewer file ledger](../../migration/viewer-files.csv) records the predecessor paths and the assembled outputs.
