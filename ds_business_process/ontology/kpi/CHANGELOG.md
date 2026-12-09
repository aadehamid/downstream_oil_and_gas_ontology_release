# Change log: kpi module

Predecessor: the kpi module of KPI Store 1.2, release 1.3.0 (`business_architecture/ontology/releases/kpi/1.3.0/`); `ds_business_process/migration/kpi-term-map.csv` pairs each of its terms with its successor or the reason it left.

## 1.0.0 (candidate, not released)

- The candidate has 172 measure definitions. Each has one nature, one or more roles and a reason for each. Fourteen have the typical-KPI role.
- Each measure is a measure of one process of the core; 0 measures have 0 links that await re-pointing (decision pack 4, K-1).
- 1.2's measure kinds, planning personas, KPI-candidate flag and company measure codes leave the module.
- The population profile records published inclusions and exclusions (DSBP-DEC-0151).
- The catalogue reserves the draft contract commitment ID (DSBP-DEC-0203). The broad unrelated-seller purchase volume keeps its draft ID and stays outside the active catalogue pending exact-scope evidence (DSBP-DEC-0207).
- The catalogue adds reported direct nonaffiliated foreign crude acquisitions for U.S. import (DSBP-DEC-0208).
- The catalogue adds reported fuel ethanol production volume and operable production capacity (DSBP-DEC-0212).
- The catalogue adds reported fuel ethanol plant shipment volume (DSBP-DEC-0214).
- The shipments measure counts gross plant departures within the EIA reporting population (DSBP-DEC-0216).
- Tier 1 and Tier 2 process safety event rates use the API work-hours measure, which excludes major-construction hours at the facility (DSBP-DEC-0313).
- The catalogue reactivates the held Water discharged measure and adds effluent pollutant concentration and mass discharged (DSBP-DEC-0347 to 0349).

## Waiting links (DSBP-DEC-0131)

86 approved links point at their intended processes. 4 stay at the nearest existing process, which the owner chose, and say so in a note. 0 still wait for a process the core does not hold yet.

## KPI record ranges (DSBP-DEC-0184)

Declare the range class of each classification, component, public formula and population link. Structural validation still accepts linked records without asserted types.

## Measure grain (DSBP-DEC-0188)

Record the refinery fenceline benzene calculation grain. The shapes allow one nonblank string when a measure states a grain.

## EIA-819 reporting grain (DSBP-DEC-0212, DSBP-DEC-0214)

Record the EIA-819 plant snapshot and product-line monthly reporting grains.
