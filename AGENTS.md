# Agent instructions

For coding agents working in this repository: Claude Code, Codex, Cursor, Gemini, Kimi, Pi and the rest. People start with `ds_business_process/README.md`, the downstream ontology 1.0 that this branch holds. The root `README.md` describes KPI Store 1.2, which the downstream release grew from.

## Shared memory

- At session start, read the shared memory: `scripts/memory.sh brief`. Before work on a topic an earlier session may have touched, run `scripts/memory.sh recall <words>`.
- Before you finish, save the decisions, corrections and findings a later session needs and cannot find by reading the repository. Read `.agents/skills/project-memory/SKILL.md` before your first save.
- Memory supplements the record. Decisions are on the record only in `ds_business_process/registers/decision-register.md` (DSBP-DEC-0051 set up this memory).

## Consistency graph

- Before you change what an ID names (a decision, a competency question, a B3 change, a file), run `python3 ds_business_process/validation/dsbp_graph.py impact <ID>` and read what the change touches.
- After you change a document of the build, run `python3 ds_business_process/validation/dsbp_graph.py check`. `ds_business_process/validation/README.md` says what it checks.

## Checks

- Before you push a change whose files are all under `ds_business_process/`, run `scripts/check-dsbp.sh`. It is the per-PR check of such a change, and CI runs it on such a pull request (DSBP-DEC-0103) only when `ds_business_process/batches/batch_suite.py status` shows that a frozen test can be left out in CI's checkout. Otherwise CI runs the full lane. The pre-push hook picks it by itself for such a push (`scripts/lane.sh`).
- Before you push any other change, run `scripts/check.sh`. It runs every test, the memory tests among them.
- CI runs the full `scripts/check.sh`, split into parts, on every other pull request and on a run started by hand. Start one by hand at the end of each wave and before the release, with the input `stores` off unless the stores are to be loaded (DSBP-DEC-0101).
- Push the fixes of a review round together, in one push. Each push restarts CI.
