# Reusable skills in the release bundle

The release stages the six reusable skills from an exact reviewed commit of the maintained skills repository. The stager runs the portable copy command from the pinned commit. That command selects and checks the release files. The stager records their hashes and executable modes and accounts for every predecessor skill file.

Four release tools have no corresponding file in the maintained skills repository. The staging plan keeps their predecessor bytes. The release rehearsal still needs to check those tools with the selected skill versions and the new runbooks.

Run the stager with the local maintained checkout, the reviewed source commit and a new staging directory.

```sh usage=ds_business_process/batches/B71-skill-bundle/stage_skills.py
python3 ds_business_process/batches/B71-skill-bundle/stage_skills.py \
  --source "$shared_skills_repo" --commit "$reviewed_skills_commit" --out "$skill_stage"
```

Use a reviewed source commit that includes the portable copy command. The [skill ledger](../../migration/skills-files.csv) accounts for the 151 inherited paths. The [source receipt](../../migration/skills-source.json) also covers new supporting files. The checked-in records describe a local rehearsal at `3df7bfcc22156683d865053ab6179419088da6bd`. The shared changes await review. Restage both records from the reviewed source before final assembly.

Copy the staged `skills/` tree and `migration/skills-source.json` into the assembled bundle. The file migration audit compares the bundled receipt with the source checkout and checks every skill file's bytes and executable mode. When the shared skills change, restage from the new reviewed commit and update both records before assembling the next candidate.
