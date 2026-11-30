# Standards register

The editions WallScope's engines are written against or will be benchmarked against. Sources: the API 2025 Publications Catalog (March 2025), and API's API 653 certification publications effectivity sheet for the March 2027 exams (checked 29 November 2026). The catalog predates several updates listed below. Confirm the current edition with the publisher before benchmarking.

An engine is validated only against the edition named in its benchmark record. A formula that matches an older edition is not evidence for a newer one.

## Current editions

| Standard | Current edition (29 Nov 2026) | Used by | Status in WallScope |
| --- | --- | --- | --- |
| API Std 653, Tank Inspection, Repair, Alteration, and Reconstruction | 5th Ed., Nov 2014, with Addenda 1 (Apr 2018), 2 (May 2020), 3 (Nov 2023), 4 (Jul 2025) and Errata 1 (Mar 2020), 2 (Feb 2025). The 2025 catalog lists only Addenda 1–3 and Errata 1. | Tank shell | Product-load t_min, intervals and governing summary implemented. Stress factors match Table 4.1 as copied in the supplied template, except that the 550 MPa tensile cap gives S about 0.3% low at T = 80,000 lbf/in². Courses 1–2 match the McGuire AFB Tank 2109 published inspection. The equation, product factors, 80,000 lbf/in² cap, 0.1 in minimum, 200 ft limit and inspection intervals match the 3rd Ed. (2003) text published by Public.Resource.Org. The 5th edition's SI table and changes in the addenda are not yet checked against its text. |
| API Std 650, Welded Tanks for Oil Storage | 14th Ed., Aug 2025. The 2025 catalog lists the 13th Ed. (Mar 2020). | Tank shell (construction basis, joint efficiency, materials) | Inputs only. |
| API RP 575, Inspection Practices for Atmospheric and Low-Pressure Storage Tanks | 5th Ed., Sep 2024, with Addenda 1 (Jul 2025) and 2 (Jun 2026) | Tank shell (inspection practice) | Reference only. |
| API 579-1/ASME FFS-1, Fitness-For-Service | 2021 edition (Dec 2021), listed in the catalog as the 4th Ed. | Corrosion (Part 5), pitting (Part 6), HIC (Part 7), out-of-roundness and bulges (Part 8), crack-like flaws (Part 9), creep (Part 10), fire (Part 11), dents and gouges (Part 12), brittle fracture (Part 3), fatigue (Part 14) | See [current assessment coverage](COVERAGE.md) for the implemented routes. Parts 5 and 6 use the 2021 supplemental-load factors, 1.0 for weight and 1.5 for weight plus thermal. |
| API 579-2/ASME PTB-14-2023, Fitness-For-Service Example Problems Manual | 2nd Ed., May 2024 (supersedes API 579-2 1st Ed./ASME FFS-2). Illustrates the 2021 edition of API 579-1. | Independent worked cases for every API 579 engine | Part 5 checked against Examples 5.3, 5.4 and 5.6. Part 6 checks include localized and two-surface cases from Examples 6.4 and 6.6. See the [verification summary](README.md#verification). |
| API RP 571, Damage Mechanisms Affecting Fixed Equipment in the Refining Industry | 3rd Ed., Mar 2020 | Creep, HIC, fire damage (damage-mechanism background) | Reference only. |
| API RP 1183, Assessment and Management of Pipeline Dents | 1st Ed., Nov 2020, with Errata 1 (Jan 2021) and Addendum 1 (May 2024) | Dents and gouges | Supported dent fatigue routes and their benchmarks are listed in the [README](README.md). |
| API RP 1176, Assessment and Management of Cracking in Pipelines | 1st Ed., Jul 2016, reaffirmed Mar 2024, with Errata 1 (Feb 2021) | Crack-like flaws and HIC in pipelines | Not implemented. |
| API Std 1163, In-Line Inspection Systems Qualification | 3rd Ed., Sep 2021 | ILI batch (basis for depth and length sizing tolerances) | The uncertainty inputs are user-supplied. Not tied to a tool specification. |
| API RP 1160, Managing System Integrity for Hazardous Liquid Pipelines | 3rd Ed., Feb 2019, reaffirmed Mar 2024 | ILI batch (integrity-management context) | Reference only. |
| API RP 1111, Offshore Hydrocarbon Pipelines (Limit State Design) | 5th Ed., Sep 2015, reaffirmed Jan 2021 | Pipeline free span (design basis) | Reference for the pipeline workflow. See the [README](README.md) for the implemented span calculations. |

Editions after March 2025 come from the API 653 effectivity sheet. Its editions for API 653, API 650 and RP 575 are newer than the catalog's. Editions for standards not on that sheet come from the catalog alone and have not been rechecked, except API 579-1, which is still the 2021 edition.

## Not covered by the API catalog

These are published by other bodies. Obtain and record their editions before benchmarking.

| Standard | Used by |
| --- | --- |
| ASME B31G, Manual for Determining the Remaining Strength of Corroded Pipelines | Corrosion · ASME B31G. Level 1 checked against B31G-2023 Appendix A Examples 1–3, and against seven Kiefner burst tests ([fixtures/b31g](fixtures/b31g/README.md)). Record whether the project holds a licensed copy. |
| BS 7910, Guide to methods for assessing the acceptability of flaws in metallic structures | Crack-like fracture, fatigue (optional alternative route) |
| DNV-RP-F105, Free Spanning Pipelines | Pipeline free span (vortex-induced vibration and fatigue) |

## Supplied workbook

The supplied API 650–653 template cites **API 653, 4th edition** (2009) in its t_min sheets. That edition was superseded in November 2014 and has since been amended four times. Its results should be re-based on the current edition. See [reviews/supplied-workbook-4241TK1070.md](reviews/supplied-workbook-4241TK1070.md).
