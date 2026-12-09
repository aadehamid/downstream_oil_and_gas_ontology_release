# Measure links for Performance Tracking and Analysis

DSBP-DEC-0381 reconnects three predecessor Measure Link records to the current KPI definitions. Performance Tracking and Analysis tracks refining margin and refining operating expense per barrel. It uses a comparable external crack spread to help explain variances. Each link states its use and evidence. The chosen period, denominator and comparison basis depend on the results being assessed.

Valero reports refining margin and adjusted operating expense per barrel of throughput and uses its operating statistics to evaluate comparable periods. Marathon reports refining operating costs and realized refining and marketing margin per barrel, and discusses higher crack spreads as a driver of period margin. PBF's Note 10 compares gross refining margin with the published regional crack spreads in its Market Indicators table. Note 11 includes specified corporate-owned logistics assets in refining operating expense. Treat differences in operating scope, margin adjustments and throughput as comparability conditions. [Valero, third quarter 2025, PDF pp. 13 and 25](https://www.valero.com/sites/default/files/valero-documents/2025-10/VLO%203Q25%20Earnings%20Release.pdf) · [Marathon, third quarter 2025, Refining & Marketing and Operating Statistics](https://www.prnewswire.com/news-releases/marathon-petroleum-corp-reports-third-quarter-2025-results-302603795.html) · [PBF, third quarter 2025, Market Indicators and Notes 10–11](https://www.prnewswire.com/news-releases/pbf-energy-announces-third-quarter-2025-results-and-declares-dividend-of-0-275-per-share-302599304.html)

Two market-price links still need evidence showing how the measure enters price calculation or validation. The old per-barrel turnaround measure remains excluded under DSBP-DEC-0110. Its dollar-valued successor requires a separate placement decision. Distribution cost per barrel remains in the company layer under the stand-in's decision pack 1, decision 4, recorded with DSBP-DEC-0109 and DSBP-DEC-0149.

The stand-in under DSBP-DEC-0104 supported restoring the three links after checking the process definitions, KPI successors and issuer excerpts. The candidate keeps Benchmarks restricted to external references. The LBNL guidance also describes internal baselines for comparison. [LBNL 50001 Ready Task 11](https://navigator.lbl.gov/guidance/task/11/download)

| Original checked | SHA-256 |
| --- | --- |
| Valero issuer release PDF | `d0d36f0aaf9af409246c9a9c42e4c7ce3a988c5a01eb0ef16635bc677455b2be` |
| Marathon issuer release on PR Newswire | `f423444a6e9ca6b633cc08ac47fe9bd4c05b3d5e83d392453d218a0a2d9e6d05` |
| PBF issuer release on PR Newswire | `9758c4931c52b32b91d71e5af6a9cd3c2358adb639547802a20b7550202ea437` |

[Q116](../../regression/queries/q116-value-stream-measure-links.rq) checks the three placements with KPI loaded. Q37b follows the selected measure definition to its associated benchmark series. The link leaves selection of a particular series to the deployment. Q39b reports all three measure dependencies as uses. Q38b reports three asserted measure links.

The [Commercial Hydrocarbon Lifecycle JSON](../../process-authority/value_stream_commercial_lifecycle.json) exports each measure ID, relationship and evidence note. The export test checks the generated file against this copy.

Each link requires one text note for its evidence. The reference notes carry an English language tag. The shape also accepts existing untagged strings and rejects a source URL used as the note.
