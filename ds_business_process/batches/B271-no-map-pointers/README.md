# No pointers to the migration map

Under item 5 of DSBP-DEC-0431 the migration map stays with the maintainer and does not ship. The published graphs therefore no longer point a reader to it. The changes are:

- **Core.** The module description ends after it says Core was generalized from the core module of a predecessor ontology. `core-literals.json` gives the old and the new text, and `build_candidate.py` applies it after B270.
- **Modules.** The descriptions of KPI, Lane, Organization, Party, System and Value Stream lose the same clause. Each module's edit is its `*-reviewed-edits.patch`, which `replay_structural_annotations.py` replays.

No other literal in a published graph names the migration map or a file in `migration/`. The test checks every graph in `ontology/`.

B270's tests now compare with revision `f967fefc`, the last one whose Core and module files B270 built.
