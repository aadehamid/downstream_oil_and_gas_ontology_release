# Projection pipeline migration

The protected pipeline built a manifest and a Neo4j design from repository
packages. It also recorded the inferred triples and a summary after a
successful Neo4j load. The 1.0 procedures use the verified package index.

| Earlier action | Current procedure | Verification |
| --- | --- | --- |
| Build the manifest | Run the [indexed projection](run_indexed_projection.py) against the reviewed package index and staged skills. | The receipt identifies the source commit and hashes the index, skills, profile, package records and outputs. Both offline steps must pass before it writes the receipt. |
| Build and verify the graph design | Run the [Neo4j specification exporter](export_neo4j_spec.py). Run it again with its verification option. | A fresh export must match the saved design. The exporter validates the schema and records the exact inputs and tools. |
| Record the inferred RDF | Run [projection retention](retain_projection_outputs.py) against the completed run and the same index. | The command verifies provenance and the inference policy before copying the receipt and inferred triples into the bundle. |
| Check a successful store load | Run the [disposable Neo4j rehearsal](rehearse_neo4j.py) against the indexed projection. | The rehearsal verifies the driver's report, pinned plugins and graph hash. It records the taxonomy query results and the state of the stores after reset. |

Keep the file-only receipt with the reference bundle. Keep the full load
report with the evidence for the rehearsal that produced it. A passing
store load requires its own rehearsal report. The
[projection guide](../../projection/README.md) gives the commands for both.

The migration row records the indexed driver as the successor to the pipeline
entry point. The retention and rehearsal steps above cover the earlier record
action. The predecessor's particular load report has its own file disposition.
