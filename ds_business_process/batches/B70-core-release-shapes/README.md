# Core release shapes

The shapes validate the neutral Core ontology header, process scope, taxonomy depth, code-list membership and canonical relationships. Each canonical fact identifies two core processes, its direct relationship and its public evidence. DSBP-DEC-0095 and DSBP-DEC-0097 govern the evidence. The risk-close process keeps its daily and monthly cadences under DSBP-DEC-0114.

The focused tests stage a copy of the working Core. The copy moves its header and process scheme to the neutral namespace and removes the predecessor version references. The tests exercise that staged graph, the illustration and deliberate breaks. Release packaging makes the same namespace changes on the selected source. The packaging gate checks the final version and licence, since the staged graph has neither final value.

The Core shapes were recovered from the [verified Core package](../../migration/core-shapes-files.csv). The release gate must validate the complete selected closure. The packaging builder supplies version and rights metadata after the Core is staged. The remaining release criteria are in [GOAL.md](../../GOAL.md).
