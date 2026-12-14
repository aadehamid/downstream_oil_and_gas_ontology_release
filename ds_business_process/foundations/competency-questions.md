# Competency questions

Status: 61 questions locked on 2026-11-27 by the owner (DSBP-DEC-0044, Step 1, policy 1), and 59, 67, 70, 20 and 22 locked on 2026-11-29 once their evidence was cited (DSBP-DEC-0056 to 0060), so 66 of the 70 questions are locked. The other 4, 41, 42, 43 and 50, ask about AI agents that read the ontology; the build has cited no standard, and no 3 or more independent companies, that set rules for such agents, so on 2026-11-29 they were moved to the company layer (DSBP-DEC-0061). Each is marked *(Moved)*: it keeps its number but is not part of the acceptance test, and a company that runs an agent on the ontology adds it back with its own rules. No question is held now; a question marked *(Held)* would wait for a later decision once its evidence is in.

The locked questions are the acceptance test for DS_Business_Process: if the ontology cannot answer one, the ontology is incomplete, not the question. The Step 11 regression runs SPARQL for the locked questions that have a query. It has 156 queries, described in the [regression guide](../regression/README.md). `regression/cases.json` assigns each query to its package graphs and any synthetic fixture. `regression/answers/` holds the expected rows for each query. `batches/B72-release-package-inputs/replay_questions.py` runs the replay, and the issued 1.0.0 packages passed all 156 queries. Locked questions 17, 30, 36, 56, 57, 58, 62 and 70 are known gaps: no query answers them in full. Question 39 is partial (DSBP-DEC-0427). Its two queries run in the replay. `q39b-meaning-dependents` returns definition and use links. `q39-downstream` is an empty-result control: its package answer is the header only, because the packages record no qualifying process dependency, and only its synthetic fixture returns rows. [Change impact](../regression/README.md#change-impact) The replay also has no query for locked questions 61, 63, 64, 65 and 68. A held question joins the test, and may support a design choice, only once it is locked; a moved question does neither.

Questions 1 to 55 carry over 1.2's 55 locked questions (`business_architecture/ontology/competency-questions.md` on `kpi-store/1.2`), with the same numbers. Where 1.2's wording named one company's systems, tools or data, the change is noted. Questions 56 to 70 add industry reference coverage. The predecessor's questions 56 and 57 carry over as Q71 and Q72 below. Q71 also retains the predecessor's replacement-cycle check.

Before a question is locked, every list of values a question names (fields, categories, roles) needs a standard or 3 or more independent companies behind it, as any reference term does (DSBP-DEC-0002). Where a question names values without that evidence yet, it is marked *(Evidence needed)*. Questions 20 and 22 carried 1.2 assumptions (party-role functions, loading authorization) and were locked once their evidence was cited (DSBP-DEC-0059 and 0060). Questions 41 to 43 and 50 carried one too (about AI agents), had no such evidence cited, and were moved to the company layer (DSBP-DEC-0061).

## I. Process structure
1. What are the child processes of process P, and what is its full path from the top?
2. Which processes are orphans: no parent, or no children where children are expected?

## II. Responsibility (RACI), by role
3. Which role is Accountable, Responsible, Consulted or Informed for process P? *(Changed: "who" becomes "which role", DSBP-DEC-0033. Every role in the reference is generic, so the word is left out.)*
4. Which processes have no Accountable role?
5. Which roles take part in process P?

## III. Systems and data products
6. Which system categories support process P, which off-the-shelf products are examples of each, and which processes depend on category S? *(Changed: 1.2 named one company's systems; DSBP-DEC-0034.)*
7. Which data products does process P produce or consume, and which data products have no owning process?
8. Which processes have no produced or consumed information object?

## IV. Lanes, capabilities, value streams
9. Which processes sit in each lane, and which lanes are thin?
10. Which processes realize capability C or take part in value stream V?

## V. Framework alignment
11. Which processes reference APQC element E, and which APQC elements have no counterpart?
12. Where does the reference deliberately depart from APQC, and why (boundary notes)?

## VI. Shared meaning
13. What is a concept, as against a named measure or a report?
14. Which concepts may become a number, and which must never become one?
15. When two teams use the same word, how do we tell whether they mean the same thing?
16. What is the official name, what are the aliases, and what is explicitly out?
17. Which role owns the meaning of a concept, and which only stewards its data? *(Changed: "who" becomes "which role".)*
18. When a definition changes, what stays the same (the identity) and what gets a new version?
- *Done when:* "Customer" cannot be classified as a measure at all, and "3-2-1 crack spread" is a measure of market nature that never carries the typical-KPI role (DSBP-DEC-0038, 0039).

## VII. Party
19. What is a party, and how is it different from a customer account?
20. Which roles can the same party hold at the same time in one transaction (such as buyer, delivery party, invoicee, accounting customer, payer and payee)? *(Changed: the roles carry UBL 2.4's and the UN/EDIFACT party function codes' names; 1.2's sold-to is the buyer and its bill-to the invoicee. Locked 2026-11-29, DSBP-DEC-0059.)*
21. Are those roles permanent types or dated holds? Is ship-to a role or a location?
22. What is a loading-authorized party (a party allowed to load product at a terminal), and how is that different from the authorization that lets it load? *(Changed: a gloss says what the party is, and 1.2's "Authorization object" is called the authorization that lets it load. Locked 2026-11-29, DSBP-DEC-0060.)*
23. Where does credit sit: on the party, the account or the payer?
24. Can the same organization be a customer in one deal and a supplier or exchange counterparty in another, without a second "Customer" class?
25. Which concept should a customer-grained measure bind to (party, account, sold-to, payer or site), and why not the bare word "customer"?
26. Which questions about "who is the customer on this order?" must resolve to one role?
- *Done when:* five invented multi-role organizations can be described both ways, party to roles and role to party. *(Changed: 1.2 also described two real companies; real organizations are out of scope, policy 2.)*

## VIII. Measures
27. What is a named measure, as a concept, before anyone computes it?
28. Which population is in the measure, and which is out, in business words?
29. What is the grain of the measure?
30. Is a monthly average a second measure, or a way of asking for the same one?
31. When are two published series the same measure, and when two different ones?
32. What is the 3-2-1 crack spread not (a realized refinery margin, a capture rate, a segment result)?
33. Which process, decision or capability does a measure inform?
34. Which domain concepts does it quantify, without putting the formula's values in the ontology?
35. How does a measure catalogue row point at a measure, and what must exist before that pointer is filled?
36. If an assistant asks for "the crack", which measure is meant, and which nearby series are related but not it?

## IX. Process placement
37. Which process or capability does a concept or measure sit on?
38. Is that placement a certification, or only context?
39. What is affected upstream or downstream if a meaning changes? *(Partial, DSBP-DEC-0427: `q39b-meaning-dependents` returns definition and use links, and `q39-downstream` returns no rows on the packages because they record no qualifying process dependency.)*

## X. Publication and agents
40. Where is the official wording published for people, and what is only a copy?
41. What may a graph agent answer without reading a table or inventing a formula? *(Moved to the company layer, DSBP-DEC-0061.)*
42. What must that agent refuse to do? *(Moved to the company layer, DSBP-DEC-0061.)*
43. How does an analytics platform's assistant get the same definition without becoming a second ontology? *(Changed: 1.2 named one product.)* *(Moved to the company layer, DSBP-DEC-0061.)*
44. If two sources disagree, which definition is authoritative, and how is that marked?

## XI. Technical graph
45. Where does this number come from?
46. Can I trust it today (last refresh, checks passed)?
47. What is affected if this table or system changes?
48. Is it built as designed?
49. Which role answers for it?
50. Which agent or report answers for this measure? *(Moved to the company layer, DSBP-DEC-0061.)*

## XII. Logical models
51. Which logical entities hold data about a party concept?
52. Which source system category does each entity come from, and which entities does each feed?
53. Which attributes identify a customer in each system (primary and alternate keys)?
54. Which attributes stand for a business term, and which stand for none?
55. Which data product or platform table implements each entity, and which entities have none?

*(Changed: 1.2 named one modelling tool's export; the questions are asked of any exported logical model.)*

## XIII. Industry reference (new)
56. What is the one nature of measure M (observation, operational, financial, market, forecast, risk or data quality), what roles does it play (input, analysis, decision support, benchmark, typical KPI), and which public source anchors its nature? (DSBP-DEC-0039)
57. Which typical measures evaluate each process area, and which areas have none?
58. For a measure with the typical-KPI role, which components does the reference name (by component role, such as numerator and denominator), with which unit, grain and direction, and which items are left to the company layer (governed-KPI status, target, thresholds, owner, formula version, authoritative system)? (DSBP-DEC-0039)
59. Which inputs is data product D built from, and which lifecycle status and domain does it carry, as a public data-product standard (DPROD or the Open Data Product Standard) defines them? *(Changed: the two standards read both name a product's inputs, lifecycle status and domain, and neither classifies products by kind. Locked 2026-11-29, DSBP-DEC-0056.)*
60. Which roles exist, which occupational standard or companies support each, and which processes have no RACI yet?
61. For a company title, which role does it map to? *(Answered by a company specialization, which the reference must make possible.)*
62. Which concepts rest on a standard, which on 3 or more independent companies, and which on fewer?
63. Which reference terms name a company, a brand, an internal system or a company role title? *(Must return none.)*
64. Which 1.2 IRI became which DS_Business_Process IRI, with which status (retained, relabeled, modified, deprecated or excluded)?
65. Which processes map to an external ontology term (IOF, APQC), and with which match?
66. Which areas in the coverage table are complete, which are thin, and on what evidence? The replay uses the versioned coverage register and active Level 1 areas in Core.
67. What must a market observation carry, and which standard or price-reporting agency methodology names each field? *(Evidence: the commodity and its specification, the location or delivery basis, the marker a differential is assessed against, the date and time the price is assessed for, the delivery period, the unit and currency, and the source with its methodology version are each named by the IOSCO PRA Principles or by three price-reporting agencies' methodologies (DSBP-DEC-0057). 1.2's status field is named by one of the three, as a corrected price, so it is left to the company layer. Locked 2026-11-29, DSBP-DEC-0057.)*
68. Which information objects does each process produce or consume, and which standard or company names each?
69. Which off-the-shelf products are examples of system category S, and which public page supports each?
70. Which risk categories does each Supply & Trading process manage, and which standard or company disclosures name each category? *(Evidence: four U.S. refiners' 2025 annual reports (DSBP-DEC-0058) name commodity price, margin (crack), basis (crude differentials), volume (product demand), logistics, counterparty credit, liquidity, operational, regulatory, compliance-credit price, interest rate and foreign currency risk, each at 3 or more of the four. Quality risk is named by one, so it is left to the company layer. Some of these risks are managed company-wide, so a category may have no Supply & Trading process. Locked 2026-11-29, DSBP-DEC-0058.)*

## Additional deployment regressions

- Q71. Which data objects replace earlier objects, and do any of the replacement links form a cycle?
- Q72. Which job or pipeline plan is designated to write each object?
- Q73. Which operator recorded a fuel transaction, and which consignment, quantities, declaration and certificate does that transaction reference?
- Q74. For the given assessment, publisher and price kind, which issue was available at the cutoff? (DSBP-DEC-0170)
- Q75a. Which recorded appointment and approvals cover the submitter's stated action and capacity? (DSBP-DEC-0173 and DSBP-DEC-0175)
- Q75b. Which acceptance, custody, measurement and document roles does the deployment record? (DSBP-DEC-0173 and DSBP-DEC-0175)

## Additional reference regressions

- Q76. Which production process makes fuel ethanol, where does it sit, and which process does the renewable fuel blending measure evaluate? (DSBP-DEC-0211)
- Q77. Which measures quantify fuel ethanol production, and at what units, reporting grains and additivity? (DSBP-DEC-0212)
- Q78. Where does physical plant dispatch sit in the Core, and which separate process produces fuel ethanol? (DSBP-DEC-0213 amended by DSBP-DEC-0216)
- Q79. Which measure counts fuel ethanol shipped from the plant, which process does it measure, and what are its unit, reporting grain, population and additivity? (DSBP-DEC-0214 amended by DSBP-DEC-0216)
- Q80. Which crude and refined-product price definitions and fractional barrel quantities does a published crack spread recipe use, and what is its published name? (DSBP-DEC-0234)
- Q81. Which constituent crack spread series and normalized weights apply to a composite on the requested dates? (DSBP-DEC-0235)
- Q82. Which pricing reference, delivery location and delivery terms does each Argus physical crude differential use? (DSBP-DEC-0247)
- Q83. Which product, grade, delivery terms and price basis identify each Chicago biofuel price, and what code does the publisher give it? (DSBP-DEC-0249, DSBP-DEC-0256)
- Q84. Which settlement definitions does the NYMEX soybean oil and ULSD financial spread use, and how does the exchange calculate its floating price? (DSBP-DEC-0250)
- Q85. Which publisher or regulator defines each credit price, and what product and timing distinguish the Enterprise NGL quotations? (DSBP-DEC-0251)
- Q86. Which processes within Petrochemicals make base chemicals and derivatives, and what does each include? (DSBP-DEC-0258)
- Q87. What does Business Process Excellence cover, and which processes govern design and coordinate improvement? (DSBP-DEC-0263 and DSBP-DEC-0264)
- Q88. What does Lubricants & Specialties cover, and where do its manufacturing, licensing, distribution and purchasing responsibilities hand off? (DSBP-DEC-0265 and DSBP-DEC-0271)
- Q89. Which processes set enterprise risk criteria, assess exposure, coordinate site risks and manage specialist risks? (DSBP-DEC-0267, DSBP-DEC-0270 and DSBP-DEC-0273)
- Q89c. How do enterprise assessment, trading market risk and independent assurance divide responsibility? (DSBP-DEC-0372)
- Q90. Which active processes sit directly under Legal & External Affairs? (DSBP-DEC-0290)
- Q91. Which active processes sit directly under Procurement & Supply Chain (Goods and Services)? (DSBP-DEC-0291)
- Q92. What do the two root groups cover, and how many active children does each have? (DSBP-DEC-0293)
- Q93. Which active processes sit directly under Strategy & Business Development? (DSBP-DEC-0294)
- Q93b. Which scopes distinguish strategic planning, opportunity evaluation, annual budgeting and regional planning? (DSBP-DEC-0294)
- Q94. Which active processes sit directly under Finance? (DSBP-DEC-0295)
- Q94b. Which scopes distinguish order confirmation, receiving, supplier invoices and hydrocarbon procurement? (DSBP-DEC-0012, DSBP-DEC-0291 and DSBP-DEC-0295)
- Q95. Which active processes sit directly under Information Technology? (DSBP-DEC-0296)
- Q96. Which activities does Human Resources cover, and which processes sit directly below it? (DSBP-DEC-0297)
- Q96b. Which workforce reporting population and filing boundary does Core record? (DSBP-DEC-0385)
- Q97. What does refinery production planning and scheduling cover, and which processes sit directly below it? (DSBP-DEC-0299)
- Q98. Where does Trade Electric Power sit and what does it cover? (DSBP-DEC-0300)
- Q99. Where does Fractionate Natural Gas Liquids sit and what does it cover? (DSBP-DEC-0301)
- Q100. Which processes cover approved public recovery updates, immediate required spill notices and written regulatory follow-up? (DSBP-DEC-0302)
- Q101. Which process sets technology direction and assesses solution alignment, and who handles delivery and exceptions? (DSBP-DEC-0303)
- Q102. What does Market Sensing pass to innovation needs identification and planning, and when does a signal become a governed finding? (DSBP-DEC-0304)
- Q103. What work falls under New Product & Service Development, and who retains qualification and lifecycle authority? (DSBP-DEC-0305)
- Q104. What directs internal marketing materials, and who authorizes their release? (DSBP-DEC-0306)
- Q107a. Which parties are the recorded Transferor and Transferee for a documented transfer? (DSBP-DEC-0317)
- Q107b. Which recorded title, custody and facility facts support the document requirements in the biointermediate example? (DSBP-DEC-0317)
- Q108. Which Core process exchanges evidence on covered renewable fuel transfers, and which distinct processes handle pathway evidence and credit recording?
- Q109. Does refinery throughput include gross atmospheric distillation input as a component through either recorded link? (DSBP-DEC-0335)
- Q118. Which identifier records, types and issuers does one organization carry? (DSBP-DEC-0383)
- Q119. Can two value-stream processes describe distinct uses of the same measure? (DSBP-DEC-0384)
- Q115b. How does the Process classification apply to continuous or event-driven work with no known schedule, and to work that also includes weekly planning? (DSBP-DEC-0386)
- Q120. Where does Gather Crude Oil sit, and how do pipeline and truck services distinguish onward carriage from initial collection? (DSBP-DEC-0387)
- Q121. Where does onsite refinery material movement sit, and which responsibilities stay with Unit Operations? (DSBP-DEC-0390)

- Q122. Where does refinery utility operation sit, and who operates the unit after utility service returns? (DSBP-DEC-0391)

- Q123. Which scopes cover wastewater treatment and distinguish it from utility operation? (DSBP-DEC-0392)

- Q124. Which process scopes cover flare emissions, refinery response, and regulatory filing? (DSBP-DEC-0393)

- Q125. Where do technical qualification and authorization of an engine-oil formulation change sit? (DSBP-DEC-0395)

- Q126. Where does petrochemical feedstock sourcing sit, and which scopes cover sale and dispatch? (DSBP-DEC-0397)
- Q127. Where does Information Technology refer enterprise data policy, and what stays with data owners and IT? (DSBP-DEC-0398)
- Q128. Which process coordinates external research, and what authority remains outside that scope? (DSBP-DEC-0402)
- Q129. Where do the collaboration scopes refer agreement work? (DSBP-DEC-0403)
