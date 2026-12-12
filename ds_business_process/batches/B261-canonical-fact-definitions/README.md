# Canonical relationship records

The definitions in DSBP-DEC-0400 distinguish the direct relationship from its evidence record. The subject and object properties identify the two Core process endpoints in their recorded order. The predicate property identifies the relationship. The optional ancestor flag records whether the local rule for an explicitly evidenced relationship applies.

RDF 1.1 Concepts §§1.2 and 3.1 distinguish the subject, predicate and object of an RDF triple. The W3C note on n-ary relations describes a named resource for a relation instance in Pattern 1. The SKOS Reference §8.6 distinguishes hierarchical relations from other semantic relations. The package defines the evidence record, the allowed list of predicates and the evidence rule for the ancestor flag. [RDF 1.1 Concepts](https://www.w3.org/TR/rdf11-concepts/#section-triples) [W3C n-ary relations note](https://www.w3.org/TR/swbp-n-aryRelations/) [SKOS Reference §8.6](https://www.w3.org/TR/skos-reference/#L2358)

Perplexity approved the five definitions in `definitions.csv` under DSBP-DEC-0104. The packaged shape requires one value for each of the three parts and checks for the direct triple. It checks the ancestor flag's datatype and maximum count. Absence of the flag leaves its value unspecified. The text states the evidence condition for a true flag.
