# Phase 7: the rule on the training quarters

Written by `uv run python -m tone_signal.backtest`. Revenue comes from `data/financials/revenue.csv`. The held-out quarters (FY2022Q1 to FY2023Q4) are not loaded.

## Main score: year-over-year growth

- Median signal: -0.09735.
- Training quarters: 24 (FY2016Q1 to FY2021Q4).
- Median revenue growth: +9.06% (0.0905624073).
- The rule's record on these quarters: 10 of 24 (a coin would get at least that many 85% of the time).
- "Same as last quarter" record: 20 of 23.
- Close calls: 14 of 24.

The thresholds are the medians of these same quarters. They split each series half and half but were not tuned to get hits, so this describes the training years. It is not a test.

| Quarter | Signal | Revenue growth | Rule says | Actual | Hit | Close call | Same as last quarter says |
|---|---:|---:|---|---|---|---|---|
| FY2016Q1 | -0.0952 | -1.92% | above | not above | miss | yes | n/a |
| FY2016Q2 | -0.1353 | +3.32% | not above | not above | hit | yes | not above |
| FY2016Q3 | -0.1789 | +2.77% | not above | not above | hit | yes | not above |
| FY2016Q4 | +0.0553 | -2.59% | above | not above | miss |  | not above |
| FY2017Q1 | -0.1974 | +7.19% | not above | not above | hit | yes | not above |
| FY2017Q2 | -0.1618 | +8.84% | not above | not above | hit | yes | not above |
| FY2017Q3 | -0.1969 | +7.35% | not above | not above | hit | yes | not above |
| FY2017Q4 | -0.0676 | +18.50% | above | above | hit | yes | not above |
| FY2018Q1 | -0.0862 | +10.44% | above | above | hit | yes | above |
| FY2018Q2 | -0.1145 | +12.08% | not above | above | miss | yes | above |
| FY2018Q3 | -0.3148 | +21.80% | not above | above | miss |  | above |
| FY2018Q4 | -0.0995 | +16.04% | not above | above | miss | yes | above |
| FY2019Q1 | -0.1688 | +14.82% | not above | above | miss | yes | above |
| FY2019Q2 | -0.0690 | +9.28% | above | above | hit | yes | above |
| FY2019Q3 | +0.0316 | +6.45% | above | not above | miss | yes | above |
| FY2019Q4 | +0.1363 | +5.38% | above | not above | miss |  | not above |
| FY2020Q1 | +0.1121 | +5.87% | above | not above | miss |  | not above |
| FY2020Q2 | +0.1389 | +4.13% | above | not above | miss |  | not above |
| FY2020Q3 | -0.0068 | +4.43% | above | not above | miss | yes | not above |
| FY2020Q4 | +0.1429 | +13.61% | above | above | hit |  | not above |
| FY2021Q1 | -0.6877 | +22.92% | not above | above | miss |  | above |
| FY2021Q2 | -0.3685 | +74.68% | not above | above | miss |  | above |
| FY2021Q3 | -0.2683 | +84.70% | not above | above | miss |  | above |
| FY2021Q4 | +0.2624 | +116.56% | above | above | hit |  | above |

"Close call": the signal is within two standard errors of the threshold, so sampling noise alone could flip the prediction.

## Second score: two-year growth

The same signal and the same signal threshold, checked against growth over the same quarter two years earlier. The first training quarters are missing because revenue starts in FY2015.

- Training quarters: 20 (FY2017Q1 to FY2021Q4).
- Median two-year growth: +22.13% (0.2213155365).
- The rule's record on these quarters: 8 of 20 (a coin would get at least that many 87% of the time).
- "Same as last quarter" record: 16 of 19.
- Close calls: 11 of 20.

Neighbouring quarters share a year of revenue here, so "same as last quarter" looks stronger than it is.

| Quarter | Signal | Two-year growth | Rule says | Actual | Hit | Close call | Same as last quarter says |
|---|---:|---:|---|---|---|---|---|
| FY2017Q1 | -0.1974 | +5.13% | not above | not above | hit | yes | n/a |
| FY2017Q2 | -0.1618 | +12.44% | not above | not above | hit | yes | not above |
| FY2017Q3 | -0.1969 | +10.32% | not above | not above | hit | yes | not above |
| FY2017Q4 | -0.0676 | +15.44% | above | not above | miss | yes | not above |
| FY2018Q1 | -0.0862 | +18.37% | above | not above | miss | yes | not above |
| FY2018Q2 | -0.1145 | +21.98% | not above | not above | hit | yes | not above |
| FY2018Q3 | -0.3148 | +30.74% | not above | above | miss |  | not above |
| FY2018Q4 | -0.0995 | +37.50% | not above | above | miss | yes | above |
| FY2019Q1 | -0.1688 | +26.80% | not above | above | miss | yes | above |
| FY2019Q2 | -0.0690 | +22.48% | above | above | hit | yes | above |
| FY2019Q3 | +0.0316 | +29.65% | above | above | hit | yes | above |
| FY2019Q4 | +0.1363 | +22.28% | above | above | hit |  | above |
| FY2020Q1 | +0.1121 | +21.56% | above | not above | miss |  | above |
| FY2020Q2 | +0.1389 | +13.79% | above | not above | miss |  | not above |
| FY2020Q3 | -0.0068 | +11.17% | above | not above | miss | yes | not above |
| FY2020Q4 | +0.1429 | +19.72% | above | not above | miss |  | not above |
| FY2021Q1 | -0.6877 | +30.14% | not above | above | miss |  | not above |
| FY2021Q2 | -0.3685 | +81.89% | not above | above | miss |  | above |
| FY2021Q3 | -0.2683 | +92.89% | not above | above | miss |  | above |
| FY2021Q4 | +0.2624 | +146.02% | above | above | hit |  | above |
