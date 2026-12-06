# Package shapes

The preview builder validates each package's shapes against that package and the versions of the packages it depends on. It then validates all selected module graphs together against all their shapes. The second check catches constraints that target records outside the module that defines the shape. The package index lists the versions, files and hashes the check uses. [W3C SHACL, Validation and Graphs](https://www.w3.org/TR/shacl/#validation)

Run the combined check from the checkout that built the package. Set `preview` to the absolute path of the assembled preview.

```bash usage=ds_business_process/batches/B72-release-package-inputs/check_combined_shapes.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyyaml==6.0.3 python ds_business_process/batches/B72-release-package-inputs/check_combined_shapes.py --release-tree "$preview" --index "$preview/preview-index.json" --preview
```

Use the reviewed index and omit `--preview` when checking a reviewed release. A passing check reports the module count and source commit. A failure reports the focus node and constraint message.

The combined check uses the reference package graphs with no added entailment regime. Run the [competency replay](../regression/README.md) for cases that add fixtures or use named graphs. Core's [package shapes](../ontology/core/core-shapes.ttl) check controlled values and the links between recorded facts, their triples and their evidence. Other modules ship their own constraints.

Use the [release checks](README.md) for V1 to V9 and the consistency graph.
