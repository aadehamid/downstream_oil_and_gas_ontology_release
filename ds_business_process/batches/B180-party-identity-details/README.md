# Party identifiers, addresses and contact details

Decision DSBP-DEC-0312 adopts the identifier and address wording and records the limits of the other comparisons. The identifier can describe a party or site. Its type is required and its issuer is optional. Address usage and validity remain local model rules. UBL and RFC 6350 support the applicable address, contact and legal-entity name clauses. [Party definitions and scope](../../ontology/party/README.md#identity-and-contact-definitions) · [Sources](sources.csv) · [Quoted passages](quotes.csv)

The batch compares its four reviewed files against a replay of the historical B32 output with the approved patch applied. It checks definition and source coverage, unchanged RDF outside the reviewed annotations, and consistent migration statuses. Run the [structural replay](../../validation/replay_structural_annotations.py) for `party` with `--check` or a new `--out-dir`.
