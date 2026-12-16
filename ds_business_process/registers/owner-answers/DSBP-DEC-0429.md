# How B269 applies the company-neutral text decision

Date: 2026-12-14

DSBP-DEC-0427 asked for examples without company or vendor names, and for the predecessor's working history to leave the published graphs. Batch B269 does the first and batch B270 the second. Two reviews of B269 found rulings that DSBP-DEC-0427 did not spell out. The agent made them as the authorized stand-in, under the delegation of the unattended run (see [the unattended run](DSBP-DEC-0419-to-0425.md#the-unattended-run)) and the owner's words of 2026-12-14 quoted in [DSBP-DEC-0428](DSBP-DEC-0428.md). The owner can reverse any of them.

1. **A register for each release line.** V5 checks a graph against the company-terms register of the release line the graph was built for. Release 1.0.0 uses `registers/company-terms.csv`. From 1.0.1, `registers/company-terms-added.csv` adds terms, and its row for a term replaces the first file's. `dsbp_checks.REGISTERS` names the files for each line. A test that replays a build made for 1.0.0 passes `register="1.0.0"`, so the newer terms do not fail work that was correct when it was made.
2. **The predecessor kind.** The predecessor company, its midstream affiliate, its acquired companies, its former retail brand, the brand it marketed and its crude trading subsidiary are of kind `predecessor` from 1.0.1. A cited source's record may name them. An example may not. DSBP-DEC-0427's "without company or vendor names" covers them all.
3. **Vendor products.** System's two vendor product examples are in scope for 1.0.1. B269 replaces them with examples of the work that name no product or vendor. The two product names are register terms of kind `product`, which may stand nowhere, not even in a cited record.
4. **How terms match.** From 1.0.1, the predecessor's names and tools match in any letter case. Any run of spaces, non-breaking spaces, hyphens or underscores may join the words of a term, so "KPI-Store" and "KPI_Store" fail as "KPI Store" does.
5. **Module headers.** The headers keep the sentence that says where the module came from. B269 replaces only the predecessor's tool name with "a predecessor ontology". Removing the history itself is item 2 of DSBP-DEC-0427, which B270 does.
6. **Review batch references.** A scope note loses the predecessor's review batch number but keeps the rule the reference names. Where the words beside the number carry meaning, an explicit replacement keeps them.
7. **Quoted filings.** An example that quotes a filing without naming the company stays traceable. Its process cites the filing, and where a process cites several filings, the example gives the address of the one it quotes.
8. **Replays.** A test of an earlier batch that compared its output with the working files compares it with the files at a pinned revision, or replays every later patch, so it keeps testing what that batch did.
9. **The release file audit.** The audit of migrated files applies the newest register. The guides keep their predecessor trace under DSBP-DEC-0422 and DSBP-DEC-0426, so `registers/company-terms-allowed.csv` allows the three phrases in that trace that name the predecessor's tool. Note of 2026-12-15: the guides no longer use those three phrases, so the file no longer allows them.

These rulings weaken no safeguard. Each one makes V5 stricter for new work, or keeps an old test checking what its batch did.
