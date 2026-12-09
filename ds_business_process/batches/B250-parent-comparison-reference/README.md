# Party parent relationship comparison

DSBP-DEC-0389 links the Party parent-of code to the GLEIF relationship format that its scope note already describes. GLEIF puts the child at StartNode and the direct or ultimate consolidating accounting parent at EndNode. The local Party code runs from parent to child and can cover other parent relationships. [GLEIF RR-CDF 2.1, RelationshipTypeEnum](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-relationship-record-rr-cdf-2-1-format)

Perplexity approved using `dcterms:references` for the documentary comparison under DSBP-DEC-0104. DCMI defines that property as a link to a related resource that the described resource cites or points to. Organization provides the existing bibliography record. The new statement changes only the reference that readers can follow. [DCMI Terms, References](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/#http://purl.org/dc/terms/references)

Party declares Organization as a dependency so the GLEIF bibliography is available when Core validates the reference. The fuel ethanol and safety reporting query cases load Organization for the same reason.

The Party replay adds one RDF statement. Q114 still retrieves the four directional cases, and the Party shapes and source-of-definition statements remain the same.
