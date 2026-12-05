# Technical Graph recovery

The recovered working graph and its shapes come from the verified preview. The manifest identifies the assembly and package bytes. The graph defines asset versions, builder runs and quality observations. The test fixture has synthetic runs and outputs. Operational records belong in the consuming project.

Question 45 follows recorded derivations from a reported output to its input versions. The fixture also has a shared run that uses inputs without recording a derivation for one output. That output has no recorded input in the answer. The query can use a qualified derivation when the recorded activity matches the output's run. [PROV-O](https://www.w3.org/TR/prov-o/) · [PROV Constraints](https://www.w3.org/TR/prov-constraints/)

OpenLineage's version 1-2-0 quality assertion schema distinguishes a failed check from a test that could not be evaluated or did not run. Question 46 uses the latest completed run that wrote an asset and belongs to its recorded builder. The fixture returns a failed warning, an explicitly unknown result and an asset with no recorded check. Questions 47 through 49, the migration maps and the release package remain open. [OpenLineage quality assertion schema](https://openlineage.io/spec/facets/1-2-0/DataQualityAssertionsDatasetFacet.json)
