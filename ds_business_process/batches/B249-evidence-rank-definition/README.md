# Evidence review rank definition

DSBP-DEC-0388 describes evidence review rank as a datatype property. It relates an evidence tier to an integer that indicates its priority in the project's evidence review order. The evidence policy sets the four ranks. The recorded adoption decision still identifies the chosen source separately. [Source selection and ranking](../../ontology/integration/authority.md)

Perplexity approved the revised definition under DSBP-DEC-0104. Section 2.2 of OWL 2 Direct Semantics defines the data property interpretation as a subset of pairs from the object domain and the data domain. Integration records it as a comparison reference for the kind of property. SKOS remains the source for the evidence-tier concept scheme. The project's evidence policy supplies the review order. [OWL 2 Direct Semantics, §2.2](https://www.w3.org/TR/2012/REC-owl2-direct-semantics-20121211/#def_data_property_interpretation_function) [SKOS Reference](https://www.w3.org/TR/skos-reference/)

The new definition leaves the domain, datatype and four rank values in place. The Integration shape continues to require exactly one integer rank from 1 through 4 on each evidence tier. The existing competency queries check the cited source, the tier and the separate recorded adoption.
