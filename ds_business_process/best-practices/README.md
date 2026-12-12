# How the downstream ontology fits together

Start with the [ontology skill](../../skills/ontology/SKILL.md) for the build steps and acceptance checks. The six stages below explain what each part contributes. The stages describe the work products. Follow the skill for the order in which to decide, model and test them.

| Stage | What it settles | Where to check this project |
|---|---|---|
| Controlled vocabulary | Give each meaning a stable identity, a preferred label, a definition and a scope note. | [Vocabulary guide](controlled-vocabulary.md) ([offline HTML](controlled-vocabulary.html)) and the Party and Core modules. |
| Metadata standards | Establish the release identity, public sources, access dates, version and license. | [Release checks](../validation/README.md) and the catalog and manifest in the selected package. |
| Taxonomy | Put process concepts under their immediate parents. Record any exception to the project's hierarchy policy. | Core in the [module guide](../ontology/MODULES.md) and competency questions 1 and 2. |
| Thesaurus | Record aliases and distinguish equivalence, broader or narrower meanings, and related meanings. | The module's SKOS labels and evidence for each vocabulary mapping. |
| Ontology | Define classes and properties, state their meaning, and test the allowed data. | The [module guide](../ontology/MODULES.md), [SHACL checks](../validation/SHACL.md) and [competency questions](../regression/README.md). |
| Knowledge graph | Assemble the selected RDF packages and verify what queries and projections can use. | [Package assembly](../batches/B72-release-package-inputs/README.md), [offline viewers](../batches/B69-offline-viewer/README.md) and [projection checks](../projection/README.md). |

Lock the competency questions early. Use them to choose the scope and to check the resulting packages. When you start from an inherited taxonomy, review the definitions as you check the parents. Set the rules for naming, versions and sources before editing the graph. Produce the package metadata when you assemble the release.

The reference graph supplies the vocabulary, process definitions and shared reference facts. A consuming project records its parties, authorizations, invoices, measure values and local source keys in its own data. Keep that boundary when you build a viewer, write a query or prepare a store load.

[SKOS Reference](https://www.w3.org/TR/skos-reference/) · [DCMI Metadata Terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/) · [DCAT 3](https://www.w3.org/TR/vocab-dcat-3/) · [OWL 2 overview](https://www.w3.org/TR/owl2-overview/) · [SHACL](https://www.w3.org/TR/shacl/) · [RDF 1.1 Concepts](https://www.w3.org/TR/rdf11-concepts/) · [SPARQL 1.1 Query](https://www.w3.org/TR/sparql11-query/)
