# logical-model: entities, attributes and keys

Use Logical Model to describe a model's entities, attributes and keys independently of their physical implementation. The module provides the vocabulary and validation profile. A consuming project retains its original export and owns its annotations, source-system bindings and implementation links. Keep each original export byte for byte. Give the export and annotation graph separate identities so more than one export can keep its source metadata. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/logical-model`, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names three dependencies: core, party and system. Its manifest lists the competency queries for questions 51, 52, 53, 54 and 55. The [regression cases](../../regression/cases.json) also use the module for other questions. [Vocabulary](logical-model.ttl) · [Shapes](logical-model-shapes.ttl) · [Manifest](manifest.json)

## Files

| File | What |
|---|---|
| [logical-model.ttl](logical-model.ttl) | The vocabulary: the `LogicalModel` class, the annotation properties that link entities, attributes, keys, business concepts, source systems and implementations, and the list of logical key kinds. |
| [logical-model-shapes.ttl](logical-model-shapes.ttl) | Five SHACL node shapes. They check the model, entity annotations, declared attributes, logical keys and their ordered attributes, and the placement of business-term mappings. |
| [build_logical_model.py](build_logical_model.py) | The adapter that builds deployment annotations beside byte-preserved ER Studio Turtle exports. The next sections show how to run it. |
| [manifest.json](manifest.json) | The version, ontology IRI, dependencies, competency queries and file hashes. |
| README.md | This page. The HTML builder makes README.html from it. |

## Prepare a model graph

1. Give the `dsbp:LogicalModel` an IRI, a stable `dcterms:identifier`, and a language-tagged `rdfs:label`. Keep a mapping from each source identifier to its entity IRI if the export tool changes IRIs when names change.
2. Declare each entity as an `owl:Class` with an IRI. Link the entity to its model with `dsbp:inModel`. Declare each attribute as an `owl:DatatypeProperty` with an IRI and set `rdfs:domain` to its entity. Use `dsbp:describes` for a recorded business concept. Use `dsbp:sourceSystem` for the recorded system or a reference system category.
3. Link the entity to a key IRI with `dsbp:logicalKey`. Set the primary or alternate `dsbp:logicalKeyKind`. Use `dsbp:keyAttributes` to link the key to an RDF list of its attributes in declared order.
4. To map an attribute to a business term, use `dcterms:subject` on its property shape and use `sh:path` to identify the attribute. Attach that property shape with `sh:property` and target the entity with `sh:targetClass`.
5. Add `dsbp:implementedBy` when the model records an implementation as a data product or platform table. An absent link means the model records no implementation.

The [synthetic customer model](../../batches/B61-logical-model/fixtures/customer-keys.ttl) shows these links and a compound key. Validate the model with the Logical Model shapes and the graphs that define its referenced targets. The key checks validate the recorded declarations and each key's ordered attribute list. Enforce uniqueness separately on the deployed data. The store load still needs a rehearsal.

## Build from an ER Studio export

Use [the adapter](build_logical_model.py) with the selected package index. The
adapter checks that each asserted link target has an expected type and is not
deprecated, then validates the export, annotations and deployment declarations
with the selected Logical Model and System shapes. A doubtful row
adds the model membership and reports the doubt. The adapter skips its proposed
links.

From the repository root, set `bundle` to the assembled package directory and
`out` to a new destination inside an existing directory. Run the sample with
the [export and link table](../../batches/B61-logical-model/fixtures/er-studio).

```sh usage=ds_business_process/ontology/logical-model/build_logical_model.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl python ds_business_process/ontology/logical-model/build_logical_model.py \
  --source "$bundle" --index "$bundle/package-index.json" \
  --export ds_business_process/batches/B61-logical-model/fixtures/er-studio/example-export.ttl \
  --links ds_business_process/batches/B61-logical-model/fixtures/er-studio/example-links.csv \
  --model example-logical-model --title "An example logical model" \
  --model-base https://example.org/logical-model/ --out "$out" --write
```

Use your deployment's model base IRI for real models. For a marked preview, give
its index and pass `--preview`. Use `--verify` in place of `--write` to compare
the files with a fresh build. Repeat the export, links, model and title
arguments together to check several models for shared identities in one build.

For a compound key, pass `--key-order` with the columns `model`, `key_shape`,
`position` and `attribute`. List the attribute IRIs in declared order, starting
at 1. The adapter checks that this is the same set declared by the export. To
resolve local system or table bindings, pass their Turtle declarations with
`--deployment-graph`. Keep those declarations in the deployment namespace.

The output contains a byte copy of the export and a separate annotation graph.
The adapter reads the export's key declarations and leaves execution of the
vendor's uniqueness queries to the deployment.

## Build a named-graph dataset

