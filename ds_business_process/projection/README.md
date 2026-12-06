# Projection preflight

The reference ontology uses RDF as its master format. The Neo4j projection uses qualified-relation nodes under Rule 4a (DSBP-DEC-0036). Run the projection design checks before preparing a store load.

The [reference profile](reference-profile.json) lists the required ends for each qualified record it checks. The profile uses the exact-one endpoints from the Market Data and Party shapes for series legs, party roles, party relationships and site brand assignments (DSBP-DEC-0177). It also uses the Party and Technical Graph shapes for customer classifications, reported measures and check observations (DSBP-DEC-0182).

The profile reads the object class for `consumes` and `produces` from the pinned Data Product shape. The checker verifies that the active shape targets all subjects of each link and requires an IRI of the expected class. It checks the types already in the RDF graph and leaves the global ranges absent (DSBP-DEC-0186).

Use an assembled bundle with its [staged skill files and receipt](../batches/B71-skill-bundle/README.md). Run this command from the source checkout. Set `preview` to the assembled preview folder.

```sh usage=ds_business_process/batches/B72-release-package-inputs/projection_preflight.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 python ds_business_process/batches/B72-release-package-inputs/projection_preflight.py --release-tree "$preview" --index "$preview/preview-index.json" --profile ds_business_process/projection/reference-profile.json --preview
```

For a reviewed prerelease selection, use its unmarked index and pass `--candidate`. For issued packages, omit both phase flags. The check verifies the package files and skill receipt. It runs the bundled checker against copies of the verified inputs in a temporary directory outside the bundle and source checkout. The version pins come from the index. The command checks that each Turtle graph names the ontology and version in its pin. The command examines files and never opens a store connection.

Exit status 0 means the selected packages pass the projection design rules. Status 1 reports design findings. Status 2 reports invalid inputs or a check that could not run to completion. A passing preflight is required before the projection rehearsal. Inference, Neo4j projection and store comparison are later rehearsal steps.

## Derived projection inputs

Set `authority` to your project's HTTPS authority for the generated identifiers. Set `derived` to a new directory beside the bundle. The RDF store tool assigns identifiers under `/.well-known/genid/` using RDF Dataset Canonicalization. [W3C RDF 1.1, replacing blank nodes with IRIs](https://www.w3.org/TR/rdf11-concepts/#section-skolemization) · [W3C RDF Dataset Canonicalization](https://www.w3.org/TR/rdf-canon/)

```sh usage=ds_business_process/batches/B72-release-package-inputs/projection_preflight.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python ds_business_process/batches/B72-release-package-inputs/projection_preflight.py --release-tree "$preview" --index "$preview/preview-index.json" --profile ds_business_process/projection/reference-profile.json --preview --skolem-authority "$authority" --derived-out "$derived"
```

