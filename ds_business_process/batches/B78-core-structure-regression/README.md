# Core structure competency questions

The four queries carry forward the Core structure checks from 1.2. They use the neutral Core scheme and process IDs. The expected answers come from an independent traversal of the hierarchy.

- Question 1 lists each active parent and child. Its path query follows two selected processes to their roots and includes the root-only case.
- Question 2 identifies processes with missing or invalid parent links, including disconnected cycles. It also lists planned child notes on processes that have no active child.

The working Core used for this replay has 595 active processes, two declared roots and 593 parent links. The orphan query expects `none`. The planned-children query expects 12 rows. The file rehearsal translates the Core scheme IRI to its neutral form before matching the answers. Run the queries against the exact final package and reconcile any answer changes with the approved hierarchy.
