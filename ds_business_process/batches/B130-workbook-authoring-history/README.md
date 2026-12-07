# Workbook authoring history

The protected predecessor at `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0` retains the three workbook tools and their three test files. The [history inventory](history.csv) records their Git modes and SHA-256 hashes. The [migration ledger](../../migration/workbook-authoring-history-files.csv) proposes supersession for the owner's exclusion review.

| Predecessor workflow | Current route |
| --- | --- |
| Correct an approved relationship in place while preserving its historical row identifier | If an approved correction changes a retained relationship, record the inherited fact as excluded in the [fact map](../../migration/core-fact-map.csv). Record the removed triple in the [removals list](../../migration/core-removals.txt) and give the supported replacement fact its own identifier. The [history check](../B66-release-file-map/README.md#predecessor-core-facts) checks the original row identifiers. |
| Add an approved scope sentence to the workbook | Change the exact scope note in the owning graph. The [change guide](../../HOW-TO-UPDATE.md#change-the-owning-graph) describes the review and replay. The Core builder checks the expected prior statements before applying a delta. |
| Check the Stage 3c workbook status and review fields | Check the current request with the [intake form checker](../../intake/README.md#check-a-filled-form). The [validation suite](../../validation/README.md) checks the release candidate. The predecessor's Stage 3c status rules apply to its frozen workbook. The current form uses its own request schema. |

The Core builder refuses a delta when an expected removal is absent or an addition already exists. A rehearsal applies that change to a working Core copy. It verifies the migration disposition and removal checks, then stages the graph and checks the replacement against SHACL. Another case shows that SHACL detects a direct relationship with no matching fact record. An intake test checks a signed current request and shows how the checker rejects a predecessor status field and a missing signature. The six frozen files retain their original purpose and test cases in protected history.