The command proves that reversing the generated identifiers recovers the source graph. It treats plain strings as `xsd:string` and compares language tags in lowercase. It preserves lexical forms for numbers and other typed values. [RDF 1.1 literal terms](https://www.w3.org/TR/rdf11-concepts/#section-Graph-Literal) It checks the derived graphs with the packaged shapes and records the source and output hashes in `derived-inputs.json`. The manifest records the package phase and the projection design check's exit status. The directory includes the effective `projection-config.json` used for the check and the manifest records its hash. Use status 0 as the gate for projection design readiness.

The [Neo4j JSON Schema](neo4j-spec-schema-1.1.0.json) is the publisher's version 1.1.0, retained byte for byte for offline verification of the future graph specification export. [Neo4j Ontology Graph Specification](https://neo4j.com/docs/ontology-graph-spec/)

## Inspect the package-based run plan

Inspect the plan for the complete package selection. The pin file gives one module and version per line. The commit identifies the source of the assembled selection. Keep the template, generated configuration and outputs in an operator directory outside the checkout and the assembled release. Use a scratch copy of the assembled tree for this inspection. Use Python's `-B` option to avoid writing bytecode files into that copy. [Skill receipt and assembly](../batches/B71-skill-bundle/README.md)

For a file-only plan, prepare `plan-template.json` in the operator directory. Put the effective projection profile from the preflight beside the template. Compare the profile pins with the pin file before you run the command. The index builder fills the run configuration from the pin file. It does not compare the profile. The runner resolves the template paths against the directory of the generated run configuration. Set `robot_jar` to include `project` in the plan. The plan checks the presence of the setting. The actual run checks the jar hash and needs Java. [ROBOT prerequisite](../../skills/ontology-to-lpg/references/running.md)

```json parse
{
  "projection_config": "projection-config.json",
  "robot_jar": "robot.jar",
  "separator": "_",
  "out": "outputs"
}
```

Set `bundle` to the scratch copy of the assembled package directory, `work` to the operator directory, `pins` to the reviewed pin file and `commit` to the source commit. Use the source checkout to generate the run configuration.

```sh usage=ds_business_process/batches/B72-release-package-inputs/build_index.py
python3 -B ds_business_process/batches/B72-release-package-inputs/build_index.py \
    --source "$bundle" --pins "$pins" --commit "$commit" \
    --out "$work/package-index.json" --store-template "$work/plan-template.json" \
    --store-run "$work/run.json"
```

Use the copy of the driver from the staged skill receipt to inspect the two file-producing steps. The driver defaults to external store mode when the template gives no store mode.

```sh usage=skills/ontology-to-lpg/scripts/run_projection.py
uv run --no-project --with rdflib==7.6.0 python -B "$bundle/skills/ontology-to-lpg/scripts/run_projection.py" \
    --config "$work/run.json" --only project,graph-type --plan
```

Expect `project` and `graph-type` to be marked to run. The plan skips every other step and leaves the output directory absent. Use the indexed projection command below to check whether the data can project.

## Build the projection from the verified package selection

From the checkout for the commit named in the package index, set `index` to the index for the selected bundle, `authority` to the HTTPS authority for generated identifiers, `robot` to the pinned ROBOT jar and `output` to a new directory outside the checkout and package. Pass `--preview` for an explicitly marked preview. Use `--candidate` for an unmarked prerelease selection. Omit both flags for issued packages.

```sh usage=ds_business_process/batches/B72-release-package-inputs/run_indexed_projection.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/run_indexed_projection.py \
    --release-tree "$bundle" --index "$index" --profile ds_business_process/projection/reference-profile.json \
    --skolem-authority "$authority" --robot-jar "$robot" --out "$output" --preview
```

The command copies the verified index to `package-index.json`. It keeps the original manifests, catalogs and shapes under `source-records/` and writes the reversible RDF copy under `derived/`. The two projection steps use that copy with the original shapes.

Read `indexed-projection.json` for the source commit, the input and output hashes, and the tools used. The projection manifest records the ROBOT and ELK versions specified in the reference profile. The completion receipt binds the effective profile, the committed operator scripts, the exact jar, and the receipt for the staged driver. The command writes it after both steps pass and their manifests agree with the selected inputs. Retention checks the profile and script hashes against the indexed Git tree. A failed run can leave diagnostic files without this record. Use a new directory for each retry. The clean-store load, comparison and reset rehearsal remains outstanding.

The driver writes an advisory statement and an omission list in `projection/graph-type.cypher`. It generates that file without sending the statement to Neo4j. Applying graph types requires Neo4j Enterprise Edition with Cypher 25. Neo4j introduced graph types in 2026.02 and made them generally available in 2026.06. A graph type constrains only its listed elements. Check the omissions before you rely on a constraint in the graph. [Neo4j Graph Type reference](https://neo4j.com/docs/cypher-manual/25/schema/graph-types/)

## Replace predecessor projection inputs

Use the package index to see which graphs the projection reads. Each selected module names its content, shapes, catalog and manifest, with hashes. The preflight checks the reference profile against that selection and creates the effective configuration. The indexed runner saves the index, original package records, derived RDF and generated run configuration. Use the index to verify the original content files in the input bundle.

| Predecessor role | 1.0 location |
| --- | --- |
| Print the module, shapes and package paths | [Package index builder](../batches/B72-release-package-inputs/build_index.py) and the verified index it writes. |
| Configure Rule 4a for the reference ontology | [Reference profile](reference-profile.json) and the effective configuration the preflight derives from it. |
| Generate the run file for projection and inference | [Indexed projection driver](../batches/B72-release-package-inputs/run_indexed_projection.py) and its saved `offline-run.json`. |
| Verify that the runner reads the pinned inputs | [Package index and driver-plan tests](../batches/B72-release-package-inputs/test_b72_release_package_inputs.py) and [indexed projection tests](../batches/B72-release-package-inputs/test_indexed_projection.py). The file-only rehearsal also runs the staged driver against the verified package. |

Use the file-only steps above to rehearse the RDF transformation, inference and advisory property graph statement. The predecessor store settings, saved store comparisons, and live load and reset steps still need migration. The file ledger will account for the predecessor projection guides, run configuration and test after that work is verified. The file-only command writes its results outside both the source checkout and the input bundle.

## Retain the indexed inference outputs with the release

After the offline driver completes, set `output` to its result directory. Run the retention command against the same assembled package and index. Pass `--preview` only when using a preview index.

```sh usage=ds_business_process/batches/B72-release-package-inputs/retain_projection_outputs.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 python -B \
    ds_business_process/batches/B72-release-package-inputs/retain_projection_outputs.py \
    --run "$output" --release-tree "$bundle" --index "$index" --preview
```

Use the same source checkout as the offline run. The retention command checks the staged skill, original package records, reversible RDF, run configuration and both driver manifests. It copies the completion receipt and kept inferred triples into a new `projection/offline/` folder. Keep the working run directory. It contains the evidence needed to repeat the transfer checks. The file migration audit checks the retained receipt and inference bytes against the selected package and staged skills.
