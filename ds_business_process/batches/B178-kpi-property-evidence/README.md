# KPI property evidence

DSBP-DEC-0309 defines the intended detail of a measure through grain. It retains the process-use relationship and the editorial link between measure definitions. The two grain references provide comparisons for facts and observations. The SEC passage concerns the use of metrics disclosed in MD&A. [Sources](sources.csv) · [Evidence and scope](../../research/measurement-and-market-evidence.md#evidence-for-measure-definition-properties)

The batch test compares the revised graph with the B51 replay. It checks the three property annotations and verifies that the remaining statements agree. The migration check preserves the predecessor identifiers and checks the updated term rows. Q44 reports the two grain sources and the existing SEC source. The measure observations, process relationships and KPI assignments follow their existing evidence and rules.

From the repository root, run the structural replay for `kpi` with `--check` to compare the four generated files byte for byte. Use `--out-dir` with a new path to regenerate those files for inspection. The replay builds the predecessor, then applies the approved patch in a temporary directory. [Replay command](../../validation/replay_structural_annotations.py)
