# Batch B8 evidence: what was read for the planning cycle's stages

This batch cites no source. Each stage proposed in `stages.csv` waits, because no source read so far meets the evidence rule (DSBP-DEC-0002) for its wording: a standard or a public body behind each term, or three or more independent companies, a company and its subsidiary counting as one. APQC is a crosswalk only and is not counted (DSBP-DEC-0005). Below is each work read on 2026-11-30, with its address and version, and what it shows. Quotes are word for word from the page as read through a fetch tool that returns passages of at most 125 characters and only the first part of a long page (for a 10-K, Item 1 and the start of Item 1A); a fragment that is not a whole sentence is marked with an ellipsis. A later batch that cites one of them checks each quote on the page first, as part 5 of batch B7 did.

## Annual reports on Form 10-K for 2025 (already in the core)

The EDGAR full-text search for 10-Ks filed from 2026-01-15 to 2026-04-30 found no filing with "planning and scheduling" and refinery but two outside the industry, and seven with "crude slate" and "optimize": Delek US, PBF Energy (and its subsidiary PBF Holding, the same company), CVR Energy, HF Sinclair and Plains (both its filers). The passages read in Item 1:

- **Marathon Petroleum** (`mpc-10k`, accession 0001510295-26-000009): "... to optimize operations, produce higher margin products and efficiently utilize our processing capacity." This is the passage B5 cited for Planning, Scheduling & Optimization.
- **Delek US** (`dk-10k`, accession 0001628280-26-012664): "This provides us with the opportunity to optimize the supply cost to the refineries while also maximizing the value" "of the volumes purchased directly from oil producers."; and on one refinery's crude, "which we optimize based on price differentials." Both are crude supply and its price, which Crude/Feed Supply Chain Management holds (DSBP-DEC-0068), not the plan of what the refineries run.
- **PBF Energy** (`pbf-10k`, accession 0001534504-26-000010): its offices perform "planning and strategy" among other functions. That names planning as a function, not its work.

PBF's "crude slate" passage, in Item 1A, is about one refinery's crude and its yield. CVR Energy's and HF Sinclair's were not read in this batch, and Delek's lies beyond what the tool read. Together the passages read support no term of the "develop the plan" stage at three companies.

## Public bodies and standards

