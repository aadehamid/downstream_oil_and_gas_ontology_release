# Technical Graph recovery

The manifest records the verified preview used for recovery and the hashes of the current graph and shapes. The graph defines asset versions, builder runs and quality observations. The test fixture has synthetic runs and outputs. Operational records belong in the consuming project.

Question 45 follows recorded derivations from a reported output to its input versions. The fixture also has a shared run that uses inputs without recording a derivation for one output. That output has no recorded input in the answer. The query can use a qualified derivation when the recorded activity matches the output's run. The four lineage questions apply the same evidence rule. If a qualification for an output and input names an activity that the output does not record as a generating run, the binary assertion alone cannot establish that edge. A separate qualifying derivation or another valid path can still establish lineage. [PROV-O](https://www.w3.org/TR/prov-o/) · [PROV Constraints](https://www.w3.org/TR/prov-constraints/)

OpenLineage's version 1-2-0 quality assertion schema distinguishes a failed check from a test that could not be evaluated or did not run. Question 46 finds the latest completed write across an asset's designated builder plans. It returns each write at the latest recorded instant. The fixture returns a failed warning, an explicitly unknown result and an asset with no recorded check. Question 47 distinguishes downstream reachability from a recorded direct derivation. The term map accounts for the 43 predecessor terms. The remaining file migration dispositions and the release package remain open. [OpenLineage quality assertion schema](https://openlineage.io/spec/facets/1-2-0/DataQualityAssertionsDatasetFacet.json)

The refresh fixture contains two writes at the same instant, expressed with different UTC offsets. The saved answer includes both. A completed builder run requires one end time with an explicit offset. If any completed write by a designated builder lacks one usable end time, Q46a gives no latest write for that asset. The result includes each check's observation time when recorded. Use an explicit offset for that time too. [W3C PROV-O end time](https://www.w3.org/TR/prov-o/#endedAtTime) · [SPARQL time zone function](https://www.w3.org/TR/sparql-query/#func-tz)

[Q46b](../../regression/queries/q46b-checks-on-reported-versions.rq) lists each reported measure's output and the versions reached through recorded derivations. The result shows the check, the run that evaluated it, its outcome and any observation time. An empty check means the graph has no observation for that version. The fixture shows different outcomes for two versions of the same input asset. A later version of that asset appears only in [the latest refresh answer](../../regression/answers/q46a-latest-recorded-refresh.csv). Match the answers by asset to see current status alongside evidence for the report. Use the version IDs to identify whether a current check also applies to the version used in the report. [Expected checks for reported versions](../../regression/answers/q46b-checks-on-reported-versions.csv) · [W3C PROV-O derivation](https://www.w3.org/TR/prov-o/#wasDerivedFrom) · [OpenLineage dataset facets](https://openlineage.io/docs/spec/object-model/)

Q47a builds a temporary graph of eligible direct derivations before following multi-step paths. An ineligible edge cannot create a path. Another eligible route to the same version still counts. The result distinguishes one recorded edge from reachability through other versions. [Q47a preparation](../../regression/preparations/q47a-observed-technical-impact.rq) · [SPARQL property paths](https://www.w3.org/TR/sparql-query/#propertypaths)

## Trace a source system's direct impact

[Question 47b](../../regression/queries/q47b-direct-source-system-impact.rq) lists output versions with a recorded derivation from a version of a database that holds a system's records. The [fixture](fixtures/source-system-impact.ttl) exercises simple and qualified derivation. A third output from the same run has no recorded derivation and is absent from the result. So is the output that derives only from a downstream table. [Expected result](../../regression/answers/q47b-direct-source-system-impact.csv)

PROV-O supplies the entity-to-entity derivation and its qualified form. PROV Constraints gives an inference from a fully specified derivation to usage and generation. The query requires a recorded derivation for each output. The link from a database to a system and the decision to report one hop belong to this ontology's query. [PROV-O derivation](https://www.w3.org/TR/prov-o/#wasDerivedFrom) · [PROV Constraints, derivations](https://www.w3.org/TR/prov-constraints/#derivations)

## Check quality on the reported source chain

[Q46c](../../regression/queries/q46c-reported-source-chain-quality.rq)
shows the versions on recorded paths from a report's output to an
identified source database. It joins a check only to the exact version
it evaluated, along with any recorded severity and observation time.
The example shows a passing check on the snapshot the
report used, an unknown result on an intermediate version, and no
recorded check on the output. A failed check on a different snapshot of
the same database stays outside that report's answer.

A report may have several recorded routes and source systems. The query
lists each reached version per source version. Q46b shows the checks on
other recorded inputs, including those without a source-system link.
[Expected answers](../../regression/answers/q46c-reported-source-chain-quality.csv)
· [W3C PROV-O derivation](https://www.w3.org/TR/prov-o/#wasDerivedFrom)
· [OpenLineage quality assertion schema](https://openlineage.io/spec/facets/1-2-0/DataQualityAssertionsDatasetFacet.json)

## Find governance evidence on a reported source chain

[Q46d](../../regression/queries/q46d-recorded-governance-dependencies.rq)
finds explicit access rights and policy topics on recorded paths to
an identified source-system version. The deployment supplies a selected scheme of
governance reasons and a scoped set of records. The query matches the
scheme's identifiers. It reports the source system, the governed resource,
the kind of evidence and the exact rights statement or attached policy.

System-level evidence names the source system reached by the report.
Evidence for an asset requires a version of that asset on the path.
Evidence recorded for a version requires that exact version. The
[fixture](fixtures/governed-source-chain.ttl) distinguishes these scopes
and excludes an unused snapshot, an untraced table, foreign-scheme
terms, untyped rights or topics, and a policy with only a matching name.
The older Q7 also flagged a system from a classification on any table in
its inventory. Use this answer for assets and versions on the recorded
report path. Attach an ODRL policy only to a
resource that is the target of its rules. The answer reports the link
and the selected topic. Use the governing authority and the applicable
policy to decide legal scope or access. [Expected answers](../../regression/answers/q46d-recorded-governance-dependencies.csv)
· [DCMI accessRights and subject](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/)
· [W3C ODRL Policy association](https://www.w3.org/TR/odrl-model/#policy-has)
· [W3C PROV-O derivation](https://www.w3.org/TR/prov-o/#wasDerivedFrom)

## Trace deployment impact from a source system

[Q47c](../../regression/queries/q47c-source-system-deployment-impact.rq)
follows recorded lineage from each source database version. It reuses
Q47a's eligible direct edges and follows those edges to downstream
versions. The answer distinguishes one recorded edge from a multi-step
path. It lists a data product when the affected asset has an explicit
membership link. A reported measure appears only when its report names
the exact affected downstream version. Q46c also checks the source
snapshot itself, including a report that names that snapshot directly.
These fields describe separate assertions
about the asset and version.

The [expected answer](../../regression/answers/q47c-source-system-deployment-impact.csv)
includes two directly affected versions and one version reached through a
second step. The answer leaves out a report for an unrelated version
of the same asset. It also excludes a purported path with conflicting
run evidence. The result describes recorded dependencies for the selected
deployment inputs. Use a separate operational observation to establish
whether a source is currently late or a report has failed. The older live
Q4 also listed inventory tables, layer names and results from a separate
governance graph. Those outputs remain part of the deployment-runner
migration.
[W3C PROV-O derivation](https://www.w3.org/TR/prov-o/#wasDerivedFrom)
· [DCMI isPartOf](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/#http://purl.org/dc/terms/isPartOf)
· [SPARQL property paths](https://www.w3.org/TR/sparql11-query/#propertypaths)

## Validate technical asset links

The measure lineage fixture includes a metric view, a source database and a check definition. A metric view names at least one measure definition that it computes. A source database that declares a source system links to an identified System. A check definition that declares its scope links to identified data objects. These constraints enforce the local concept definitions. SHACL supplies the validation rules for the links. Observations recorded separately can describe the outcome of a check, including an unknown outcome. [Technical Graph shapes](../../ontology/technical-graph/technical-graph-shapes.ttl) · [W3C SHACL](https://www.w3.org/TR/shacl/) · [OpenLineage quality assertions](https://openlineage.io/docs/spec/facets/dataset-facets/data_quality_assertions/)

## Deployed object accountability

[Question 49](../../regression/queries/q49-who-answers.rq) traces a deployed data object to a role accountable for the Core process that produces its data product. The [synthetic deployment fixture](fixtures/deployed-accountability.ttl) supplies the design links, production links and RACI assignments. Load it with Core, Organization, Value Stream, Data Product and Technical Graph to reproduce the [expected answers](../../regression/answers/q49-who-answers.csv). For a real deployment, use the assignments and design links recorded by that deployment.

The deployment profile uses the DCAT qualified relationship pattern with the local relationship role `implements-design`. When the design is a Data Product, the query selects that exact product. A design can also be a resource directly included in a product, a declared output dataset, or a declared output port. The output must be the exact resource recorded in the deployment's design link. The query requires both a declared production link and a process assignment at RACI Accountable. Product stewardship and observed lineage alone supply neither of those facts. If several processes or roles qualify, the query returns every distinct answer. [DCAT 3 qualified relation](https://www.w3.org/TR/vocab-dcat-3/#Property:qualified_relation) · [DCMI isPartOf](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/isPartOf/) · [OMG DPROD, declared output datasets and ports](https://www.omg.org/spec/DPROD/20260601/dprod-ontology.ttl)

## Recorded replacements by source system and layer

[Q48c](../../regression/queries/q48c-recorded-replacement-coverage.rq) counts
distinct source asset IRIs per system and layer. The deployment supplies
the source inventory and one layer scheme. A source asset belongs to an
explicitly identified source database that stands for the system. That
inventory determines the total, including assets without replacements.
The result includes every layer even when its count is zero. A system
with an empty recorded inventory has a total of zero.

Coverage requires a target data object in the selected layer with an
explicit replacement link. The same source asset reached through two
databases or replaced by two targets counts once per system and layer.
Use matching names to propose links for review. Use separate evidence
for data transfer, validation and cutover, and recorded version
derivation for lineage.

Perplexity confirmed the independent denominator and distinct-asset
counting. It distinguished recorded supersession from a successful
migration. The fixture exercises duplicate inventory and replacement
paths, a same-name candidate, a replacement in another scheme, and
zero counts. [Expected answers](../../regression/answers/q48c-recorded-replacement-coverage.csv)
· [DCMI Metadata Terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/#http://purl.org/dc/terms/replaces)
· [W3C SKOS concept schemes](https://www.w3.org/TR/skos-reference/#schemes)
· [W3C SPARQL aggregates](https://www.w3.org/TR/sparql11-query/#aggregates)
· [W3C PROV-O derivation](https://www.w3.org/TR/prov-o/#wasDerivedFrom)

## Deployed architecture layers

[Question 48](../../regression/queries/q48-built-as-designed.rq) displays the recorded layer pairs for each object with an explicit design link. It reads SKOS concept IRIs from the deployment's layer scheme. The result leaves a cell empty when that side has no recorded member of the scheme. An object with no design link is outside this query's scope.

[Question 48b](../../regression/queries/q48b-layer-differs.rq) compares the sets of layer IRIs when both sides have recorded members. It reports each layer found on only one side. The tests cover identical sets of several members, a difference on each side, invalid terms, and a missing side.

Load the [layer fixture](fixtures/deployed-layers.ttl) with the [design links](fixtures/deployed-accountability.ttl) and Technical Graph. Substitute the deployment's profile namespace in the queries. The profile defines the design-link role, the two layer properties, and the layer scheme. [DCAT 3 qualified relation](https://www.w3.org/TR/vocab-dcat-3/#Property:qualified_relation) · [W3C SKOS concept schemes](https://www.w3.org/TR/skos-reference/#schemes) · [SPARQL optional matching](https://www.w3.org/TR/sparql11-query/#optionals)

## Replacement and designated builders

[Question 71](../../regression/queries/q71-replaces.rq) reads declared supersession through `dcterms:replaces`. It returns labels and the new object's design when the deployment records them. [Question 71b](../../regression/queries/q71b-replacement-cycles.rq) reports replacement cycles, including self-replacement and cycles with several objects. The test expects no cycles in the clean fixture and checks the saved answer after adding a self-replacement. [DCMI replaces](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/replaces/) · [DCAT 3 qualified relation](https://www.w3.org/TR/vocab-dcat-3/#Property:qualified_relation)

[Question 72](../../regression/queries/q72-built-by.rq) reads each designated job or pipeline plan from `dsbp:builtBy`. The predecessor allows several plans for one object. Use the run's PROV association and generated version to record which plan ran and which version it wrote. The [synthetic fixture](fixtures/asset-transition.ttl) includes a table designated for both a job and a pipeline. It leaves one object's design absent. A separate object has only a derivation. It returns no replacement or designated builder. [W3C PROV-O plans and associations](https://www.w3.org/TR/prov-o/#hadPlan)

For Q49, load Integration with its shapes when validating design and placement records. When adapting Q49 or Q71 to a deployment, bind the example `profile:` terms to the deployment's own identifiers.

## Predecessor example and test suite

The protected Git commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0` preserves the complete 422-triple example and its 46 test methods. The example models a particular demonstration deployment. It includes platform object identifiers, topology, operational counts and assistant routing. The current package uses synthetic fixtures for version lineage, check outcomes, source-system impact, qualified design links, accountability and asset replacement. The [test crosswalk](predecessor-tests.csv) identifies the current checks and records why version-specific and deployment-specific assertions stay with the predecessor. The original suite passed when replayed from the protected commit.

| Frozen file | SHA-256 |
| --- | --- |
| `business_architecture/ontology/technical-graph/example/example-graph.ttl` | `9a8db34bd835b90827080b72b7c1c783aac085cc854d7fef88d5280f213126b7` |
| `business_architecture/ontology/technical-graph/test_technical_graph.py` | `ad3bcfe642ecfd6735ea666de53bb36ccacbd25798f90a50fdc491e76cb16bdc` |

The successor tests require a recorded derivation from a source version and a separately declared replacement or builder designation when those relationships are asserted. They also require a check observation's reported outcome to belong to the outcome scheme. [W3C PROV-O](https://www.w3.org/TR/prov-o/#wasDerivedFrom) · [W3C SHACL](https://www.w3.org/TR/shacl/)

The [package case register](../../regression/cases.json) names the fixture files, module inputs, queries and expected-answer keys. The [retired term records](../../migration/technical-graph-term-map.csv) give the disposition of properties that described the older deployment.

Perplexity conditionally approved the two proposed supersessions after reviewing PROV-O and SHACL. It required executable successor evidence, an explicit account of changed test obligations and exact owner approval of the exclusion list. The [file ledger](../../migration/technical-graph-files.csv) records the candidate dispositions. Approval of that list remains open.

## Trace the earlier composite questions

The 1.2 question runner joined a company governance graph and a technical graph in Neo4j. It used confirmed schema roles and joined records by system code or qualified table name. The reference questions below cover parts of that workflow. A deployment still needs its own approved inputs and a verified join to its governance records.

| Earlier question | Current evidence |
| --- | --- |
| Q1. Migration progress by system and layer | [Q48c](../../regression/queries/q48c-recorded-replacement-coverage.rq) counts explicit replacements against a declared source inventory. Use name matches to propose links for review. Keep transfer, validation and cutover status as separate deployment evidence. |
| Q4. Impact of a late source system | [Q47c](../../regression/queries/q47c-source-system-deployment-impact.rq) follows recorded lineage from the identified source and reports affected products and measures where the links exist. Use an operational observation to establish lateness. |
| Q6. Measure lineage and quality results | [Q45a](../../regression/queries/q45a-reported-measure-lineage.rq) traces recorded derivations from a report's output. [Q46b](../../regression/queries/q46b-checks-on-reported-versions.rq) shows checks recorded for those versions. The earlier governance inventory and table samples still require a deployment join. |
| Q7. Measures that depend on sources identified by governance | The lineage questions supply version evidence. A governance query still needs the reviewed identifier mapping, the source classification or policy and its effective scope. Keep the original four templates and their fixtures at the frozen 1.2 commit for replay. |

For the fourth question, report the source's governance statement alongside the recorded lineage path. Join on approved identifiers and retain the date and provenance of the governance statement. Use each predicate for its stated role. PROV-O derivation relates entities, DCAT themes categorize a resource, and access rights describe who can access it or its security status. An ODRL policy linked through `odrl:hasPolicy` applies to the identified asset. Copying that link onto the report would assert that the report is also a policy target. [PROV-O derivation](https://www.w3.org/TR/prov-o/#wasDerivedFrom) · [DCAT 3 themes](https://www.w3.org/TR/vocab-dcat-3/#Property:resource_theme) · [DCAT 3 access rights](https://www.w3.org/TR/vocab-dcat-3/#Property:resource_access_rights) · [ODRL target policy property](https://www.w3.org/TR/odrl-model/#x2-2-3-target-policy-property)

Use separate evidence for a measure's own classification, financial control scope and control execution. A missing or ambiguous mapping leaves applicability unresolved. Use the saved-input check below to evaluate active mappings. The deployment governance export and live join still need verification.

### Check governance against a saved Technical Graph

Use a verified bundle and the reviewed Technical Graph N-Quads from the [export procedure](../../ontology/technical-graph/README.md#export-saved-table-discovery-evidence). Save the governance review as JSON in the private operator directory. Set `as_of` to the date of the question. Put each approved asset or system IRI and its governance IRI in `mappings` as `source` and `target`. In `statements`, record each `target`, `predicate`, `value` and `evidence` as full IRIs. The evidence identifies the governance record that supports the statement. Each mapping and statement starts on its `valid_from` date and ends before its optional `valid_until` date. Use YYYY-MM-DD dates.

Set `bundle`, `index` and `technical` to the selected files and `governance` to the reviewed JSON. Set `technical_sha256` and `governance_sha256` to the digests recorded at review. Use `--preview` only with a marked preview index.

```sh usage=ds_business_process/batches/B72-release-package-inputs/report_governed_lineage.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 --with pyoxigraph==0.5.13 --with sqlglot==30.31.0 --with pyyaml==6.0.3 python -B \
    ds_business_process/batches/B72-release-package-inputs/report_governed_lineage.py \
    --release-tree "$bundle" --index "$index" --technical "$technical" --technical-sha256 "$technical_sha256" \
    --governance "$governance" --governance-sha256 "$governance_sha256"
```

Each row gives one shortest recorded version path to a contributing asset. An explicitly linked source system gets its own row. The answer preserves the original governance predicate and evidence IRI. It reports whether a mapping is absent, ambiguous, or has no active statement as of the selected date. It reads local files and writes JSON to standard output. Keep the reviewed input files and resulting report together. The live governance export, schema mapping and composite-store rehearsal remain open.
