# Data product profile

DSBP-DEC-0411 approves the eight-term reference profile proposed in DSBP-DEC-0153. The approved profile uses DataProduct and DataProductLifecycleStatus and the six properties for domain, lifecycle status, input and output datasets, and input and output ports. Use DCAT to type the datasets and ports. Deployment carries company product records, pricing and the runtime bindings for measure values. The eight terms and the released SHACL constraints were checked against the pinned OMG ontology. [2026-06-01 publisher Turtle](https://www.omg.org/spec/DPROD/20260601/dprod-ontology.ttl)

The batch tested the proposed adoption of OMG Data Product Ontology 1.0 beta 2 under DSBP-DEC-0153. The version IRI names the ontology version. The source URL identifies the Turtle file that was read. It checks the types of declared input and output datasets, input and output service ports, and lifecycle status. Domain identifiers must be IRIs. A run that generated an output does not establish which process owns the product.

The draft tests a proposed expansion of Value Stream’s `produces` and `consumes` relations to direct links on core processes. The competency examples exercise those relations with sample products. They cover production and consumption by live Core processes and Value Stream steps, products without a producing process, and a product with both kinds of declared input. Core concepts classified as capabilities can take part. Structural anchors and retired concepts cannot serve as process links. The sample graph stays with the tests.

The term map accounts for the old module's 149 terms and eight source records. It names the reference successors for the old product class and the reverse production and consumption predicates. The first 86 rows account for links from legacy product, portfolio and platform resources, and links from Value Stream to company products. The separate relationship ledger records their dispositions.

The file map accounts for 33 predecessor files. The combined preview includes the Data Product changelog, catalog and JSON-LD. The viewer reads the packaged profile. The owner approved the exclusion rows for the company portfolio and pricing implementation in DSBP-DEC-0365.

## Check the profile

From the repository root, run the batch builder to regenerate the manifest and term map. The batch test compares both files with a fresh build and validates the example graph with the profile shapes.

The normal validator runs V1 through V9 on the draft. Its reasoner checks the draft and fixture with the selected Core graph. V4 checks both the Data Product and Value Stream shapes in one run. V6 checks the draft header’s source records. The query fixtures exercise both proposed placement routes.

## Production and consumption links

Core processes and Value Stream steps can declare products they produce or consume. The profile checks the two subject placements and the Data Product type with SHACL. The Value Stream definitions leave the RDFS domain and range open for these two properties. An asserted Core link therefore leaves the process's class as Core. This is the candidate rule under DSBP-DEC-0167. The companion ledger traces the forward relations and the package dependencies. The company portfolio and its deployment bindings stay with the company layer. [RDF Schema domain and range](https://www.w3.org/TR/rdf-schema/#ch_domain) · [SHACL logical constraints](https://www.w3.org/TR/shacl/#OrConstraintComponent) · [OMG DPROD](https://www.omg.org/spec/DPROD/20260601/dprod-ontology.ttl)
