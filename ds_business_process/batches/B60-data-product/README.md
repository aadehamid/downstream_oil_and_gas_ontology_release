# Data product profile

The draft tests the proposed adoption of OMG Data Products Ontology 1.0 beta 2 under DSBP-DEC-0153. The version IRI names the ontology version. The source URL identifies the Turtle file that was read. It checks the types of declared input and output datasets, input and output service ports, and lifecycle status. Domain identifiers must be IRIs. A run that generated an output does not establish which process owns the product.

The draft tests a proposed expansion of Value Stream’s `produces` and `consumes` relations to direct links on core processes. The competency examples exercise those relations with sample products. They cover a process that produces one product and consumes another, products without a producing process, and a product with both kinds of declared input. The sample graph stays with the tests.

The term map accounts for the old module's 149 terms and eight source records. It names the reference successors for the old product class and the reverse production and consumption predicates. The first 86 rows account for links from legacy product, portfolio and platform resources, and links from Value Stream to company products. The separate relationship ledger records their dispositions.

The file map accounts for 33 predecessor files. The reference package still needs its rendered guide, changelog, catalog and JSON-LD. The exclusion rows for the company portfolio and pricing implementation await owner approval.

## Check the profile

From the repository root, run the batch builder to regenerate the manifest and term map. The batch test compares both files with a fresh build and validates the example graph with the profile shapes.

The normal validator runs V1 through V9 on the draft. Its reasoner checks the profile fixture with the working core. The query fixtures exercise both proposed placement routes.
