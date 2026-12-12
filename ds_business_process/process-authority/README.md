# Process authority files

[The downstream process map](downstream_process_map.json) exports the active Core hierarchy. Each node has a stable process ID, an IRI, a label, a definition and a taxonomy level. The child lists follow asserted direct parent links. The two level-zero nodes are taxonomy roots. The export checks both directions of each root declaration. It carries approved office lane placements using the codes in the lane list. The export stops if a concept has no level, its parent is invalid, or its lane is unknown or deprecated. [Lane list](office_lanes.json)

From the repository root, run the process map exporter with RDFLib installed.

```sh usage=ds_business_process/process-authority/build_process_map.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/process-authority/build_process_map.py
```

Use `--out-dir` for a separate output folder. Use `--ontology-root` for a folder with the Core and Lane Turtle files at `<module>/<module>.ttl`.

The assembled bundle includes the process map, the approved lane list, both Value Stream exports and their schema under `process-authority/`. The assembler builds the three exports from the selected module packages. The package index records the bytes, and the migration audit rebuilds the exports from the indexed graphs before crediting the bundled copies.

## Value Stream files

The two Value Stream files are JSON exports of the working reference graph. They carry the stream, stage, capability and process notations. Core links use the neutral process notations. The source URLs, scope notes, trigger and outcome come from the graph.

Stages follow their declared sequence. Within a stage, the file sorts processes by ID for reproducible output. The process list does not establish execution order. The schema requires each process to name its capability and keeps the measure, product and flow fields available for approved links. An empty list means the candidate graph has no corresponding assertions for that process or stream.

The original source files remain in the frozen predecessor. The [predecessor gap ledger](../migration/value-stream-predecessor-gaps.csv) traces each gap note to its current record. The predecessor preserves the original wording and slide references. The graph's Core links supply the area context under DSBP-DEC-0109. The [flow map](../migration/value-stream-flow-map.csv) records the disposition of three predecessor links.

From the repository root, run the exporter with RDFLib installed.

```sh usage=ds_business_process/process-authority/build_value_streams.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/process-authority/build_value_streams.py
```

Use `--out-dir` for a separate output folder. Use `--ontology-root` to supply a folder that has the Value Stream, Core, Data Product and KPI Turtle inputs at `<module>/<module>.ttl`. Validate the files with [the JSON Schema](schema/value_stream.schema.json).