- **U.S. Energy Information Administration, *Refinery Outages: Description and Potential Impact on Petroleum Product Prices*** (SR/OOG/2007-01, already in the core, https://www.eia.gov/analysis/requests/2007/SROOG200701.pdf). Its planning passages are about turnarounds ("For turnarounds, a refinery will have a shutdown organization that plans for the event 1-to-2 years in advance"), which batch B7's turnaround processes hold. Its one comparison with a baseline is the agency's own analysis: "Actual unit inputs were then compared to the full-operation seasonal capabilities to estimate unit volumes lost." Neither names a refiner's planning cycle or its review against plan.
- ***White Paper on the Development of the Liquid Fuels Market Module (LFMM)***, Jacobs Consultancy Inc. for the EIA, September 2009 (already in the core, https://www.eia.gov/outlooks/documentation/workshops/pdf/VDiVita%20LFMM%20White%20Paper.pdf). It describes refinery planning models: "At the refinery level, the base case is typically the existing LP planning model."; "Many refiners will run a 12-period model, representing each month of the year."; "In the end, the LP (and the refinery) typically maximizes on the gross margin." It is a consultancy's paper, not the agency's own description, so it counts as neither a public body nor three companies. It also describes the planning tool, which is what leaves the reference here, more than the work.
- **IEC 62264-3:2016, Enterprise-control system integration, Part 3: Activity models of manufacturing operations management**, edition 2.0, 2016-12, public preview (https://assets.vde-verlag.de/iec-normen/preview-pdf/info_iec62264-3%7Bed2.0%7Db.pdf). Its scope: "The modelled activities operate between business planning and logistics functions, defined as the Level 4 functions" "and the process control functions, defined as the Level 2 functions of IEC 62264-1." The preview shows the activities of scheduling, dispatching, execution, tracking and performance analysis only as clause headings ("6.7 Production dispatching", "6.11 Production performance analysis"), not their text, so no term rests on it yet. The full standard is sold.
- **IEC 62264-1:2013, Part 1: Models and terminology**, edition 2.0, 2013-05, public preview (https://assets.vde-verlag.de/iec-normen/preview-pdf/info_iec62264-1%7Bed2.0%7Db.pdf). The preview stops before the text of "5.2.3 Level 4 activities", which would describe business planning and logistics.
- **ISA-95** (ANSI/ISA-95.00.01-2025 and later parts), ISA's page (https://www.isa.org/standards-and-publications/isa-standards/isa-95-standard). The page carries ISA's notice that its content may not be entered into AI tools, so it was not used, and no quote is taken from it. (Note of 2026-11-30: the notice was reported by the fetch tool, not seen on the page. Read in a browser for part 2, the page carried no such terms; ISA's terms-of-use address returned 404, so its terms could not be checked directly. Part 2 records the page's one passage below.)

## Reference ontologies

- **IOF Production Planning Reference Ontology**, release 202603 (https://spec.industrialontologies.org/ontology/202603/productionplanning/ProductionPlanning/), read from the publisher's file `productionplanning/ProductionPlanning.rdf` at https://github.com/iofoundry/ontology. It defines information objects, not stages of a planning process: a production plan is a "plan specification that contains a set of production orders and prescribes how they are to be fulfilled", and a process plan a "plan specification that prescribes a product production process and includes specifications for its operations or process steps". The release abstract includes discrete, process, batch and biomanufacturing. That scope does not make the plan specification equivalent to the planning work. A production plan may later map, with `skos:closeMatch`, to the plan the "develop the plan" stage issues; it does not source the stage.

## Planning works the core already cites

The nearest public works on the planning cycle are already in the core, on processes that stay: academic papers on refinery planning and scheduling (Carnegie Mellon University's paper on integrated refinery planning, SNF Report No. 29/08, the Brazilian Journal of Chemical Engineering's paper, and two papers on downstream distribution planning, published by Springer and Elsevier) on Refinery Optimization, Product Scheduling, Capture Monthly Operating Plan and Perform Scenario Analysis, and the Association for Supply Chain Management's CSCP exam content manual on Produce Demand Forecast. Under the evidence rule an academic paper and a professional body's learning material are neither a standard or public body nor a company's description of its own work, so they do not source a new or changed definition of a stage. They stay where earlier batches put them, as the consultancy's LFMM white paper stays on the nine staying processes that cite it: a source already in the core is cited as it is and never changed (DSBP-DEC-0062), and a definition that no batch changes keeps the sources 1.2 gave it. Rejecting them for the stages applies the rule to new wording only; it is not a second standard.

## What would source the stages

- Three or more refiners, from their public material, naming a recurring plan of what each refinery runs and makes, its schedule, and a review of results against it; the parts of the 2025 10-Ks that the tool did not read (Item 7 and the notes) are the next place to look, read in full as the quote check of 2026-11-30 read them.
- The text of IEC 62264-1 clause 5.2.3 and IEC 62264-3 clause 6, which name business planning, scheduling, tracking and performance analysis as activities of a standard.
- A lead not yet checked: the survey register does not cover the Association for Supply Chain Management's supply-chain operations reference model or its sales and operations planning practice, which name the stages of a plan as a framework does; whether either counts as a standard under the rule is to be settled when it is read.

## Part 2 (DSBP-DEC-0070): the 10-Ks read in full by keyword, and the standards' previews

Part 2 adds no row; every stage still waits (`stages.csv` says why for each). The passages below were read on 2026-11-30 from the primary 10-K documents saved from sec.gov, each converted to text and searched for plan, budget, forecast, schedule, optimize, inventory, actual, variance, monitor and demand, with each hit read in its paragraph; the quotes were checked by script against the saved text. Items 1, 7 and 7A were not read line by line, so a passage that uses none of those words could be missed. The section is the nearest Item heading before the quote. All eight are annual reports on Form 10-K for the fiscal year ended December 31, 2025, and all eight are already sources of the core, under the keys of B5's or B7's `sources.csv`; a source already in the core keeps the access date its first batch gave it. The ISA and IEC items are preview text or contents headings only: the previews of ANSI/ISA-95.00.03-2013 and SS IEC 62264-3:2019 (identical to IEC 62264-3:2016) stop before the clause text of Part 3, clause 6, and the IEC 62264-1 preview could not be opened.

The research file these passages come from opens by saying two of the five stages have enough evidence; this batch finds none has. The research file counted companies per phrase; the boundary rule and the parent test (DSBP-DEC-0065) were applied afterwards, here, and they decide the call.

| Company | Key | Accession | Primary document |
|---|---|---|---|
| Marathon Petroleum | `mpc-10k` | 0001510295-26-000009 | https://www.sec.gov/Archives/edgar/data/1510295/000151029526000009/mpc-20251231.htm |
| Valero | `vlo-10k` | 0001628280-26-011499 | https://www.sec.gov/Archives/edgar/data/1035002/000162828026011499/vlo-20251231.htm |
| Phillips 66 | `psx-10k` | 0001534701-26-000006 | https://www.sec.gov/Archives/edgar/data/1534701/000153470126000006/psx-20251231.htm |
| PBF Energy | `pbf-10k` | 0001534504-26-000010 | https://www.sec.gov/Archives/edgar/data/1534504/000153450426000010/pbf-20251231.htm |
| HF Sinclair | `dino-10k` | 0001915657-26-000016 | https://www.sec.gov/Archives/edgar/data/1915657/000191565726000016/dino-20251231.htm |
| Delek US | `dk-10k` | 0001628280-26-012664 | https://www.sec.gov/Archives/edgar/data/1694426/000162828026012664/dk-20251231.htm |
| CVR Energy | `cvi-10k` | 0001376139-26-000014 | https://www.sec.gov/Archives/edgar/data/1376139/000137613926000014/cvi-20251231.htm |
| Par Pacific | `parr-10k` | 0000821483-26-000005 | https://www.sec.gov/Archives/edgar/data/821483/000082148326000005/parr-20251231.htm |

### Forecast demand (DSBP-P-000003)

- `mpc-10k`, Item 7, critical accounting estimates: "Our estimates of future operating performance are based on our analysis of various supply and demand factors, which include, among other things, industry-wide capacity, our planned utilization rate, end-user demand, capital expenditures and economic conditions, as well as commodity prices. Such estimates are consistent with those used in our planning and capital investment reviews."
- `mpc-10k`, Item 7, critical accounting estimates: "Our estimates of future refinery, pipeline throughput and natural gas and natural gas liquid processing volumes are based on internal forecasts prepared by our Refining & Marketing and Midstream segments operations personnel."
- `vlo-10k`, Item 7, outlook: "While it is difficult to predict future worldwide economic activity and its resulting impact on product supply and demand, including the effects of tariffs thereon, we have noted several factors below that have impacted or may impact our results of operations during the first quarter of 2026."
- U.S. Energy Information Administration, "What petroleum products are made from crude oil?" (https://www.eia.gov/energyexplained/oil-and-petroleum-products/, no date shown): "The amount of individual products produced varies from month-to-month and year-to-year as refineries adjust production to meet market demand and to maximize profitability."

Only MPC ties demand analysis to its planning, inside an impairment estimate. No source names forecasting demand by product, market and period as the basis of the plan.

### Develop the plan (DSBP-P-000010)

- `cvi-10k`, Item 7A: "our refining business seeks to reduce the variability of commodity price exposure by engaging in hedging strategies and transactions that will serve to protect gross margin as forecasted in the annual operating plan."
- `mpc-10k`, Item 8, segment note: "The CODM uses adjusted EBITDA by segment results and considers forecast-to-actual variances on a periodic basis when making decisions about allocating capital and personnel as part of the annual business plan process and ongoing monitoring of performance."
- `vlo-10k`, Item 8, segment note: "Our CODM uses operating income (loss) by segment to allocate resources (including employees, property, and financial or capital resources) for each segment primarily during the annual budget process."
- `psx-10k`, Item 8, segment note: "The CODM uses segment income (loss) before income taxes to allocate resources to each segment predominantly in the annual budgeting and forecasting process."
- `dino-10k`, Item 8, segment note: "The CODM uses segment Income from operations to allocate resources to each segment predominantly in the annual budgeting and forecasting process."
- `dk-10k`, Item 7: "We manage our supply chain risk to ensure that we have the barrels to meet our crude slate consumption plan for each month through gathering supply contracts and throughput agreements on various strategic pipelines"
- `mpc-10k`, Item 1: "The transportation links that connect our refineries allow the movement of intermediate products between refineries to optimize operations, produce higher margin products and efficiently utilize our processing capacity."
- `mpc-10k`, Item 7: "Our goal is to improve value chain optimization with a more integrated and advanced approach to decision making so that each individual asset generates free cash flow back to the business and contributes to shareholder returns."
- `psx-10k`, Item 7, contractual obligations: "The commodities are used to supply our refineries and fractionators and optimize our supply chain."
- `dk-10k`, Item 1, crude oil supply: "This provides us with the opportunity to optimize the supply cost to the refineries while also maximizing the value of the volumes purchased directly from oil producers."
- `parr-10k`, Item 1 (the passage runs across a page break; the page number is left out): "These various forms of transportation allow the movement of crude oil, various feedstocks, and a variety of refined products from our suppliers to our refineries, among our refineries, and from our refineries to our customers."
- `pbf-10k`, Item 7: "The financial impact of planned downtime, such as major turnaround maintenance, is managed through a planning process that considers such things as the margin environment, the availability of resources to perform the needed maintenance and feed logistics"
- ISA, "The ISA-95 Model" (https://www.isa.org/standards-and-publications/isa-standards/isa-95-standard, no date shown): "Level 4 describes all the activities related to running a business."
- IEC 62264-3, SS IEC 62264-3:2019 preview, contents heading only: "5.3 Hierarchy of planning and scheduling".

Six companies name an annual plan or budget, or a monthly plan, for a coming period: CVR Energy, MPC, Valero, Phillips 66 and HF Sinclair, and Delek US for its crude slate. Three use the word optimize of their operations or supply: MPC, Phillips 66 and Delek US (Par Pacific names the movement, not its optimization). They share the word, not the object: MPC's passage is about moving intermediates between refineries, Phillips 66's about purchase commitments for commodities, and Delek US's is the crude supply passage part 1 gave to Crude/Feed Supply Chain Management, so a later batch should not take the three as settled. PBF's planning process is for turnarounds.

### Schedule, and follow execution (DSBP-P-000087)

- ANSI/ISA-95.00.03-2013 (IEC 62264-3 Mod), public preview (https://www.isa.org/getmedia/506c4c83-c2d3-4807-83e7-682fd98c17f8/ISA-95-00-03-2013-preview.pdf), 3.1.2: "inventory operations management activities within Level 3 of a manufacturing facility which coordinate, direct, manage and track inventory and material movement within manufacturing operations"
- The same preview, 3.1.1: "finite capacity scheduling scheduling methodology where work is scheduled for a set of manufacturing resources, in such a way that no capacity scheduled exceeds the capacity available"
- IEC 62264-3, SS IEC 62264-3:2019 preview, contents headings only: "9.6 Detailed inventory scheduling", "9.7 Inventory dispatching", "9.10 Inventory tracking", "6.6 Detailed production scheduling", "6.10 Production tracking".
- `dino-10k`, Item 1A: "We hedge price risk on inventories above our target levels to minimize the impact these price fluctuations have on our earnings and cash flows."
- `cvi-10k`, Item 7: "higher revenue from sales of crude oil in the 2025 period as compared to the 2024 period due to selling crude to manage inventory during the 2025 Refinery Turnaround."

The preview's text says coordinating, directing, managing and tracking inventory and material movement inside one manufacturing facility; scheduling inventory appears only in a contents heading (9.6), and the preview's definition of finite capacity scheduling is about work on manufacturing resources. No 10-K read describes scheduling product movements.

### Review against plan (DSBP-P-000156)

- `mpc-10k`, Item 8, segment note: the "forecast-to-actual variances" passage quoted under the plan above.
- `vlo-10k`, Item 8, segment note: "On a monthly basis, our CODM considers budget-to-actual variances for operating income (loss) by segment when evaluating the operating performance of each segment."
- `psx-10k`, Item 8, segment note: "The CODM compares budget-to-actual segment income (loss) before income taxes on a monthly and quarterly basis and considers trend analyses, as well as other market factors when making decisions about allocating capital and personnel to the segments."
- `dk-10k`, notes, segment data: "The CODM considers budget to actual variances on a monthly basis when making decisions about the allocation of operating and capital resources to each segment."
- `cvi-10k`, Item 8, segment note: "Segment operating income (loss) is also used to analyze performance against the budget and the Company’s competitors."
- IEC 62264-3, SS IEC 62264-3:2019 preview, contents heading only: "6.11 Production performance analysis".

Five companies compare a past period's actual results with the plan or budget, three of them monthly (Valero, Phillips 66, Delek US). In every passage the results are a segment's financial results (operating income, segment income, adjusted EBITDA), reviewed by the chief operating decision maker (the CODM).

### Review distribution against plan (DSBP-P-000208)

- IEC 62264-3, SS IEC 62264-3:2019 preview, contents heading only: "9.11 Inventory performance analysis". No other source.
