# Market Data recovery

The working ontology and shapes came from the verified 12-module preview. The manifest records the preview's assembly commit and file hashes. Recovery removed the release version and dependency pins from the ontology header. The working module retains the market terms, source records and shapes. It declares Party as the source of the EIA Petroleum Marketing Monthly glossary record.

`sources.csv` recovers the publications whose addresses were missing from the source register. Each row uses the title, publisher, date or version, and access date carried by the preview. The market source tiers need confirmation against the reviewed B33 evidence.

The working graph distinguishes market observations, their price basis and pricing location, and the recipes for crack spreads. The original observation question still needs explicit commodity, specification, differential marker and currency coverage. The final predecessor map and publication package remain open.

## Issued assessment versions

[Decision DSBP-DEC-0170](../../registers/decision-register.md) adds an optional profile for publisher-issued versions. An issued version links to a market observation and carries the publisher, price kind, and source evidence. Use Dublin Core's `dcterms:issued` at the precision the source supports. A correction can point to an earlier issued version for the same observation, publisher and price kind. An external record reference can identify where a licensed user can retrieve the value.

[Question 74](../../regression/queries/q74-issued-assessment-at-cutoff.rq) tests a synthetic sequence with an original and a same-day correction. It returns the latest evidenced issue in the supplied records at each cutoff and its external record identifier, when present. If a date-only or undated record could change the answer, or two candidates tie at the latest timestamp, the query returns the result as indeterminate. The identity of the observation supplies the delivery period. The query also matches the publisher and price kind. If a cutoff concerns a specific channel, use issuance evidence for that channel. [Publisher evidence](../../research/module-coverage-review.md#market-assessment-corrections)
