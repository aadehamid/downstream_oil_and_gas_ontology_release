# data-product: data product declarations

A data product declares the datasets and service ports it uses or exposes, its lifecycle status and its domain. A run can identify which dataset it generated. Process ownership comes from a declared production relationship. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/data-product`, which the manifest marks as provisional. The module defines no terms of its own. It uses terms from the OMG Data Product Ontology and DCAT, and `dsbp:` terms that Core and Value Stream define. Its manifest names one dependency, core, for process identifiers and the source access-date property. Its manifest lists the competency queries for questions 7 and 59. The [regression cases](../../regression/cases.json) also use the module for other questions.

[Question 7a](../../regression/queries/q07a-process-data-products.rq) asks which data products each process produces or consumes. The examples cover value-stream steps and direct links on core processes. DSBP-DEC-0167 lets the shapes accept both. [Question 7b](../../regression/queries/q07b-no-owning-process.rq) asks which data products have no owning process. [Question 59](../../regression/queries/q59a-declared-input-status-domain.rq) asks which declared inputs, lifecycle statuses and data domains each data product records.

The reference profile uses the Object Management Group's Data Product Ontology 1.0 beta 2, which DSBP-DEC-0411 adopts. The manifest records the version URI and the ontology cites the retrieved Turtle artifact. The competency examples use synthetic products. The migration records, which stay with the release owner ([why](../../README.md#change-the-ontology)), record what happened to each predecessor company portfolio and implementation file. DSBP-DEC-0365 approves the exclusions and supersessions.

- [OMG Data Product Ontology](https://www.omg.org/spec/DPROD/)

## Files

| File | What |
|---|---|
| [data-product.ttl](data-product.ttl) | The profile's ontology header, with bibliographic records for the OMG Data Product Ontology version it uses and the Turtle file retrieved on 2026-12-04. |
| [data-product-shapes.ttl](data-product-shapes.ttl) | Three SHACL node shapes. They check a data product's declared input and output datasets and ports, lifecycle status and domain, and require that a process which produces or consumes a product is a live Core process or a value-stream step. If the step has a `realizes` link, its target must be a live Core process. The shapes do not require that link. |
| [manifest.json](manifest.json) | The version, ontology IRI, dependency, proposed decision, owed items, competency queries, reference vocabulary version and file hashes. |
| README.md | This page. The HTML builder makes README.html from it. |

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest.
