# Rider T1: reproduced allocation workpaper

Filed forecast revenue-requirement allocation for twelve months ended August 31, 2027. Not actual plant additions, a project cost study, data-center-specific load, the incremental Rider T1 tariff, or a current bill calculation.

[Filed August 11, 2026 · physical PDF page 10](https://www.scc.virginia.gov/docketsearch/DOCS/8dy101%21.PDF#page=10). Captured 2026-12-09; SHA-256 `8faf0afa209321962e8296cb50937d59e16f5e47b0109cd3581620a721247209`.

| Customer class | Allocation factor | Allocated revenue ($) | Forecast sales (kWh) | Recovery factor ($/kWh) |
| --- | ---: | ---: | ---: | ---: |
| RES | 0.41937093 | 645400970 | 28769954343 | 0.02243316 |
| GS-1 | 0.04403339 | 67766237 | 3818077062 | 0.01774879 |
| GS-2 | 0.10656216 | 163996399 | 9990273023 | 0.01641561 |
| GS-3 | 0.12876498 | 198165958 | 13652001271 | 0.01451552 |
| GS-4 | 0.29837409 | 459189985 | 31026132861 | 0.01480010 |
| CHURCH | 0.00286251 | 4405323 | 203078569 | 0.02169270 |
| OD LIGHT | 0.00003195 | 49166 | 120459624 | 0.00040815 |

Printed totals: 1538974037 dollars; 87579976754 forecast kWh; allocation factor 1.00000000.

Class sums minus printed totals: allocation_factor: 0.00000001, allocated_revenue_usd: 1, forecast_kwh: -1.
Compatible with displayed rounding precision; printed differences retained, not corrected.

The parser checks seven ordered classes, the exact period and structural headings, every row calculation and the printed totals. Factor and rate tolerances follow eight displayed decimal places; integer sums allow rounding of seven rows plus a total. This reproduces internal arithmetic, not the accuracy of forecasts or the legal sufficiency of cost allocation. Customer classes are not data-center classifications. The workpaper recovery factors differ from the incremental tariff charges; do not use them to calculate a bill.

[Machine-readable values](data/rider_t1_allocation.json) · [Source context and refresh](rider-t1-followthrough.md) · [Large-load timeline](large-load.html)
