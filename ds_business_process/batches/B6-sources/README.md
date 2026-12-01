# Batch B6: 1.2's cited sources, checked at their web addresses (applied)

Status: applied by script on top of batch B5 (DSBP-DEC-0054, decided, delegated under DSBP-DEC-0040). `build_candidate.py --out --map-out --approved-out` writes the working core, `../../ontology/core/core.ttl`, with `../../migration/core-process-map.csv` and `../../migration/core-approved.txt`. This batch's test took the byte comparison over from B5's (DSBP-DEC-0050). Note of 2026-11-29: batch B7 builds on this result and its script now writes those files; B7's test makes the comparison, and this batch's was retired (DSBP-DEC-0062).

## What changes

1.2 cites 49 sources by IRIs it minted under its own namespace, such as `https://w3id.org/mpc/ontology/source/src-eia-gloss-001`. A reader can't open such an IRI, and check V5 finds the namespace. One of the 49 is the private Step 3c workbook. `register.csv` has one row for each of the other 48 except APQC: 47 rows. On 2026-11-28 each source's web address was tried. 38 pages were read, 7 refused an automated read, and 2 sources had no address of their own to try. Each row records what was found, and gets one of these dispositions:

| Disposition | Count | What the batch does |
|---|---|---|
| verified | 19 | The page is the named work. Its web address becomes the source's IRI, with the title, publisher, version or date the page shows, and the access date. |
| verified-paywalled | 4 | As above. The page is the publisher's own page for the work, and the text itself is sold or for members: two Energy Institute guides, one Springer chapter and NAESB's gas standards. |
| corrected | 6 | As above. The page is the work, but 1.2 recorded its title or author wrongly, and the row has the corrected one. The note says what changed. |
| partial | 9 | The web address becomes the IRI, but the page is a hub, catalogue or landing page for the work, not the work itself, so the node gets no access date. The note says what the page is and the date it was read. Check V6 refuses the source for any new or changed definition until a person reads the work. |
| unverified | 7 | The same as partial, but the page refused an automated read. |
| not-found | 2 | Nothing changes. 1.2's CCRO risk standards gave only CCRO's home page, which was read and does not name them; its FASB credit-loss source gave only FASB's home page, which refused the read. Both minted nodes stay until a public copy is found. (Note of 2026-12-01: batch B21, DSBP-DEC-0092, moves both nodes to `https://w3id.org/ds-bp/ontology/source/`; they are still the minted records, with no public copy.) |

So 45 sources move. Every citation of a moved source's minted IRI moves to its web address, and the minted node leaves. 1.2's use limits on each source (its `dcterms:rights` notes, such as "evidence only, not text to copy") move to the new node unchanged. 1.2's own citation strings and minted identifiers leave with the minted node, since the register's title, publisher, version and date replace them. Twelve of the new nodes' comments mention 1.2, saying what 1.2 recorded; the batch that rewrites 1.2's editorial notes rewords them too. The private workbook leaves every concept that cites it (DSBP-DEC-0002), and its node leaves too.

A site that holds many works, such as FASB's codification, is titled as the site, and the note names the part 1.2 cited, so the next part cited from it reuses the node.

APQC's Process Classification Framework, cited 280 times, is not in this batch. In an industry reference it is a crosswalk only, and Step 0's APQC re-check decides what stays of it.

## What this does not do

It does not re-check the claims that 1.2 cites each source for. A definition's claims are checked when a batch rewrites that definition, as B5 did for 27 of them. Where a page is now a newer version than the one 1.2 read, such as NAESB's standards (4.1 now, 4.0 then), the row says so.

## What guards the change

Every process that cited a moved source or the workbook goes on the approved list for check V3, so the list now names 547 of the 709 processes, and V3 passes any change to them. Two things stand in for it: the byte comparison of the release files, and a test that the only statements that differ from B5's core are source citations and the source nodes themselves.

## Result

- Checks V2 to V4 and V6 to V8 pass, and V1 passes on the shipped tree. Check V5 falls from 1,454 to 1,408 failures, since 46 minted source IRIs are gone. (Note of 2026-11-30: the test now pins 1,464 and 1,418, because batch B8 added rows for two company system names to the terms register, the planning screen in two forms and the planning database, DSBP-DEC-0069; the fall is still 46.)
- 230 of the 709 processes now cite at least one source that meets every point of check V6. 273 cite only APQC, a hub, an unverified source or a not-found source. 206 cite nothing: they cited only the workbook, or nothing even in 1.2.
- `check_taxonomy.py` fails only where `taxonomy-known.csv` says, the same list as B5's.

## The tests, written first

`test_b6_sources.py`:
- On B5's core, the minted sources and the workbook are there. On this batch's core, each moved source's citations all follow it to its web address, with the row's title, publisher, version, date and note and 1.2's use limits, and the not-found ones keep theirs. (Note of 2026-12-01: batch B21, DSBP-DEC-0092, moves both nodes to `https://w3id.org/ds-bp/ontology/source/`; they are still the minted records, with no public copy.) Nothing else differs from B5's core.
- The release checks pass, V5 falls by 46, and the approved list and the 230, 273 and 206 above are what the build gives.
- A moved source has an access date exactly when its work was read. V6 refuses an unread one for a new definition.
- The register is refused when a disposition is unknown, an access date doesn't fit the disposition or is not a date, a title, publisher or (for a read work) version is missing, an address is not public, an issue date is malformed, or two rows share a web address. It covers every minted source but APQC and the workbook, each disposition has the count above, and every row that is not a plain "verified" says why in its note.
- The release files equal a fresh build, byte for byte, and B3's old approved list is gone. Note of 2026-11-29: both tests moved to batch B7's test file (DSBP-DEC-0062).
