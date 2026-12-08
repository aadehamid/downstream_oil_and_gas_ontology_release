# Reusable skills in the release bundle

The release stages the six reusable skills from an exact reviewed commit of the maintained skills repository. The stager runs the portable copy command from the pinned commit. That command selects and checks the release files. The stager records their hashes and executable modes and accounts for every predecessor skill file.

Three release tools have no corresponding file in the maintained skills repository. The staging plan keeps their predecessor bytes. The release rehearsal still needs to check those tools with the selected skill versions and the new runbooks.

Run the stager with the local maintained checkout, the reviewed source commit and a new staging directory.

```sh usage=ds_business_process/batches/B71-skill-bundle/stage_skills.py
python3 ds_business_process/batches/B71-skill-bundle/stage_skills.py \
  --source "$shared_skills_repo" --commit "$reviewed_skills_commit" --out "$skill_stage" --reviewed-source
```

Use a reviewed source commit that includes the portable copy command. The [skill ledger](../../migration/skills-files.csv) accounts for the 151 inherited paths. The [source receipt](../../migration/skills-source.json) records the assembled files, including supporting files added since the predecessor. Both records use shared commit `5b053e6f697e67c00d8bfc6577daf5af194c1fe8`. The staged ontology skill checks child lists and counts against the graph after a taxonomy change. Its release rule 30 calls for checking mapping endpoint types with the assembled package and its manifest-pinned dependency closure. The shared repository runs the playbook neutrality and HTML renderer tests in maintainer CI. These tests use project-specific fixtures. The release [file audit](../B66-release-file-map/README.md) checks the assembled skill files. The ledger proposes that audit as the in-project successor to the two predecessor tests.

Copy the staged `skills/` tree and `migration/skills-source.json` into the assembled bundle. The file migration audit compares the bundled receipt with the source checkout and checks every skill file's bytes and records its Git mode. On filesystems with executable bits, it checks them against the recorded mode. When the shared skills change, restage from the new reviewed commit and update both records before assembling the next candidate.
