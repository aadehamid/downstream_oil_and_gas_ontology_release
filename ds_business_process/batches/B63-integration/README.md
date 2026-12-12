# Integration recovery

The working ontology and shapes came from the verified 12-module preview. The manifest records the preview's assembly commit and file hashes. Recovery removed the release version and dependency pins from the ontology header. The manifest records the five working dependencies. The source register also carries the cited DCAT 3 Recommendation.

A contextual placement records where a measure or other term applies. The module records an adopted definition source, an official wording publication and derivation of a copy as distinct claims. PROV-O describes derivation. DCAT 3 describes catalog resources and relationships. SKOS supplies concept schemes and mapping relationships. The project's evidence categories, review order and authority rules are local policy. [PROV-O](https://www.w3.org/TR/prov-o/) · [DCAT 3](https://www.w3.org/TR/vocab-dcat-3/) · [SKOS Reference](https://www.w3.org/TR/skos-reference/)

Question 40 reads the designated wording page and its derived copies. The replay validates the publication records against the Integration shapes. It checks that the wording belongs to a named term and that its copies have no derivation cycle. Copy records can share a copy landing page (DSBP-DEC-0181). A separate query checks the packaged Core scheme for active members without a nonblank English definition.

Question 44 lists the sources cited by selected reference packages. It reports formula and population citations against the measure for both named and anonymous records. The adoption replay validates the Integration shapes and reports a source only when a decision selects it. Q44b reports tier and rank triples of named sources cited by the loaded packages and the synthetic source fixture. The multiple-source query lists named concepts with multiple citations and any recorded adoption (DSBP-DEC-0180). Its fixture gives one unchosen source a higher review priority than the adopted source. Integration calls the choice a `DefinitionSourceDecision` and uses it as the range of `sourceDecision` (DSBP-DEC-0178). The shapes check the source and reason of each linked decision and each explicitly typed decision (DSBP-DEC-0182). The placement checks use the working profiles as described below. DSBP-DEC-0329 records the 33 predecessor vocabulary terms, with nine modified successors and 24 reference exclusions. The source replay accounts for 106 predecessor bibliography identities separately, including two archived comments. The packaged V2 check verifies the term map against the selected Integration graph. [Integration term map](../../migration/integration-term-dispositions.csv) · [Source replay](../B88-source-tier-replay/README.md)

## Placement checks

Q37a lists the published process links for measures with the typical KPI role. It distinguishes the process the measure evaluates from the processes it informs.

Q37b joins a value-stream step to the data products it produces or consumes. A benchmark series reaches the step through a recorded measure link. The replay uses synthetic deployment records to exercise both paths. It reports the step's capability and any active Core process it realizes. Q07a also checks data products linked directly to a Core process. [EIA crack-spread definition](https://www.eia.gov/todayinenergy/includes/crackspread_explain.php)

Q38a reports placements that claim ownership or certification for a measure. It includes instances of measure subclasses, as the Integration shape does. The release check expects zero such links. Its synthetic control covers direct and reverse links and links through an intermediate node. [W3C SHACL, class-based targets](https://www.w3.org/TR/shacl/#targetClass)

Q38b counts the distinct RDF triples that use each declared placement predicate across the packaged reference graphs. It reports zero for an unused predicate. The `produces` predicate identifies ownership of a data product in this profile. Its zero count applies to the reference graphs. Deployment records can supply production links. [SPARQL 1.1 Query Language](https://www.w3.org/TR/sparql11-query/)

## Predecessor consumer guides, vocabulary and checks

Q35 finds catalogue records that refer to active definitions in the selected KPI package. DCAT describes a record as registering one resource and identifies that resource through `foaf:primaryTopic`. DCMI defines `dcterms:references` as pointing to a related resource. Q35 adds local requirements for record and topic IRIs, a single explicit distinct topic, and an active measure in the selected KPI graph. A reference link says which definition the record cites. A deployment separately establishes who supplies measure values and what its agents can answer. [DCAT 3 Catalog Record](https://www.w3.org/TR/vocab-dcat-3/#Class:Catalog_Record) · [DCMI References](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/references/) · [Q35 replay](../../regression/queries/q35-catalog-binding.rq)

The file ledger proposes superseding five files from `business_architecture/ontology/consumer/`. The pinned commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0` retains the original Markdown and rendered HTML together with the vocabulary, shapes, tests and dependencies. The guide recorded no populated publisher bindings. Its release history remains in the two historical guides. [Integration file ledger](../../migration/integration-files.csv)

| Predecessor | SHA-256 at the pinned commit |
|---|---|
| `README.md` | `a341573b546b723f4962fcea2fed8eeb79a7c7582a70db43a086afac6d834a0c` |
| `README.html` | `ead932c83842d848f9dc667c29402d205751e0725357f0cd2d750766a8cb0dff` |
| `vocabulary.ttl` | `f30efe78d9577777f5c96ba8e368a5114b2246625f2f184dda53d5dc79fda186` |
| `shapes.ttl` | `fcb86fe0a453f08632b2bf6fd8043a21068d661bbf7495de0d96e088107c99ed` |
| `test_consumer_rules.py` | `0e434b7ce0af98a944a2b6f43cb8007195d928a5324f24623dc7e5e060cad1d8` |

| Historical contract and tests | Where the obligation belongs |
|---|---|
| `con:publishesMeasure`, `shp:Binding`, and the three `Binding` tests. A publisher must be a defined data product. The binding must point to at least one defined measure, and every value must be a defined measure. | Publisher identity, binding cardinality and validation belong to the deployment. The narrower reference use checks catalogue-record eligibility and a defined active measure in the selected KPI graph. Q35 filters individual links. The [package replay tests](../B72-release-package-inputs/test_competency_replay.py) show that one valid link remains visible when the same record also has ineligible links. |
| `con:Rule`, `con:RuleKind`, `con:ruleKind`, `con:reliesOn`, the two rule kinds and all 13 rule individuals. `test_counts`, `test_each_rule_relies_on_its_decided_terms`, `test_relies_on_ranges_over_properties`, `test_rules_rely_on_defined_terms` and `test_no_values_still_refuses_computing_and_unbound_sources` pin the decisions and allowed value sources. | These are company-layer policy under DSBP-DEC-0061. The original rules and tests remain in the pinned commit. |
| `shp:Rule` and `test_rules_conform` require one language-tagged label, definition and citation, one allowed rule kind, and one or more IRI references to terms. | Enforcement of that rule structure belongs with the company policy. The pinned SHACL and suite retain the checks. |

The frozen suite passed all nine tests on December 7, 2026. To replay it, extract `business_architecture/ontology` from the pinned commit with `git archive`. Run this command at the extracted tree's root.

```sh usage=business_architecture/ontology/consumer/test_consumer_rules.py
uv run --no-project --with pytest==9.2.0 --with rdflib==7.6.0 --with pyshacl==0.40.2 \
  python -m pytest -q business_architecture/ontology/consumer/test_consumer_rules.py
```

Perplexity reviewed each proposed disposition and supported preserving the original suite and tracing the changed validation obligations. The review covered the proposed architecture. The owner approved the exact exclusion list in DSBP-DEC-0365. Independent review of the implementation is a separate check. [Decision register](../../registers/decision-register.md)
