# Core source identity

Under DSBP-DEC-0428 the working Core takes the header IRI and the release creator of the Core package issued in release `downstream-ontology-1.0.0` (tag commit `8faef34e`), and carries no predecessor version values. Its rights statement is the pre-release working-copy sentence the other module sources carry. B70's staging drops that sentence, and the issued package carries "Licensed under CC BY 4.0". That decision amends DSBP-DEC-0215, which had kept the inherited creator literal in the working Core. The build makes four changes to `ontology/core/core.ttl`:

- The header IRI moves from the predecessor's `https://w3id.org/mpc/ontology/modules/core` to `https://w3id.org/ds-bp/ontology/modules/core`. Every `skos:inScheme` and `skos:topConceptOf` link follows it.
- The predecessor's version IRI, prior version, version number, issue date and modification date leave the header. The package assembler writes the release values (B72).
- The rights statement "All rights reserved. Proprietary." gives way to the working-copy CC BY 4.0 statement that the other module sources carry. The APQC notice ships beside the package (B75).
- `dcterms:creator` names the Core ontology decision owner office, a `dcterms:Agent` with an English label, as DSBP-DEC-0215 requires of the package.

No `w3id.org/mpc` IRI is left in the working Core. Staging (`B70-core-release-shapes/stage_core.py`) now accepts only the release header, so it no longer moves the header or replaces the creator. The staged Core has the same triples as the one staged before this batch. The test checks the build, the header, the exact staging difference, and that staging refuses the predecessor header.

The working history in the Core notes is a separate change.
