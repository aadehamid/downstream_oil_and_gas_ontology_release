# data-product: data product declarations

A data product declares the datasets and service ports it uses or exposes, its lifecycle status and its domain. A run can identify which dataset it generated. Process ownership comes from a declared production relationship. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/data-product`, which the manifest marks as provisional, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names one dependency, core, for process identifiers and the source access-date property. It answers competency questions 7 and 59.

Competency question 7 returns products a process produces or consumes. The examples cover value-stream steps and the proposed links on core processes. Direct core links depend on the Value Stream schema update. A product with a recorded execution or a consumer may still have no owning process. Question 59 returns the declared inputs and any lifecycle status and domain recorded for the product.

This release candidate proposes the Object Management Group's Data Product Ontology 1.0 beta 2 for the reference profile. The manifest records the version URI and the ontology cites the retrieved Turtle artifact. The competency examples use synthetic products. Company portfolios and their implementation files have proposed dispositions in the migration map.

- [OMG Data Product Ontology](https://www.omg.org/spec/DPROD/)
- [Migration file map](../../migration/data-product-files.csv)

## Files

| File | What |
|---|---|
| [data-product.ttl](data-product.ttl) | The profile's ontology header, with bibliographic records for the OMG Data Product Ontology version it proposes and the Turtle file retrieved on 2026-12-04. |
| [data-product-shapes.ttl](data-product-shapes.ttl) | Three SHACL node shapes. They check a data product's declared input and output datasets and ports, lifecycle status and domain, and require that a process which produces or consumes a product is a live Core process or a value-stream step that realizes one. |
| [manifest.json](manifest.json) | The version, ontology IRI, dependency, proposed decision, owed items, competency queries, reference vocabulary version and file hashes. |
| README.md | This page. The HTML builder makes README.html from it. |

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest.
