# Projection pipeline migration

The protected pipeline built a manifest and a Neo4j design from repository
packages. It also recorded the inferred triples and a summary after a
successful Neo4j load. The 1.0 procedures use the verified package index.

| Earlier action | Current procedure | Verification |
| --- | --- | --- |
| Build the manifest | Run the [indexed projection](run_indexed_projection.py) against the reviewed package index and staged skills. | The receipt identifies the source commit and hashes the index, skills, profile, package records and outputs. Both offline steps must pass before it writes the receipt. Retention checks the saved manifest's output hash and recomputes its RDF and shapes fingerprints from the recorded inputs. |
| Build and verify the graph design | Run the [Neo4j specification exporter](export_neo4j_spec.py). Run it again with its verification option. | A fresh export must match the saved design. The exporter validates the schema and records the exact inputs and tools. |
| Record the inferred RDF | Run [projection retention](retain_projection_outputs.py) against the completed run and the same index. | The command verifies provenance and the inference policy before copying the receipt and inferred triples into the bundle. This file-only step can finish before the disposable store rehearsal. |
| Check a successful store load | Run the [disposable Neo4j rehearsal](rehearse_neo4j.py) against the indexed projection. | The live rehearsal verifies the driver's report, pinned plugins and graph hash. It records the taxonomy query results and the state of the stores after reset. |

Keep the file-only receipt with the reference bundle. The full projection
manifest stays in the operator's indexed run directory. Its hash is one of
the receipt's outputs. The receipt and manifest together preserve the report
binding to the verified RDF bytes and shapes.

The rehearsal copies the indexed outputs by hash and rechecks them after the
driver runs. The staged skill's `build.py check-report` compares the load
report's input and shapes fingerprints with the copied manifest. It requires
a passing report, zero graph SHACL violations, a detected mutant, zero lost
or added round-trip triples and matching shuffled and sorted hashes. It
checks lossless renaming when the mapping renames elements or the report
claims a rename. The rehearsal checks that the copy step reports the same
validated graph hash. A plan records proposed steps. A live run records
validated results and the hashes of the evidence files.

Use the [projection guide](../../projection/README.md) for the file-only
build, the disposable store rehearsal and the current content sync
procedure. The migration row records the indexed driver as the successor to
the pipeline entry point. The retention and rehearsal steps above cover the
earlier record action. The [predecessor load report](../../projection/predecessor-projection-report.json)
preserves the 1.2 baseline's counts, validation results and tool versions
from the protected commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0`. Its
migration preserves the original bytes and file mode. Use evidence from a
rehearsal of the selected 1.0 package to assess that package's store load.

## Where the pipeline tests moved

| Earlier test group | Current checks |
| --- | --- |
| Rules | The [projection rules tests](../../../skills/ontology-to-lpg/scripts/test_projection.py) and [driver tests](../../../skills/ontology-to-lpg/scripts/test_run_projection.py) check declarations, ranges, cardinality, identifiers and stale exceptions. The [indexed projection tests](test_indexed_projection.py) exercise the reference prefix and measure link rules, SPARQL targets on inferred facts, and the dispositions of the two predecessor-only relationship types. |
| Build | [Indexed projection tests](test_indexed_projection.py) bind the run to the verified package and reject changed inputs. [Retention tests](test_retain_projection_outputs.py) check the manifest and validate retained inferences. The staged skill also tests release selection, canonical RDF output and verification after an input changes. |
| Report | [Neo4j specification tests](test_export_neo4j_spec.py) exercise shape and design changes. [Neo4j rehearsal tests](test_rehearse_neo4j.py) verify that the load report belongs to the indexed inputs and that copied graph hashes match. |
| Record | [Retention tests](test_retain_projection_outputs.py) refuse incomplete runs and changed proof, and compare previously retained bytes after a refusal. The [skill's recording tests](../../../skills/ontology-to-lpg/scripts/test_release_record.py) reject changed graph and report evidence. [Neo4j rehearsal tests](test_rehearse_neo4j.py) refuse skipped steps and unverified reports. The full manifest stays with the operator's run. The bundle keeps the verified receipt and retained inferences. |

Run the project tests with `scripts/check-dsbp.sh`. The full
`scripts/check.sh` also runs the skill tests. Use the staged skill version
named in the release for the indexed projection. The check of the actual
package selection runs during that projection. Keep the indexed projection
command log and its `indexed-projection.json` receipt. That run expects no
release exceptions. The disposable Neo4j rehearsal verifies the assembled
release through the driver and the pinned plugins.
