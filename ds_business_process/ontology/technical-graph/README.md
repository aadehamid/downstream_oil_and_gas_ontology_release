# Technical Graph

Use Technical Graph to describe the evidence a deployment records about asset versions, executions, reported measures and data quality. Put observed records in the deployment's graph. Data Product describes intended design. [Vocabulary](technical-graph.ttl) · [Shapes](technical-graph-shapes.ttl) · [Manifest](manifest.json)

## Record what ran and what it produced

1. Identify the technical object and each observed version. Link a reported measure to its exact definition and the output version from which it was reported.
2. Record the activity that generated an output and link the activity to its builder plan. Use `dsbp:builtBy` for the designated builder. An observed run and a designated plan answer different questions.
3. Record derivations from output versions to the input versions that contributed to them. A run can use several inputs without every input contributing to every output.
4. Give each evaluated quality assertion an observation. The latest refresh query uses the latest completed run that wrote the asset and belongs to its recorded builder. It distinguishes observed failures, unknown evaluations and missing checks.
5. If a deployment records a replacement, use `dcterms:replaces` and check the replacement links for cycles.

The lineage tests distinguish recorded direct derivation from downstream reachability. The replacement and builder tests exercise both declared links and observed activities. [Lineage and refresh fixtures](../../batches/B62-technical-graph/README.md) · [Replacement and builder questions](../../batches/B62-technical-graph/README.md#replacement-and-designated-builders)

## Compare a deployment with its design

Use an explicit design link to compare recorded architecture layers. The deployment defines the layer scheme and mapping properties. Use the design link, a declared production link and a process's RACI Accountable assignment to trace accountability. Questions about which deployed assistant or report serves a measure stay in the deployment under DSBP-DEC-0061. [Layer comparison](../../batches/B62-technical-graph/README.md#deployed-architecture-layers) · [Accountability](../../batches/B62-technical-graph/README.md#deployed-object-accountability) · [Decision register](../../registers/decision-register.md)

Run the [package rehearsal](../../batches/B72-release-package-inputs/README.md#run-the-package-questions) to check the saved answers with synthetic deployment records.
