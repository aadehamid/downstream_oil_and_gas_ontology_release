# How value-stream processes use measures

DSBP-DEC-0384 records the evidence for the three Measure Relationship codes. Informs identifies an input to the process. Measures performance identifies a measure tracked as evidence of an operating or business result. Benchmarks identifies an external reference used for comparison. Choose the code from the documented use in that process.

A historical ConocoPhillips tariff uses published prices as inputs to a component valuation. The LBNL guide separates a performance indicator from its measured or calculated value for a period. Valero uses operating statistics to evaluate comparable periods. PBF compares its realized refining margin with external market indicators. The EPA guide explains why factors that affect energy consumption, such as economies of scale and climate, may require adjustments when comparing plants. [Quoted passages and locators](quotes.csv)

The stand-in approved the wording subject to correcting the description of the EPA guide. A prior internal period can be a baseline under the energy guidance. The local Benchmarks code requires an external reference.

[Q119](../../regression/queries/q119-value-stream-contextual-measure-use.rq) uses two synthetic processes. One uses the same named market measure as a calculation input that the other uses as an external reference. [Q116](../../regression/queries/q116-value-stream-measure-links.rq) still verifies the three reference placements approved in DSBP-DEC-0381. A real placement needs evidence of that process's use of the measure.