Add `--with pyoxigraph==0.5.13` to the adapter's uv command and pass
`--named-graphs`. The build adds `model-dataset.nq` to the regular outputs.
The model IRI ends in its slug. Its `/export` and `/annotations` graph IRIs
identify the two validated source graphs. The dataset uses canonical N-Quads
so the same inputs give the same bytes, including when RDF lists use blank
nodes. The original Turtle export still keeps its source bytes.

Use `--named-graphs --verify` to compare the dataset and the two Turtle
files with a fresh build. Keep the output and its inputs in the deployment
workspace. The dataset is the input to the dedicated Fuseki model workflow below.
Use the offline Databricks check below to verify the row encoding. For Neo4j, see
[Rehearse a Logical Model overlay](../../projection/README.md#rehearse-a-logical-model-overlay).

## Rehearse model graphs in Fuseki

Start with a dedicated loopback Fuseki dataset that holds the verified
reference package. Use the reviewed model dataset and its SHA-256 from the
deployment record. Set `models` to the N-Quads file, `model_hash` to that
digest and `fuseki_dataset` to the dataset URL. Set `bundle` and `index` to
the same reference selection that the adapter validated. The example uses a
marked preview.

```sh usage=ds_business_process/batches/B72-release-package-inputs/load_fuseki.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/load_fuseki.py load \
    --release-tree "$bundle" --index "$index" --dataset "$fuseki_dataset" --preview \
    --model-dataset "$models" --model-sha256 "$model_hash"
```

Run the same command with `check` to compare the reference and model
contents. A repeat load of the same selection reports success without a
write. To replace the model graphs, use `replace`, supply the new model
dataset and digest, and add `--previous-model-dataset` and
`--previous-model-sha256` for the existing model selection.

To remove the model graphs, use `reset` with the model selection the
dataset holds. The command verifies the combined starting selection, drops
only the model graphs, and compares the remaining reference graph contents.
A repeat reset succeeds when the dataset already holds just the reference
package. Hold exclusive write access for load, replace and reset. Keep the
reference-package and model observations with their respective selection
records.

Use disposable stores to rehearse this procedure. Target store changes
follow release and deployment approval.
[Store rehearsal](../../projection/ontology-stores-runbook.md)

## Rehearse model rows for Databricks

Use the same reference selection and reviewed model dataset. Set
`bundle`, `index`, `models` and `model_hash` as in the Fuseki example.
Run the row check locally.

```sh usage=ds_business_process/batches/B72-release-package-inputs/rehearse_databricks.py
uv run --no-project --with rdflib==7.6.0 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/rehearse_databricks.py \
    --release-tree "$bundle" --index "$index" --preview \
    --model-dataset "$models" --model-sha256 "$model_hash"
```

The report records the model digest and verifies the combined reference and
model contents after reconstructing RDF from the seven Delta columns. It
runs without a Spark session or a workspace connection.

After release and deployment approval, the workspace owner can supply the
model file and digest in the notebook's `model_dataset` and `model_sha256`
fields. Use `previous_model_dataset` and `previous_model_sha256` when
replacing a selection that already includes a model. Set the previous
bundle and index to the verified reference selection currently held by
the table. Keep the same reference package when changing models alone.

With model inputs, the notebook's reset checks the combined contents and
restores the reference selection through a verified replacement. A second
model reset succeeds when the reference selection already matches. Run
the read-only check with the model fields empty after a model reset.
The release owner runs the first target load.
[Databricks notebook procedure](../../projection/README.md#first-databricks-load)

## Replay the questions

Load the logical model into the default graph. Q51 reads the Party vocabulary from the named graph `https://w3id.org/ds-bp/ontology/modules/party`. [Q53](../../regression/queries/q53a-logical-customer-keys.rq) reads the declared key attributes in list order. Supply the model's property shapes and referenced controlled terms in the default graph for Q54a and Q54b. Check that the input contains declared attributes before interpreting an empty Q54b result.

Q55a leaves the implementation cell blank when the model records no link. Its kind cell is blank unless the target is typed `dsbp:Table` or `dprod:DataProduct`. [Q55b](../../regression/queries/q55b-not-implemented.rq) asks which logical entities have no recorded implementation. Check that the input contains entities before interpreting an empty Q55b result. [Logical Model tests and evidence](../../batches/B61-logical-model/README.md) · [Package rehearsal](../../batches/B72-release-package-inputs/README.md#run-the-package-questions)

Q73 uses a separate synthetic fuel traceability example. It asks which operator recorded the consignment transaction, with what energy and sustainability evidence. The query uses the example's local namespace. A deployment that adapts the query must replace those terms with its own. [Q73](../../regression/queries/q73-fuel-sustainability-evidence.rq) · [Fuel sustainability fixture](../../batches/B61-logical-model/fixtures/fuel-sustainability-evidence.ttl)

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest.
