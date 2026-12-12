# Build and check the offline viewers

Both viewers read the approved package selection and embed the verified Turtle, including the package shapes, catalogs and other Turtle files listed in each manifest. The build uses the combined catalog when the package index records its hash. Relative Turtle IRIs use the package path under the ontology namespace, so builds do not expose local paths. Readers can search by label or IRI, open a term directly and follow its stated relationships into another module. The pages show the assembly commit and the inputs they used.

Build both pages outside the selected package directories. Use an unmarked index that lists the complete release candidate.

```sh usage=ds_business_process/batches/B69-offline-viewer/build_candidate.py
uv run --with rdflib python ds_business_process/batches/B69-offline-viewer/build_candidate.py \
  --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/viewer/index.html"
```

```sh usage=ds_business_process/batches/B69-offline-viewer/build_reference.py
uv run --with rdflib python ds_business_process/batches/B69-offline-viewer/build_reference.py \
  --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/horoi_viewer"
```

The reference viewer build writes `LICENSE.txt` and `NOTICE.txt` beside the page. Its `build.json` records the SHA-256 of the selected package index in `index_sha256` and the SHA-256 of the generated page in `page_sha256`. Repeat the build commands with `--check` to compare the pages, build record and notices without rewriting them.

Use `test_candidate_browser.mjs` with local Chrome and playwright-core. Pass both page paths, `--source "$bundle"` and `--index "$bundle/package-index.json"`. The script checks the built files and notices before it opens Chrome. It checks search, direct links, keyboard navigation and cross-module links with network access blocked.

For a file preview, use a marked preview index and add `--preview` to both build commands and the browser check. A partial preview can exercise readers' navigation before the complete candidate exists. The [viewer file ledger](../../migration/viewer-files.csv) records the predecessor paths and the assembled outputs.

The published-figure test checks the figures embedded in both pages against the selected RDF. It checks module versions, the distinct triple total, concept counts, broader links and definitions. Statements shared across modules count once in the total. The hand-written figures for the predecessor remain at the protected commit. [Published figures test](test_viewer_published_figures.py) · [Migration baseline](../../GOAL.md)

The file migration audit looks for the assembled pages under `viewer/` and `horoi_viewer/` in the bundle. It checks their bytes with both builders before crediting those paths. Keep the license and notice beside the Horoi page so the audit can check those files as well.

The predecessor's cut comparison hashed the source tree after one exact title substitution. It compared those hashes with hashes from the cut tree and rendered the cut tree after a match. The title described private customer inputs held by System and shared with Party. Integration carried the source in its tier metadata. The company reference package carried the substituted title and cited the source. The [Party term map](../../migration/party-term-map.csv) and [System term map](../../migration/system-term-map.csv) record the source exclusions. The current viewer checks the selected package and its hashes. DSBP-DEC-0280 records the [proposed exclusion](../../migration/viewer-support-files.csv) of the predecessor's comparison helper for owner review.
