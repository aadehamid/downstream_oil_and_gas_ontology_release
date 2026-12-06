# Technical Graph

Use Technical Graph to describe the evidence a deployment records about asset versions, executions, reported measures and data quality. Put observed records in the deployment's graph. Data Product describes intended design. [Vocabulary](technical-graph.ttl) · [Shapes](technical-graph-shapes.ttl) · [Manifest](manifest.json)

Use the [process-run profile](../../profiles/process-run/README.md) when a deployment records a run of a Core process. Technical Graph records execution of data assets and builders.

## Record what ran and what it produced

1. Identify the technical object and each observed version. Link a reported measure to its exact definition and the output version from which it was reported.
2. Record the activity that generated an output and link the activity to its builder plan. Use `dsbp:builtBy` for each designated builder. An observed run and a designated plan answer different questions.
3. Record derivations from output versions to the input versions that contributed to them. A run can use several inputs without every input contributing to every output.
4. Give each evaluated quality assertion an observation. Record the completion time of every completed builder run with a UTC offset or Z. The latest refresh query compares all completed writes by an asset's designated builders. If any of those writes lacks one usable completion time, the query leaves the asset's latest write undetermined. It distinguishes observed failures, unknown evaluations and missing checks for the writes it can date. Q46b reports checks on the exact versions behind a reported measure. Match by asset for current status and read the version IDs before applying a check to a reported measure.
5. If a deployment records a replacement, use `dcterms:replaces` and check the replacement links for cycles.

The lineage tests distinguish recorded direct derivation from downstream reachability. Q47b traces direct derivation from a recorded database version to an output and names the source system. Q71 reads declared replacement links. Q72 reads each designated builder. Q71b tests cycle detection by adding the broken replacement fixture to the valid asset transition example. The valid example returns no cycle rows. The lineage and refresh fixtures exercise observed runs. [Lineage and refresh fixtures](../../batches/B62-technical-graph/README.md) · [Replacement and builder questions](../../batches/B62-technical-graph/README.md#replacement-and-designated-builders)

## Compare a deployment with its design

Use a qualified DCAT relationship with the deployment-defined design-link role to identify the design. The deployment defines a layer scheme and two layer properties. The properties assign concepts from that scheme to the design and deployed object. Use the design link, a declared production link and a process's RACI Accountable assignment to trace accountability. Questions about which deployed assistant or report serves a measure belong in the company layer under DSBP-DEC-0061. [Layer comparison](../../batches/B62-technical-graph/README.md#deployed-architecture-layers) · [Accountability](../../batches/B62-technical-graph/README.md#deployed-object-accountability) · [Decision register](../../registers/decision-register.md)

Use the Technical Graph vocabulary in the default graph for the asset transition and deployment queries. Load KPI definitions when validating reported measures. The accountability replay also loads Core, Organization, Value Stream and Data Product. To validate its design and placement records, include the Integration vocabulary and shapes. In Q48, Q48b, Q49 and Q71, bind the `profile:` terms to the deployment’s role and layer identifiers before running on deployment data. [Replay inputs](../../regression/cases.json)

Run the [package rehearsal](../../batches/B72-release-package-inputs/README.md#run-the-package-questions) to check the saved answers with synthetic deployment records.
