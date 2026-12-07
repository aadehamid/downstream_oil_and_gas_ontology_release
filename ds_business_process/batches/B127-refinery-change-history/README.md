# Refinery reclassification history

Nine files document and implement the predecessor's September 2026 refinery reclassification. The protected Git commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0` retains all nine originals. The [inventory](history.csv) records the path, SHA-256 and Git mode of each file. The [file ledger](../../migration/refinery-change-history-files.csv) proposes supersession for review by the release owner.

The compatibility register has 42 distinct process identifiers, including the retired Commercial Development node and its then-blocked child. Each identifier has a disposition in the current Core process map. Sixteen are retained, 11 are modified and 15 are excluded from the current Core. Refer to the Core map for the current identifiers and the reasons for those dispositions. [Current Core process map](../../migration/core-process-map.csv)

The JSON and workbook patchers applied a one-time edit against specific predecessor inputs. For a new hierarchy change, edit the owning graph and rebuild its exports. The historical gate checker and its evidence, along with the cell and JSON diffs, describe the predecessor change. Use the current validation suite and competency queries to check a new candidate. [Change guide](../../HOW-TO-UPDATE.md#change-the-owning-graph) · [Validation](../../validation/README.md) · [Competency queries](../../regression/README.md)

The predecessor's consumer inventory records the status as of September 22, 2026. For a new change, identify the consumers and dependencies for that release and verify them against the candidate. [Change classification](../../HOW-TO-UPDATE.md#classify-the-change-before-editing) · [Replacement bundle check](../../HOW-TO-UPDATE.md#check-a-replacement-bundle)
