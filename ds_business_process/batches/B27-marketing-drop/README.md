# Batch B27: the untested Marketing facts dropped on the owner's sample rule

This batch drops 179 Marketing links that nobody had tested for public evidence, so no later batch waits for evidence on them. The owner chose the rule on the decision card of 2026-12-01; the core does not change.

Two words have a fixed meaning here. A held fact is out of the core and waits for a batch that finds public evidence for it. A dropped fact is out of the core and no batch looks for evidence for it, though the same link can come back as a new fact on evidence. The facts come from 1.2, the earlier ontology release (KPI Store 1.2) this one starts from.

Status: applied to the working core, DSBP-DEC-0098 (decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out --term-map-out --source-map-out --fact-map-out --removals-out --dropped-out` applies the batch on top of batch B26 and writes the working core, `../../ontology/core/core.ttl`, with the migration map, the approved list, the term map, the source map, the fact map and the removals list under `../../migration/`, and this folder's `dropped.csv`. This batch's test takes the byte comparison of those files over from B26's (DSBP-DEC-0050). (Note of 2026-12-01: batch B28's test takes the release files over, DSBP-DEC-0100; this batch's test keeps comparing `dropped.csv`.)

## Why

Batch B22 (DSBP-DEC-0093) held 431 of 1.2's process-to-process facts until a public source supports them. Batch B24's `PLAN.md` ranked them in groups by the sources likely to state them. Its group 5 is Marketing: 194 facts whose subject and object both sit under Marketing, most of them links between steps that one marketing organization designs for itself. The plan said: "The plan is to test a sample of 20 first, and to propose dropping the group if fewer than 5 find evidence." Question 5 of B24's `VOCABULARY.md` put that rule to the owner, and batch B26 left it open, since it is not about the vocabulary.

The owner answered on the decision card of 2026-12-01 in the project thread, to the question "Drop the untested Marketing links if a 20-fact sample finds little evidence?": "Yes: sample 20, drop if under 5". The other options were "No: research every link" and "Keep them held for now". The chosen option's description on the card said that, of the group's 194 links, 20 are tested, and "if fewer than 5 have public evidence, the rest are dropped with a record, and any can return later on evidence." The sample's result, 1 of 20 with its make-up (14 earlier, 6 at random, 0 of the 6), was reported to the owner in the project thread at 19:58 UTC, before the owner answered at 20:27 UTC. This batch applies the rule, delegated under DSBP-DEC-0040.

## The sample

`sample.csv` lists the 20 facts the sample read: the 14 an earlier pass examined, the card and credit facts read for batch B25, and the 6 drawn at random from the facts nobody had tested. Each row has the fact's B22 record, its ends and predicate, how it was chosen, its verdict and the reason. The research behind it is kept in the project's working files, outside this repository, as `../../README.md` says of the working research.

1 of the 20 passes: DSBP-P-000574 Loyalty and Cards Management (Marketing) governedBy DSBP-P-000618 Manage Credit & Risk, which batch B25 restored as DSBP-F-000002. None of the 6 drawn facts passes. 1 is under the line of 5, so the rule drops the group.

The sample has a caveat. The 14 facts of the earlier pass were not drawn at random: they are the card and credit facts, chosen because they were the likeliest to find evidence. Only the 6 drawn facts estimate the rest of the group, and they found 0 of 6. Six facts are a small sample. They give no sign that the rest would pass. They cannot show that none would, or how many.

The draw sorts the pool by the B22 record IRI and calls `random.Random(20261201).sample(pool, 6)` in Python 3. `build_candidate.py` runs the draw again and refuses a sample whose drawn rows differ from it.

Each fact was read against B24's `PLAN.md` and the ontology skill's rules 12 to 18 of `generalization.md`: a fact passes only on a published standard for the subject's work, a regulator's rule that binds the party doing it, or the public disclosures of 3 or more independent organizations, each quotation naming both kinds of work and the link. The 6 drawn facts link strategy, design or measurement steps inside one marketing organization. No regulator speaks to any of them, and no source found names both kinds of work together with the link. For three of them, EDGAR full-text searches of refiners' and fuel marketers' 10-Ks for the phrase the fact turns on found no hits in those companies' filings, and the web searches found consultancy and trade-press pages only, which count as support at most.

## What changes

The pool is computed from the data. The script takes B22's held facts (`../B22-fact-dispositions/dispositions.csv`) whose fact-map row still holds them, and places each end under its ancestor two levels below the root, read from the core's `skos:broader`, as B24's `PLAN.md` groups them. The group is the facts whose ends both sit under Marketing. The pool is that group less the 2 facts batches B24 and B25 restored, which the fact map retains, and less the 14 the earlier pass examined, one of which B25 restored. 179 facts are left: the pool.

The batch reads "untested" in the card's question as of the time the card was posted. The draw came later, so the 6 drawn facts were untested then and fall under "the rest are dropped"; they were read since and failed. The 13 other facts of the earlier pass had been examined before the card, so they are not untested, and the batch keeps them held. "The rest" could be read to cover them too, which would drop 192; the batch takes the narrower reading, since a held fact can still be dropped later and nothing is lost.

This batch drops the 179 facts of the pool, the 6 drawn among them. `dropped.csv` lists each with its B22 record, its ends by neutral ID and label, its predicate, whether it was drawn for the sample, and the reason: "Marketing group dropped on the owner's sample rule, DSBP-DEC-0098", with the sample's result. The fact map's 179 rows for them stay `excluded` with no new IRI, and each note turns from "held: ..." to "dropped: ..." with that reason, as B22 records the facts it dropped. So check V2 still passes, and a later restoring batch, which takes only a row the fact map holds, cannot restore one of them by mistake.

A dropped fact is not barred for good. As the skill's rule 12 says for a dropped trigger link, a later batch may add the same link as a new fact on rule 13's evidence and rule 14's term check. The dropped fact's own row stays excluded, and the new fact gets no row, since the fact map holds the baseline's facts only.

Nothing in the core changes: the facts left it with batch B22. The core, the process, term and source maps, the approved list and the removals list are B26's. The removals list still names each dropped fact's direct triple, since the triple stays out of the core (check V7). The core still has 556 processes.

After this batch, 250 of B22's facts still wait for a restoring batch, and 429 of the 431 facts B22 held remain out of the core: the 250 and the 179 dropped. Of the Marketing group, 13 still wait: the facts the earlier pass read and could not restore, each with the reason B25's README and the research give. Some of them carry questions the owner has not answered yet (DSBP-DEC-0096). Batch B22's `dispositions.csv` is B22's record and does not change, so a fact's state is read from it together with B24's and B25's `restored.csv` and this batch's `dropped.csv`.

## Result

V5 stays at 3. Checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, and the taxonomy gate holds with B26's `taxonomy-known.csv`. Competency question 39's graph part stays empty: 152 of the facts still waiting are `dependsOnOutputOf` or `informedBy`, the predicates its query follows besides `triggeredBy`, and none of them is restored yet.

## Tests

`test_b27_marketing_drop.py`, written before the release files were rebuilt (DSBP-DEC-0011):
- `sample.csv` is pinned: 20 rows, 14 from the earlier pass and 6 drawn, 1 passing, and the drawn rows are what the draw gives. A sample of another size, with a row twice, an unknown kind or verdict, or no reason, is refused, and so is a fact outside the Marketing group, 5 or more passes, a drawn row the draw does not give and a drawn fact that passes, each with a tamper test.
- The pool is B22's held Marketing facts less the earlier pass's and the restored facts, computed from the hierarchy, and `dropped.csv` lists each with its ends and reason. A fact the fact map does not hold is refused.
- The fact map is B26's with each dropped fact's note turned from held to dropped, still excluded; the core, the other maps, the approved list and the removals list are B26's.
- V5 stays at 3; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass; the taxonomy gate holds.
- The README, the decision row, BUILD-STATUS and the dated notes in B22's, B24's, B25's and B26's records state the facts and the figures, each computed from the data.
- The release files and `dropped.csv` are what `build_candidate.py` writes, byte for byte, and `scripts/check.sh` runs this test. (Note of 2026-12-01: batch B28's test takes the comparison of the release files over, DSBP-DEC-0100, and this test keeps comparing `dropped.csv`.)
