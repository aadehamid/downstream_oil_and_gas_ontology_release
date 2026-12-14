# History out of the graph

Under item 2 of DSBP-DEC-0427 the published graphs no longer carry the predecessor's working history. The lineage stays in the migration records. The changes are:

- **Core notes.** Every `skos:changeNote`, `skos:editorialNote` and `dcterms:provenance` value leaves Core, as do the `dcterms:bibliographicCitation` values that cite the predecessor's own records or reviewers. Eleven source comments that said what the predecessor recorded are rewritten without that history. The BusinessDomain definition still cites a reviewer of the predecessor's documents: V6 needs a public source for any changed definition, so its rewrite waits for one; `KNOWN-OPEN-ITEMS.md` tracks it. `core-literals.json` lists the rewrites and the one source comment that leaves.
- **Module notes.** Lane, Organization, Party and Value Stream lose the citations of the predecessor's records, and three notes that named it are rewritten.
- **Headers.** The Core header and six module headers no longer say what their notes call the predecessor, since those notes leave; Core's migration-map sentence names the predecessor's IRIs without its version.
- **Kept lineage.** `migration/core-history-notes.csv` keeps each Core literal that left or was rewritten, by subject, property, value and language. `migration/module-history-notes.csv` does the same for the modules, with the module's name. `build_candidate.py` writes both, and for the modules it replays each one through B269 and through this batch and keeps what the second replay removes or rewrites. Every value they keep is language-tagged text, and the build stops on any other value, since the files keep no datatype. The notes are kept as B269 left them, without the predecessor's tool and team names. The migration maps still pair each predecessor IRI with its successor.
- **V5.** From release 1.0.1, V5 also rejects the predecessor's process codes (`CM-1`), requirement numbers (`RF 1.2.1`) and its name for itself in a note (`1.2's`). `dsbp_checks.TRACE_CODES` names the codes for each release line, so a replay of a build made for 1.0.0 passes `register="1.0.0"`.

B35 found the B42 merge of the inventory policy processes by a change note on DSBP-P-000110. That note leaves here, so B35 now reads the merge from the absence of DSBP-P-000115 and DSBP-P-000116.

The Core build is `build_candidate.py`, after B269. Each module's edit is its `*-reviewed-edits.patch`, which `replay_structural_annotations.py` replays.
