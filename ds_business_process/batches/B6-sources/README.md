# Batch B6: 1.2's cited sources, checked at their web addresses (applied)

Status: applied by script on top of batch B5 (DSBP-DEC-0054, delegated under DSBP-DEC-0040; decided when the independent review agrees). `build_candidate.py --out --map-out --approved-out` writes the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`. This batch's test took the byte comparison over from B5's (DSBP-DEC-0050).

## What changes

1.2 cites 49 sources by IRIs it minted under its own namespace, such as `https://w3id.org/mpc/ontology/source/src-eia-gloss-001`. A reader can't open such an IRI, and check V5 finds the namespace. One of the 49 is the private Step 3c workbook. `register.csv` has one row for each of the other 48 except APQC: 47 rows. Each source was opened at its web address on 2026-11-28, and the row records what the page showed. It gets one of these dispositions:

| Disposition | Count | What the batch does |
|---|---|---|
| verified | 24 | The page is the named work. Its web address becomes the source's IRI, with the title, publisher, version or date the page shows, and the access date. |
| verified-paywalled | 3 | As above. The page is the publisher's own page for the work, and the text itself is sold: two Energy Institute guides and one Springer chapter. |
| corrected | 4 | As above. The page is the work, but 1.2 recorded its title or author wrongly, and the row has the corrected one. The note says what changed. |
| partial | 7 | As above. The page is a hub, catalog or landing page for the work, not the work itself, and the note says so. |
| unverified | 7 | The web address becomes the IRI as well, but without an access date: the page refused an automated read. Check V6 then refuses the source for any new or changed definition until a person reads it. |
| not-found | 2 | Nothing changes. 1.2's CCRO risk standards and its FASB credit-loss source gave only a home page, where the work can't be found, so their minted nodes stay until a public copy is found. |

Every citation of a moved source's minted IRI moves to its web address, and the minted node leaves. The private workbook leaves every concept that cites it (DSBP-DEC-0002), and its node leaves too.

APQC's Process Classification Framework, cited 280 times, is not in this batch. In an industry reference it is a crosswalk only, and Step 0's APQC re-check decides what stays of it.

## What this does not do

It does not re-check the claims that 1.2 cites each source for. A definition's claims are checked when a batch rewrites that definition, as B5 did for 27 of them. Where a page is now a newer version than the one 1.2 read, such as NAESB's standards (4.1 now, 4.0 then), the row says so.

## Result

- Checks V1 to V4 and V6 to V8 pass. Check V5 falls from 1,454 to 1,408 failures, since 46 minted source IRIs are gone.
- 266 of the 709 processes now cite at least one source that meets every point of check V6. 237 cite only APQC, an unverified source or a not-found source. 206 cite nothing: they cited only the workbook, or nothing even in 1.2.
- `check_taxonomy.py` fails only where `taxonomy-known.csv` says, the same list as B5's.

## The tests, written first

`test_b6_sources.py`:
- On B5's core, the minted sources and the workbook are there. On this batch's core, each moved source's citations all follow it to its web address, and the not-found ones keep theirs.
- The release checks pass, and V5 finds fewer failures.
- A moved source meets V6 exactly when it was read. V6 refuses an unverified one for a new definition.
- The register is refused when a disposition is unknown, an access date doesn't fit the disposition, or two rows share a web address. It covers every minted source but APQC and the workbook, and every row that is not a plain "verified" says why in its note.
- The release files equal a fresh build, byte for byte.
