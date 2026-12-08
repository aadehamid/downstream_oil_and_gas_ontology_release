# Core vocabulary and release builder

The 1.2 Core vocabulary file introduced 65 terms. All 65 have successors in
the [Core term map](../../migration/core-term-map.csv) and the selected Core
package. The test compares their types, labels, definitions, domains, ranges,
notation and scheme memberships with the frozen 2.4.0 graph. It checks the 22 reviewed definition replacements in the new namespace against the B189 and B191 changes recorded in DSBP-DEC-0321 and DSBP-DEC-0323. The protected package remains available at its original path and identifiers. [B189 evidence and replay](../B189-core-definition-evidence/README.md)

The earlier
provisional definition of `responsibleDomain` was already superseded in
the protected release. The new package keeps that property's deprecation
and the `businessDomain` property. Original citations remain at their
protected 1.2 paths. The working Core uses updated historical citation
wording where needed. The [package audit](test_b66_release_file_map.py)
rebuilds the expected graph from the working source and refuses a resealed
package that omits a required source fact. Core staging keeps both historical
annotations and uses their SHACL rules for language-tagged values under
DSBP-DEC-0210. The staging test accounts for the two former RDF range
assertions.

| Earlier template step | Current procedure |
| --- | --- |
| Pin two process maps and the earlier Core package | Verify the signed [Core change plan](../../intake/README.md#prepare-a-core-process-map-change-for-review) against the package index. The plan binds the selected graph and source commit. |
| Build approved process and business-area additions | Stage the verified plan as a source patch and rebuild Core locally. Validate the rebuilt graph against the selected Core shapes and replay the affected competency answers. The added RDF statements can also be recovered from the built graph pair. |
| Select the version and dated release record | Use the [indexed version procedure](../B72-release-package-inputs/README.md#rehearse-a-version-change) and the project's approved change record. Keep the previous verified index and compare it with the new selection. |
| Package and verify | Use [the preview assembler](../B72-release-package-inputs/assemble_preview.py) to build the candidate preview in a new directory. After approval, use [the issued assembler](../B72-release-package-inputs/assemble_issued.py) to build Turtle, JSON-LD, shapes, catalog, changelog and manifest. Generate [counts and facts](../B72-release-package-inputs/core_reports.py) from the selected graph, then verify the package hashes and replay the competency questions. |

Keep the exact source commit and package file hashes in the index. Record
the change decision and approval in the release evidence. The release owner
approves the candidate. The previous issued package stays available for
comparison and rollback. The protected 1.2 template and its inputs remain
available for historical reconstruction.

The [issued cut procedure](../B72-release-package-inputs/README.md#build-the-approved-issued-selection)
records the approval by hash in the issued index. Its manifest records the
approval words, the version, the dependency pins and the file hashes. Use
the indexed source commit and the approved preview index hash to reproduce
the cut. Rebuild into a new directory and verify the selected files.
[Issued assembly tests](../B72-release-package-inputs/test_assemble_issued.py)
exercise the cut with a complete synthetic selection and test that changed
graphs and shapes stop the build.

The synthetic cut covers all 13 module slots. The real issued run and its
release evidence follow the owner's approval of the 1.0 candidate.
