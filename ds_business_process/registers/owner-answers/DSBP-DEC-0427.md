# Owner answers for the 1.0.1 ontology fixes

Date: 2026-12-14

Four reviewers checked the 1.0.0 ontology. Their findings showed predecessor names and working history in the published graphs, market-data terms that rest on one company's filing, and a locked question that passes only because Core has few process-to-process links. The agent put four questions to the release owner in a dialog. The owner chose one option for each. The chosen options are quoted below as the dialog showed them. The questions are too, except question 1, which is edited as its note says.

Before the dialog, the owner gave this instruction:

> it is okay if you make chnages to the ontology to fix issues in it. infact yiu should review the intology as well to make sure there are nonissues .

## 1. Company and vendor names in examples

Question:

> Core and market data quote [the predecessor company and its partnership] in skos:example, and System names [two vendor products]. The current check allows this. What should a company-agnostic reference do?

The quoted question is edited to remove company and product names. The owner's words and the chosen option are verbatim.

Chosen option:

> Neutral wording (Recommended)
>
> Rewrite the examples without company or vendor names; keep the filings as cited sources.

## 2. The predecessor's working history

Question:

> About 500 Core notes and 8 module headers record the predecessor's working history ('1.2's intake review…', 'Generalized from KPI Store 1.2…'). Where should that history live?

Chosen option:

> Move out of graph (Recommended)
>
> Strip it from the published graphs; keep lineage in the migration records and changelogs.

## 3. Market-data terms with one company's evidence

Question:

> Nine market-data terms (composite crack spreads and blend profiles) rest only on the predecessor's 10-K, and the model copies its reporting blend. Web fetch is blocked, so I can't find new sources. What should happen?

Chosen option:

> Hold until sourced (Recommended)
>
> Mark them held by decision in 1.0.1; you or a later session add a standard or two more companies.

## 4. Locked question 39

Question:

> Locked question 39 (what is affected if a meaning changes) passes only because Core has almost no process-to-process links. How should 1.0.1 handle it?

Chosen option:

> Mark it partial (Recommended)
>
> Record by decision that Q39 is partial; restoring evidenced links is a later release.
