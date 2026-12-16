# Reusable skills in the release bundle

The release stages the six reusable skills from an exact reviewed commit of the maintained skills repository. The stager runs the portable copy command from the pinned commit. That command selects and checks the release files. The stager records their hashes and executable modes and accounts for every predecessor skill file.

Three release tools have no corresponding file in the maintained skills repository. The staging plan keeps their predecessor bytes. The release rehearsal still needs to check those tools with the selected skill versions and the new runbooks.

Run the stager with the local maintained checkout, the reviewed source commit and a new staging directory.

```sh usage=ds_business_process/batches/B71-skill-bundle/stage_skills.py
python3 ds_business_process/batches/B71-skill-bundle/stage_skills.py \
  --source "$shared_skills_repo" --commit "$reviewed_skills_commit" --out "$skill_stage" --reviewed-source
```

Use a reviewed source commit that includes the portable copy command. The skill ledger (`migration/skills-files.csv`) accounts for the 151 inherited paths. The [source receipt](../../migration/skills-source.json) records the assembled files, including supporting files added since the predecessor. The source receipt pins shared commit `0b6a4ee4b4a07c860005040cdbb11bfa5976019a`. It records 168 files: 165 from that commit and the three predecessor tools. The staged ontology skill explains how to compare RDF dataset content with canonical N-Quads and how to record the comparison scope. It keeps the file checksum for each distributed file. It also checks child lists and counts against the graph after a taxonomy change. Its release rule 30 calls for checking mapping endpoint types with the assembled package and its manifest-pinned dependency closure. The shared repository runs the playbook neutrality and HTML renderer tests in maintainer CI. These tests use project-specific fixtures. The release [file audit](../B66-release-file-map/README.md) checks the assembled skill files. The ledger proposes that audit as the in-project successor to the two predecessor tests.

Copy the staged `skills/` tree and `migration/skills-source.json` into the assembled bundle. The file migration audit compares the bundled receipt with the source checkout and checks every skill file's bytes and records its Git mode. On filesystems with executable bits, it checks them against the recorded mode. When the shared skills change, restage from the new reviewed commit and update both records before assembling the next candidate.

## Source review

When refreshing a skill pin after the owner approves the predecessor dispositions, pass `--approved-exclusions ds_business_process/migration/owner-approved-exclusions.csv`. The stager keeps the historical citation on a supersession only when the approval describes the same disposition and the cited maintainer file has identical bytes and Git mode at both commits. The source receipt still records the new pin for the bundled files. If a cited maintainer file changes, the stager records the new basis for review.

The independent review returned READY for shared skills commit `d994c2470688e83f3a43ce3154ba943510bdc79c`. The ontology suite reported 412 tests with zero failures and ten live checks skipped. The shared repository's separate local full check passed. The hosted check job `147567586935` and Cursor review both reported success for that head. The merge produced the source pin `05d72554ab3e540e3075c504eefbbd3330677794`. The source receipt above records the staged files and their hashes. The pin includes the earlier child-list guidance and the canonical RDF comparison procedure added for SG-17.

The previous 1.0 pin was merge commit `8bac2d1b982477d7f693a09086e8ebdf5734f099`. Kimi 3.1 Pro approved the reviewed changes. The owner approved advancing the update, and hosted CI and Cursor's merge review passed. That release staged 167 files, including the three predecessor tools, and records all 151 predecessor skill paths. [Source receipt](../../migration/skills-source.json) · [Approval record](../../registers/owner-answers/DSBP-DEC-0409-to-0410.md)

The previous source pin was merge commit `016f92c000ede8f4f225284486719f7e3ebfac35`. Kimi 3.1 Pro approved the corrected guide. Hosted checks passed, and the PR reviewer confirmed the correction before merging. The staging comparison changed only the module-registration guide and preserved the approved predecessor skill dispositions. [Owner approval](../../registers/owner-answers/DSBP-DEC-0413.md)

The projection skill uses the Python executable that uv provides for each nested command. In GitHub Windows run `48739640455`, the previous command found a Python outside the environment that held rdflib. The shared fix applies across domains. [Windows validation decision](../../registers/owner-answers/DSBP-DEC-0417-to-0418.md)

Windows run `48771780662` built the issued package and reached the N-Triples check. The new pin writes LF on every host so that the writer and the exact-byte check agree. The check still rejects noncanonical output.

Windows run `48788524289` passed RDF projection and reached the Neo4j store rehearsal. The report writer now uses descriptor-based permission changes only when Python provides them. Claude Opus 5.5 reviewed the fix. The same release approval requires the next Windows rehearsal to pass. [Windows validation decision](../../registers/owner-answers/DSBP-DEC-0417-to-0418.md)
