# Logical Model

Use Logical Model to describe a model's entities, attributes and keys independently of their physical implementation. The module provides the vocabulary and validation profile. A consuming project retains its original export and owns its annotations, source-system bindings and implementation links. Keep each original export byte for byte. Give the export and annotation graph separate identities so more than one export can keep its source metadata. [Vocabulary](logical-model.ttl) · [Shapes](logical-model-shapes.ttl) · [Manifest](manifest.json)

## Prepare a model graph

1. Give the model a stable identifier and a label. Keep a mapping from each source identifier to its entity IRI if the export tool changes IRIs when names change.
2. Link each entity to its model with `dsbp:inModel`. Use `dsbp:describes` for a recorded business concept. Use `dsbp:sourceSystem` for the recorded system or a reference system category.
3. Describe a primary or alternate key with `dsbp:logicalKey` and `dsbp:logicalKeyKind`. Put its attributes in an RDF list in the order declared by the model.
4. To map an attribute to a business term, use `dcterms:subject` on its property shape and use `sh:path` to identify the attribute. Attach that property shape to the correct entity's node shape.
5. Add `dsbp:implementedBy` when the model records an implementation as a data product or platform table. An empty result means the graph records no implementation.

The [synthetic customer model](../../batches/B61-logical-model/fixtures/customer-keys.ttl) shows these links and a compound key. Validate the model with the Logical Model shapes and the graphs that define its referenced targets. The key checks validate the recorded declarations and attribute order. Enforce uniqueness separately on the deployed data. Verification of the exporter adapter and store load is still pending.

## Replay the questions

The regression finds the model's entities about Party, their recorded source systems, their keys, the recorded business terms and their implementations. The Party question uses the Party vocabulary in its own named graph. The missing-link queries read the model graph directly. [Logical Model tests and evidence](../../batches/B61-logical-model/README.md) · [Package rehearsal](../../batches/B72-release-package-inputs/README.md#run-the-package-questions)
