# Owner answers of 2026-12-15

Date: 2026-12-15

The triage of the 1.0.0 review findings left questions for the release owner. The agent put four of them to the owner in a dialog, and the owner chose one option for each. Each option label below is quoted as the dialog showed it; the sentence after it says what the option proposed. The owner also sent messages about the migration map, quoted after the dialog. The quotes keep the owner's spelling.

## 1. Release split

Chosen option:

> 1.0.1 then 1.1.0 (Recommended)

Release 1.0.1 ships the documents and the ontology fixes merged into the release branch on 2026-12-15. The shape constraints the review found missing and the other minor fixes ship in release 1.1.0. A deprecation waits for a major release or the owner's explicit approval.

## 2. Business domains

Chosen option:

> Drop the values (Recommended)

Remove the predecessor's business-domain values from Core and make the business-domain property optional. A deployment assigns its own domains.

## 3. Fractional crack-spread terms

Chosen option:

> Hold them too (Recommended)

Hold all sixteen market-data terms that each rest on a single company's annual report until a second independent public source supports each. They are the nine composite terms DSBP-DEC-0427 held and the seven fractional terms: `FractionalCrackSpreadSeries`, `FractionalRecipeLeg`, `crudeLeg`, `productLeg`, `legPriceDefinition`, `publishedRecipeName` and `legBarrels`. (`legBarrels` also cites the W3C XML Schema datatypes, which supports only its number type, not the term.) `priceOf` also cites only one filing, but it is the general link from any market price to its measure and is not held.

## 4. Competency questions and responsibility assignments

Chosen option:

> Query or park; no RACI (Recommended)

Write a query for each locked question whose data the ontology holds, and park each of the rest by decision with a trigger. Record that the reference ships no responsibility (RACI) assignments; each deployment keeps its own. Lock one Transport Mode question: which processes run on each mode of carriage.

## The owner's messages on the migration map

The owner first wrote:

> 1. migration map to be shipped

Later the same day, the owner wrote:

> if i dont want to see any comapnys name in this general version shouldnt we not include the map?

> Folks should not wnats to go from general to the old version. It is nly me the person that creates this taht will wnats to now this. But the consumer of the ontology should se the general one as the first one in their perspective

> I will even suggest that the migration map is local and gitignore and not ublish to the genralized ontology repo branch

The later words replace "1. migration map to be shipped", which is superseded. Item 5 of the decision records them: the migration map does not ship in the release. It stays local to the maintainer, is git-ignored, and is not published on the general ontology branch; removing it from the branch is a separate pull request. Consumers meet the general ontology as its first version.
