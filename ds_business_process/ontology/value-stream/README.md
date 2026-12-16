# value-stream: the two value streams

The Value Stream module describes the Commercial Hydrocarbon Lifecycle and Order to Cash. A value stream orders its stages. Each step belongs to a stage, uses one capability and links to the Core process definitions it puts into practice. Those links let the same Core process support several steps without duplicating the process definition. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/value-stream`, which the manifest marks as provisional, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names four dependencies: core, data-product, kpi and party. Its manifest lists the competency queries for question 10. The [regression cases](../../regression/cases.json) also use the module for other questions.

Use the [Commercial Hydrocarbon Lifecycle](../../process-authority/value_stream_commercial_lifecycle.json) to trace commercial activity from deal planning and execution through settlement. Use [Order to Cash](../../process-authority/value_stream_order_to_cash.json) to trace the customer order and its fulfillment through payment. Use the stage sequence to read the exports. The sequence groups the work for review without prescribing its execution order. A handoff requires an explicit flow record. A flow map in the migration records, which stay with the release owner ([why](../../README.md#change-the-ontology)), explains why four predecessor links are absent from the module, under DSBP-DEC-0158 and DSBP-DEC-0326.


## Files

| File | What |
|---|---|
| [value-stream.ttl](value-stream.ttl) | Read the vocabulary, stream definitions, sources and relationships. |
| [value-stream-shapes.ttl](value-stream-shapes.ttl) | Check the RDF structure with SHACL. Run the export checks to verify that linked Core processes, data products and measures resolve. |
| [manifest.json](manifest.json) | Check the module version, dependencies and decision IDs in the [decision register](../../registers/decision-register.md). |
| [CHANGELOG.md](CHANGELOG.md) | The working change log since the predecessor's value-stream module. It still has its pre-release heading and does not list every later decision. |
| README.md | This page. The HTML builder makes README.html from it. |

Outside this folder, [value_stream.schema.json](../../process-authority/schema/value_stream.schema.json) validates the structure of the two JSON exports. A gap record in the same migration records traces the eight notes from the 1.2 exports to their current records.

## Structural definitions

The Open Group's ArchiMate 3.2 reference cards describe a Value Stream as a “sequence of activities that create an overall result for a customer, stakeholder, or end user.” The same page describes a Capability as an “ability that an active structure element, such as an organization, person, or system, possesses.” Its relationship card describes composition as a whole made up of other concepts. These definitions support comparing the module's Value Stream, Capability and stage grouping with the architecture model. The cards give no ontology IRI or equivalence rule for the module's classes. Checked 8 December 2026. The publisher PDF has SHA-256 `0dab858eda810c6bb67926e044951f540ec683dd5c35fbfd849ccffa0ef836df`. [The Open Group, ArchiMate 3.2 Specification Reference Cards, N221, PDF pp. 2 and 5](https://www.opengroup.org/sites/default/files/docs/downloads/n221p.pdf)

| Term | Definition and source scope |
| --- | --- |
| Value Stream | Definition. “An end-to-end arrangement of work in stages that delivers an outcome for a customer or other stakeholder. The stream references the processes that do the work.” Keep the recorded trigger and stage order as parts of the model. In this grouping, stakeholder includes the end user. The stream references Core processes without becoming their parent. |
| Capability | Retain the definition of an enduring ability used across streams and cite the publisher's Capability definition as design evidence for the ability. The local connections to stages and processes express how the reference model uses it. |
| Stage | Definition. “A part of a value stream that groups related units of work and has a position in the stream’s presentation order.” The `sequence` property means “The stage’s presentation position within its value stream, starting at 1.” The exported position supports navigation. An operational handoff requires a separate flow record and its evidence. The separate class and integer position are model choices. |
| Value-stream process | Retain the contextual unit of work and its separately stated links to Core. A stream step may have no stated Core link. The ArchiMate reference card for composition provides a general comparison for grouping work. The publisher does not define this contextual class. The contextual identity, its capability and the allowed Core links come from the model's design. |
| Measure link | Retain the cited association between the step and a measure definition. The link names the referenced measure definition and the relationship kind from the measure-relationship code list. A citation gives the evidence for the association. These fields let readers check why the measure appears in a particular step. DSBP-DEC-0308 records the local design rationale. |

The approved Commercial Hydrocarbon Lifecycle and Order to Cash annotations distinguish stage grouping from operational execution. The publisher catalogue identifies TOGAF Value Streams (G178, April 2022), but the exact guide text could not be verified through the public download. This design uses the directly checked reference cards, the two reviewed stream examples and the module's own design for their respective claims. The cards have a tier 1 record in the [Value Stream structure batch's source list](../../batches/B177-value-stream-structure/sources.csv). Cite the cards only for what they describe. [The Open Group, TOGAF Series Guide: Value Streams](https://publications.opengroup.org/guides/g178)

Test a planning step and an overlapping risk step in the Commercial Hydrocarbon Lifecycle. Both have a stable presentation position. Neither gains a precedence edge from that position. The source or approved model evidence must state an operational handoff before the model records one.

## Regenerate the exports

Run from the repository root with `uv` installed.

```sh usage=ds_business_process/process-authority/build_value_streams.py
uv run --no-project --with rdflib==7.6.0 python ds_business_process/process-authority/build_value_streams.py
```

The builder reads the working RDF for Value Stream, Core, Data Product and KPI. It replaces both JSON files in `ds_business_process/process-authority/`. For a comparison, use `--out-dir` to write to a separate folder. To use versioned packages as inputs, stage each package's main Turtle file at `<module>/<module>.ttl` in one folder and pass that folder to `--ontology-root`. Use the package index to select the versions. The export reads these four input files regardless of the Value Stream manifest's ontology dependency list.

Run competency question 10 to check which Core processes the two streams use. [Question 10a](../../regression/queries/q10a-capability-processes.rq) asks which processes realize a capability. [Question 10b](../../regression/queries/q10b-value-stream-processes.rq) asks which process-map processes take part in a value stream. Compare the results with the [question 10a answers](../../regression/answers/q10a-capability-processes.csv) and [question 10b answers](../../regression/answers/q10b-value-stream-processes.csv). The [export tests](../../batches/B34-value-stream-module/test_authority_exports.py) cover the exports and the builder.

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest. The [change log](CHANGELOG.md) in this folder is the working draft. It does not list every decision applied before the release. The manifest lists the decision IDs.
