# Package shapes

The preview builder validates each package's shapes against that package and the versions of the packages it depends on. It then validates all selected module graphs together against all their shapes. The second check catches constraints that target records outside the module that defines the shape. The package index lists the versions, files and hashes the check uses. [W3C SHACL, Validation and Graphs](https://www.w3.org/TR/shacl/#validation)

Run the combined check from the checkout that built the package. Set `preview` to the absolute path of the assembled preview.

```bash usage=ds_business_process/batches/B72-release-package-inputs/check_combined_shapes.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/check_combined_shapes.py --release-tree "$preview" --index "$preview/preview-index.json" --preview
```

Use the reviewed index and omit `--preview` when checking a reviewed release. A passing check reports the module count and source commit. A failure reports the focus node and constraint message.

The combined check uses the reference package graphs with no added entailment regime. Run the [competency replay](../regression/README.md) for cases that add fixtures or use named graphs. The [package tests](../batches/B72-release-package-inputs/test_b72_release_package_inputs.py) also run the combined shapes with a synthetic deployment. The tests reject a process link to an undefined product and a customer class placed under Person or Organization.

## Package dependency checks

Add `--package-closures` to check each package's shapes against that package and its declared dependencies. The index must list the complete release. A package can pass in the combined check while failing on its own if it uses a term from a package it does not declare.

Use the pinned 1.2 checkout at `ddf6b68` to verify its shipped package history. Run `python -m pytest -q -rs business_architecture/ontology/validation/test_release_package_shapes.py` there with pytest, RDFLib and pySHACL installed. Repeat the command with `EPM_PINNED_ONLY=1` to run the predecessor inventory tests. They check that the archived tree holds the newest and previous versions its inventory requires. It reports a skip for an archive package if that archive's dependency versions are unavailable. [Predecessor package test](https://github.com/aadehamid/downstream_oil_and_gas_ontology_release/blob/ddf6b68b614c8ae5cdaeb935fe435562bf2678d0/business_architecture/ontology/validation/test_release_package_shapes.py)

## Controlled values

Core and Organization check each controlled-value assignment, including assignments whose subjects have no type. A value must belong to the scheme its property names. RACI values must also come from the four levels shipped with the Organization module. See the [Core shapes](../ontology/core/core-shapes.ttl), the [Organization shapes](../ontology/organization/organization-shapes.ttl) and [W3C SHACL](https://www.w3.org/TR/shacl/#targetObjectsOf).

The Core term map records the retirement of the scoped-sequence property and its list under DSBP-DEC-0097. The continuing checks include the Core business domain and evidence basis. [Core term map](../migration/core-term-map.csv)

Core's package shapes also check the links between recorded facts, their triples and their evidence. Use the [release checks](README.md) for V1 to V9 and the consistency graph.
