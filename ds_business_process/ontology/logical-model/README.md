# Logical Model

Use Logical Model to describe a model's entities, attributes and keys independently of their physical implementation. The module provides the vocabulary and validation profile. A consuming project retains its original export and owns its annotations, source-system bindings and implementation links. Keep each original export byte for byte. Give the export and annotation graph separate identities so more than one export can keep its source metadata. [Vocabulary](logical-model.ttl) · [Shapes](logical-model-shapes.ttl) · [Manifest](manifest.json)

## Prepare a model graph

1. Give the `dsbp:LogicalModel` an IRI, a stable `dcterms:identifier`, and a language-tagged `rdfs:label`. Keep a mapping from each source identifier to its entity IRI if the export tool changes IRIs when names change.
2. Declare each entity as an `owl:Class` with an IRI. Link the entity to its model with `dsbp:inModel`. Declare each attribute as an `owl:DatatypeProperty` with an IRI and set `rdfs:domain` to its entity. Use `dsbp:describes` for a recorded business concept. Use `dsbp:sourceSystem` for the recorded system or a reference system category.
3. Link the entity to a key IRI with `dsbp:logicalKey`. Set the primary or alternate `dsbp:logicalKeyKind`. Use `dsbp:keyAttributes` to link the key to an RDF list of its attributes in declared order.
4. To map an attribute to a business term, use `dcterms:subject` on its property shape and use `sh:path` to identify the attribute. Attach that property shape with `sh:property` and target the entity with `sh:targetClass`.
5. Add `dsbp:implementedBy` when the model records an implementation as a data product or platform table. An absent link means the model records no implementation.

The [synthetic customer model](../../batches/B61-logical-model/fixtures/customer-keys.ttl) shows these links and a compound key. Validate the model with the Logical Model shapes and the graphs that define its referenced targets. The key checks validate the recorded declarations and attribute order. Enforce uniqueness separately on the deployed data. Migration and verification of the exporter adapter remain open. The store load still needs a rehearsal.

## Replay the questions

Load the logical model into the default graph. Q51 reads the Party vocabulary from the named graph `https://w3id.org/ds-bp/ontology/modules/party`. Q53 reads declared keys for entities that describe a customer account. Supply the model's property shapes and referenced controlled terms in the default graph for Q54a and Q54b. Check that the input contains declared attributes before interpreting an empty Q54b result.

Q55a leaves the implementation cell blank when the model records no link. Its kind cell requires a target typed `dsbp:Table` or `dprod:DataProduct`. Q55b lists entities without an implementation link. Check that the input contains entities before interpreting an empty Q55b result. [Logical Model tests and evidence](../../batches/B61-logical-model/README.md) · [Package rehearsal](../../batches/B72-release-package-inputs/README.md#run-the-package-questions)

Q73 uses a separate synthetic fuel traceability example. It reads the operator, consignment, transaction energy, declaration and certificate from the example's local terms. A deployment that adapts the query must bind its own identifiers. [Q73](../../regression/queries/q73-fuel-sustainability-evidence.rq) · [Fuel sustainability fixture](../../batches/B61-logical-model/fixtures/fuel-sustainability-evidence.ttl)
