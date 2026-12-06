# Technical Graph recovery

The manifest records the verified preview used for recovery and the hashes of the current graph and shapes. The graph defines asset versions, builder runs and quality observations. The test fixture has synthetic runs and outputs. Operational records belong in the consuming project.

Question 45 follows recorded derivations from a reported output to its input versions. The fixture also has a shared run that uses inputs without recording a derivation for one output. That output has no recorded input in the answer. The query can use a qualified derivation when the recorded activity matches the output's run. [PROV-O](https://www.w3.org/TR/prov-o/) · [PROV Constraints](https://www.w3.org/TR/prov-constraints/)

OpenLineage's version 1-2-0 quality assertion schema distinguishes a failed check from a test that could not be evaluated or did not run. Question 46 finds the latest completed write across an asset's designated builder plans. It returns each write at the latest recorded instant. The fixture returns a failed warning, an explicitly unknown result and an asset with no recorded check. Question 47 distinguishes downstream reachability from a recorded direct derivation. The term map accounts for the 43 predecessor terms. The remaining file migration dispositions and the release package remain open. [OpenLineage quality assertion schema](https://openlineage.io/spec/facets/1-2-0/DataQualityAssertionsDatasetFacet.json)

The refresh fixture contains two writes at the same instant, expressed with different UTC offsets. The saved answer includes both. A completed builder run requires one end time with an explicit offset. If any completed write by a designated builder lacks one usable end time, Q46a gives no latest write for that asset. The result includes each check's observation time when recorded. Use an explicit offset for that time too. [W3C PROV-O end time](https://www.w3.org/TR/prov-o/#endedAtTime) · [SPARQL time zone function](https://www.w3.org/TR/sparql-query/#func-tz)

Q47a builds a temporary graph of eligible direct derivations before following multi-step paths. An ineligible edge cannot create a path. Another eligible route to the same version still counts. The result distinguishes one recorded edge from reachability through other versions. [Q47a preparation](../../regression/preparations/q47a-observed-technical-impact.rq) · [SPARQL property paths](https://www.w3.org/TR/sparql-query/#propertypaths)

## Trace a source system's direct impact

[Question 47b](../../regression/queries/q47b-direct-source-system-impact.rq) lists output versions with a recorded derivation from a version of a database that holds a system's records. The [fixture](fixtures/source-system-impact.ttl) exercises simple and qualified derivation. A third output from the same run has no recorded derivation and is absent from the result. So is the output that derives only from a downstream table. [Expected result](../../regression/answers/q47b-direct-source-system-impact.csv)

PROV-O supplies the entity-to-entity derivation and its qualified form. PROV Constraints gives an inference from a fully specified derivation to usage and generation. The query requires a recorded derivation for each output. The link from a database to a system and the decision to report one hop belong to this ontology's query. [PROV-O derivation](https://www.w3.org/TR/prov-o/#wasDerivedFrom) · [PROV Constraints, derivations](https://www.w3.org/TR/prov-constraints/#derivations)

## Validate technical asset links

The measure lineage fixture includes a metric view, a source database and a check definition. A metric view names at least one measure definition that it computes. A source database that declares a source system links to an identified System. A check definition that declares its scope links to identified data objects. These constraints enforce the local concept definitions. SHACL supplies the validation rules for the links. Observations recorded separately can describe the outcome of a check, including an unknown outcome. [Technical Graph shapes](../../ontology/technical-graph/technical-graph-shapes.ttl) · [W3C SHACL](https://www.w3.org/TR/shacl/) · [OpenLineage quality assertions](https://openlineage.io/docs/spec/facets/dataset-facets/data_quality_assertions/)

## Deployed object accountability

[Question 49](../../regression/queries/q49-who-answers.rq) traces a deployed data object to a role accountable for the Core process that produces its data product. The [synthetic deployment fixture](fixtures/deployed-accountability.ttl) supplies the design links, production links and RACI assignments. Load it with Core, Organization, Value Stream, Data Product and Technical Graph to reproduce the [expected answers](../../regression/answers/q49-who-answers.csv). For a real deployment, use the assignments and design links recorded by that deployment.

The deployment profile uses the DCAT qualified relationship pattern with the local relationship role `implements-design`. When the design is a Data Product, the query selects that exact product. A design can also be a resource directly included in a product, a declared output dataset, or a declared output port. The output must be the exact resource recorded in the deployment's design link. The query requires both a declared production link and a process assignment at RACI Accountable. Product stewardship and observed lineage alone supply neither of those facts. If several processes or roles qualify, the query returns every distinct answer. [DCAT 3 qualified relation](https://www.w3.org/TR/vocab-dcat-3/#Property:qualified_relation) · [DCMI isPartOf](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/isPartOf/) · [OMG DPROD, declared output datasets and ports](https://www.omg.org/spec/DPROD/20260601/dprod-ontology.ttl)

## Deployed architecture layers

[Question 48](../../regression/queries/q48-built-as-designed.rq) displays the recorded layer pairs for each object with an explicit design link. It reads SKOS concept IRIs from the deployment's layer scheme. The result leaves a cell empty when that side has no recorded member of the scheme. An object with no design link is outside this query's scope.

[Question 48b](../../regression/queries/q48b-layer-differs.rq) compares the sets of layer IRIs when both sides have recorded members. It reports each layer found on only one side. The tests cover identical sets of several members, a difference on each side, invalid terms, and a missing side.

Load the [layer fixture](fixtures/deployed-layers.ttl) with the [design links](fixtures/deployed-accountability.ttl) and Technical Graph. Substitute the deployment's profile namespace in the queries. The profile defines the design-link role, the two layer properties, and the layer scheme. [DCAT 3 qualified relation](https://www.w3.org/TR/vocab-dcat-3/#Property:qualified_relation) · [W3C SKOS concept schemes](https://www.w3.org/TR/skos-reference/#schemes) · [SPARQL optional matching](https://www.w3.org/TR/sparql11-query/#optionals)

## Replacement and designated builders

[Question 71](../../regression/queries/q71-replaces.rq) reads declared supersession through `dcterms:replaces`. It returns labels and the new object's design when the deployment records them. [Question 71b](../../regression/queries/q71b-replacement-cycles.rq) reports replacement cycles, including self-replacement and cycles with several objects. The test expects no cycles in the clean fixture and checks the saved answer after adding a self-replacement. [DCMI replaces](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/replaces/) · [DCAT 3 qualified relation](https://www.w3.org/TR/vocab-dcat-3/#Property:qualified_relation)

[Question 72](../../regression/queries/q72-built-by.rq) reads each designated job or pipeline plan from `dsbp:builtBy`. The predecessor allows several plans for one object. Use the run's PROV association and generated version to record which plan ran and which version it wrote. The [synthetic fixture](fixtures/asset-transition.ttl) includes a table designated for both a job and a pipeline. It leaves one object's design absent. A separate object has only a derivation. It returns no replacement or designated builder. [W3C PROV-O plans and associations](https://www.w3.org/TR/prov-o/#hadPlan)

For Q49, load Integration with its shapes when validating design and placement records. When adapting Q49 or Q71 to a deployment, bind the example `profile:` terms to the deployment's own identifiers.
