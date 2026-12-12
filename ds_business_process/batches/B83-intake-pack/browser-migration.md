# Intake browser rehearsal

The Node.js harness exercises the built 1.0 form in a locally installed Chrome
or Edge. It records unexpected resource requests and browser errors. The
[operator instructions](../../intake/README.md#rehearse-the-browser-form) cover
installation, browser selection and screenshots.

## Predecessor checks

The list below follows the checks in the protected 1.2 browser harness. The
[1.0 test](test_intake_browser.mjs) uses the reviewed package choices and the
current questionnaire. It runs one sequence and stops at the first failure.
The sequence preserves answers across related actions such as switching forms
and reloading a draft. The table traces equivalent checks without promising
one result or screenshot for every predecessor case. The failure output
names the failing assertion and its location.

| 1.2 check | 1.0 evidence |
| --- | --- |
| 1. Load | Load the form from disk and check the heading, sections, tabs, buttons and offline behavior. |
| 2. Fill | Check required counts after typing answers and selecting access. |
| 3. Narrow list | Change the area and process. Check the changed lists against the indexed hierarchy. |
| 4. Conditional | Change whether the request defines a measure and check whether nature is shown. Check that the former classification sequence is absent. |
| 5. Routing | Open Domain activation and Process map request. Check the restricted-data reviewer list. |
| 6. Save | Download answers and check the saved form, values, filenames and signatures. |
| 7. Load file | Import the included measure example, check its collapsed request details and sign-off count, then compare the re-export with the original. |
| 8. Draft | Reload an unsaved answer and test both outcomes of the clear confirmation. |
| 9. Phone | Check all tabs at 390 pixels, the section menu, touch targets and room for the file controls. |
| 10. Theme | Start light on a dark system, preserve a chosen dark theme, then follow a system theme change. |
| 11. Next step | Check who handles an inactive domain and open the right form by keyboard. |
| 12. Bad file | Reject malformed inputs without overwriting the current answer. Show markup as text in a valid input. |
| 13. Other form | Import a domain activation request while another form is open. Check that the browser switches forms, ignores a foreign answer and keeps the KPI name. |
| 14. Detail | Require the missing step's description and update the count once it is entered. Check per-role explanations under the current classification. |
| 15. Conflict | Check that a defined name in Core adds the Domain Owner signature once the intake has its own definition. Check an undefined name too. |
| 16. Bad draft | Reject damaged drafts as a whole, retain the rejected text and verify that a new draft can be saved and restored. |
| 17. Hidden | Keep a hidden role out of search, retain it on import and export, and leave an omitted status unset. |
| 18. Added | Run [rehearse_added_role.sh](rehearse_added_role.sh) separately from the default browser check. It builds with external settings, chooses a local role, exports its stable ID and runs the answer checker. |
| 19. New fields | Start at Draft, check the threshold date, and check the grain, objective, owner and steward counts. |
| 20. Guide | Check the guide link on a phone layout and follow the built guide back to the form. |
| 21. Alias | Load the earlier ID and label for an adopted role, keep one canonical choice and restore it from a draft. |
| 22. Term change | Check the Ontology Owner requirement for each compatibility answer and export the chosen measure's ID. |
| 23. Reference | Check specialist, system and table routing and export the system request. |

The former classification questions used a single outcome and could require
an extra document in that sequence. The current form asks for a measure nature,
its roles and the reasons for those choices. The rationale and missing-step
tests exercise the current requirements. The settings cases use neutral
examples and keep the browser behavior checks independent of past deployment
labels and catalogue counts.

## Rehearse an added role

Use the source checkout with the browser tooling installed. Run
`bash ds_business_process/batches/B83-intake-pack/rehearse_added_role.sh "$bundle" "$index" "$work" --preview`.
Set `work` to a new directory in an existing operator workspace outside the
reference bundle and checkout. Omit `--preview` for a release index.

The command copies the default settings, adds Sample Review Coordinator,
and builds a pack. It runs the browser harness with `--added-role-output`
and sends the browser's saved answer to the checker. It verifies the
checker's exit status and the two expected messages. The rehearsal exits
successfully when the checker reports that the unfinished request stays in
intake and that the Architect should confirm the role in the deployment's
organization module. Keep the workspace with the rehearsal evidence.

When the pack already includes the sample role, use the browser harness
with `--added-role-output` and a new path ending in `.kpi-intake.json`.
The harness writes the file after its checks pass. It refuses to overwrite
an existing file.
