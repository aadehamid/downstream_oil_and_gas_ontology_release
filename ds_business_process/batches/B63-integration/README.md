# Integration recovery

The working ontology and shapes came from the verified 12-module preview. The manifest records the preview's assembly commit and file hashes. Recovery removed the release version and dependency pins from the ontology header. The manifest records the five working dependencies. The source register also carries the cited DCAT 3 Recommendation.

A contextual placement records where a measure or other term applies. The module records an adopted definition source, an official wording publication and derivation of a copy as distinct claims. PROV-O describes derivation. DCAT 3 describes catalog resources and relationships. SKOS supplies concept schemes and mapping relationships. The project's evidence categories, review order and authority rules are local policy. [PROV-O](https://www.w3.org/TR/prov-o/) · [DCAT 3](https://www.w3.org/TR/vocab-dcat-3/) · [SKOS Reference](https://www.w3.org/TR/skos-reference/)

Question 40 reads the designated wording page and its derived copies. The replay validates the publication records against the Integration shapes. It checks that the wording belongs to a named term and that its copies have no derivation cycle. Copy records can share a copy landing page (DSBP-DEC-0181). A separate query checks the packaged Core scheme for active members without a nonblank English definition.

Question 44 lists the sources cited by selected reference packages. It reports formula and population citations against the measure for both named and anonymous records. The adoption replay validates the Integration shapes and reports a source only when a decision selects it. Q44b reports tier and rank triples of named sources cited by the loaded packages and the synthetic source fixture. The multiple-source query lists named concepts with multiple citations and any recorded adoption (DSBP-DEC-0180). Its fixture gives one unchosen source a higher review priority than the adopted source. Integration calls the choice a `DefinitionSourceDecision` and uses it as the range of `sourceDecision` (DSBP-DEC-0178). The shapes check the source and reason of each linked decision and each explicitly typed decision (DSBP-DEC-0182). The placement checks use the working profiles as described below. The remaining term and source dispositions, profile dependencies and package still need to be reconciled with the working release.

## Placement checks

Q37a lists the published process links for measures with the typical KPI role. It distinguishes the process the measure evaluates from the processes it informs.

Q37b joins a value-stream step to the data products it produces or consumes. A benchmark series reaches the step through a recorded measure link. The replay uses synthetic deployment records to exercise both paths. It reports the step's capability and any active Core process it realizes. Q07a also checks data products linked directly to a Core process. [EIA crack-spread definition](https://www.eia.gov/todayinenergy/includes/crackspread_explain.php)

Q38a reports placements that claim ownership or certification for a measure. It includes instances of measure subclasses, as the Integration shape does. The release check expects zero such links. Its synthetic control covers direct and reverse links and links through an intermediate node. [W3C SHACL, class-based targets](https://www.w3.org/TR/shacl/#targetClass)

Q38b counts the distinct RDF triples that use each declared placement predicate across the packaged reference graphs. It reports zero for an unused predicate. The `produces` predicate identifies ownership of a data product in this profile. Its zero count applies to the reference graphs. Deployment records can supply production links. [SPARQL 1.1 Query Language](https://www.w3.org/TR/sparql11-query/)
