# Rights and attribution in the release

DSBP-DEC-0009 approves CC BY 4.0 for the published ontology and retains the APQC/IBM notice. The notice transcribes cells A9 and A10 from the Downstream Petroleum 7.2.2 workbook's "Copyright and Attribution" sheet. The survey register records the comparison against the publisher's workbook. [APQC workbook](https://www.apqc.org/resource-library/resource-listing/apqc-process-classification-framework-pcf-downstream-petroleum-1)

Copy `APQC-NOTICE.txt` to the root of the assembled bundle. Set every package builder's `notice` answer to the path to that file. Each package includes a copy and its catalog links to the file from every distribution. Core also includes the current fact and count reports. Keep the APQC source's own rights statement in both serializations of Core.

Use `Pre-release working copy. On release this module is licensed under CC BY 4.0.` in the package answers for every candidate. Build a complete candidate index without a preview marker. For a partial file preview, pass `--preview` to the index builder. Pass `--preview` to the rights check for either candidate selection. To check an issued release after owner approval, use the complete B72 index and omit `--preview`. Set each issued package's rights to `Licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).` The checker verifies that package metadata records a date and approval. The owner's release decision establishes actual approval.

Build the index after assembling the combined catalog and copying the APQC notice. The rights check uses the hash of each file from the index and verifies the index against the exact JSON written by the builder.

```sh usage=ds_business_process/batches/B75-release-rights/check_rights.py
uv run --no-project --with rdflib python ds_business_process/batches/B75-release-rights/check_rights.py \
  --source "$bundle" --index "$bundle/package-index.json"
```
