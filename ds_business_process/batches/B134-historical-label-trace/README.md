# Historical label trace

The protected predecessor at `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0` retains the original report and its four label tables. The [file receipts](history.csv) preserve their SHA-256 hashes and Git modes. The [migration ledger](../../migration/historical-label-trace-files.csv) proposes superseding the files for the owner's exclusion review.

All 104 rows of the latest predecessor table have a trace. Seventy-five match an alternative label on the mapped process. Twenty-five match a prior preferred label, a separate historical field. The remaining four record excluded process identities whose historical wording appears as an English alternative label on their approved B39 merge survivors. The [Core process map](../../migration/core-process-map.csv) records those four identities as excluded. The three earlier and supplemental tables also have a trace. The same historical label can occur in more than one edition.

The [trace](label-trace.csv) records the predecessor file, the one-based data row, its SHA-256 digest, the IRI that holds the label and its current role. A merge survivor is the host for the label. The trace records archival provenance and creates no SKOS mapping, identity link or redirect. The process map remains the authority for process identity. The digest uses the full source row as compact UTF-8 JSON with keys in sorted order. The original label text and review rationale remain in the protected predecessor. [SKOS Reference, lexical labels](https://www.w3.org/TR/skos-reference/#labels)

The general offline viewer searches the live label and literal properties, including prior preferred labels present in Core. Horoi searches its display label, released label, identifier and definition. Both views take their terms from their selected ontology package. [General viewer search](../B69-offline-viewer/assets/viewer.html.in) · [Horoi search](../B69-offline-viewer/assets/horoi_page.html.in)

Run the check from the source checkout. It verifies the protected commit, file receipts, proposed supersessions and label trace. It scans the trace files, migration ledger and batch scripts for multiword labels and matching passages from predecessor notes and reports. The release file-map check requires the owner's approved exclusion list.

```sh usage=ds_business_process/batches/B134-historical-label-trace/build_trace.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B134-historical-label-trace/build_trace.py --verify
```
