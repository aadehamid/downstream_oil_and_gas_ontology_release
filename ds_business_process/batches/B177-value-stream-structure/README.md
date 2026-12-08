# Value Stream structural definitions

DSBP-DEC-0308 clarifies the definitions of Value Stream, Stage and sequence. Stage sequence gives the presentation order. An explicit flow record supplies evidence for an operational handoff. A referenced Core process keeps its place in the process hierarchy. [Definitions and source scope](../../ontology/value-stream/README.md#structural-definitions)

The ArchiMate reference cards support the stakeholder outcome and capability concepts. They provide a comparison for grouping work. The decision records the local choices for a contextual step, measure links and integer presentation order. [Published source](sources.csv) · [Decision register](../../registers/decision-register.md)

The batch test compares the updated module with the historical B58 replay. It checks the reviewed definition and source changes, the affected migration rows and the current manifest. The remaining RDF statements must agree. Q10a and Q10b check capability and process retrieval. Q44 reports the cited source.

From the repository root, run the structural replay for `value-stream` with `--check` to compare the four generated files byte for byte. Use `--out-dir` with a new path to regenerate those files for inspection. The replay builds the predecessor, then applies the approved patch in a temporary directory. [Replay command](../../validation/replay_structural_annotations.py)
