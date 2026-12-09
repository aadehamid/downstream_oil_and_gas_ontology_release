# Evidence property definitions

DSBP-DEC-0394 clarifies two definitions in Core. Evidence basis is a functional object property that links a canonical fact to an evidence-kind code. The code is a SKOS concept. Evidence source is an object property that links a fact to a public primary source that states and supports the asserted relationship.

OWL 2 Direct Semantics describes object properties as relations between individuals and defines what a functional object property means. PROV-O describes a primary source as evidence from direct experience or knowledge. These sources support the terminology in the definitions. The Core shapes specify one evidence-kind code and one or more titled sources. [OWL 2 Direct Semantics, sections 2.2 and 2.3.2](https://www.w3.org/TR/owl2-direct-semantics/) [PROV-O primary source](https://www.w3.org/TR/prov-o/#hadPrimarySource)

Perplexity approved both exact definitions under DSBP-DEC-0104. The packaged example accepted two sources for one fact. Its shapes rejected a missing or extra evidence code, a code from the wrong scheme, and a fact without a cited source. The batch replay checks that the changes consist of the two definitions and their change notes.
