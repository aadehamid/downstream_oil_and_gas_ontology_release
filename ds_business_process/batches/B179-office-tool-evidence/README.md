# Office tool evidence

DSBP-DEC-0310 defines Office tool as general-purpose software used for office productivity or workplace communication. The definition names email, presentations and spreadsheets as examples. The procurement vocabulary supports these examples and the office software scope. The company layer records one local kind per deployed system. [Definition and procurement entries](../../ontology/system/README.md#office-tool-definition-and-procurement-vocabulary)

The batch test compares the revised module with the B30 replay and checks the definition, citation, migration row and manifest. Other System vocabulary and statements must agree. Q6 checks links between capabilities and processes. Q44 reports the procurement citation.

From the repository root, run the structural replay for `system` with `--check` to compare the four generated files byte for byte. Use `--out-dir` with a new path to regenerate those files for inspection. The replay builds the predecessor, then applies the approved patch in a temporary directory. [Replay command](../../validation/replay_structural_annotations.py)
