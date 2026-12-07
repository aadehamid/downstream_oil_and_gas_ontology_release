# Historical label trace

The protected predecessor at `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0` retains the original report and its four label tables. The [file receipts](history.csv) preserve their SHA-256 hashes and Git modes. The [migration ledger](../../migration/historical-label-trace-files.csv) proposes superseding the files for the owner's exclusion review.

All 104 rows of the latest predecessor table have a trace. Seventy-five match an alternative label on the mapped process. Twenty-five match a prior preferred label, a separate historical field. Four record a process excluded in the [Core process map](../../migration/core-process-map.csv). The three earlier and supplemental tables also have a trace. The same historical label can occur in more than one edition.

The [trace](label-trace.csv) records the predecessor file, the one-based data row, its SHA-256 digest, the mapped process IRI and the label's current role. The digest uses the full source row as compact UTF-8 JSON with keys in sorted order. The original label text and review rationale remain in the protected predecessor. Use the trace for migration review. Viewer search follows the view's own label rules. [SKOS Reference, lexical labels](https://www.w3.org/TR/skos-reference/#labels)

Run the check from the source checkout.

```sh usage=ds_business_process/batches/B134-historical-label-trace/build_trace.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B134-historical-label-trace/build_trace.py --verify
```
