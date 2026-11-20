# Phase 7: the held-out test

Written by `uv run python -m tone_signal.backtest --holdout`.

- Pre-registration (`phase7-prereg`): 547dd26 2026-11-20T22:06:23+08:00. Held-out revenue first committed: 3865b2d 2026-11-20T22:10:00+08:00.
- Thresholds as written in rules.md: signal -0.09735, growth +9.06% (0.0905624073), two-year growth +22.13% (0.2213155365).

**Verdict (main score only, the pre-registered test): does not pass the 5% line.**
The second score never changes the verdict, whatever its result.

## Main score: year-over-year growth (the pre-registered test)

- **The rule: 3 of 8.**
- Held-out quarters with growth above +9.06%: 1 of 8. The rule said "above" for 6.
- With no information, a rule with this split would score 2.5 of 8 on average.
- Chance of at least 3 hits if the results were dealt to the quarters at random: 75.0%. Not below the 5% line.
- Chance of at least 3 hits by coin flips: 85.5%.
- Comparisons: "same as last quarter" 7 of 8; always "above" 1 of 8; always "not above" 7 of 8.
- Close calls: 5 of 8.

| Quarter | Signal | Revenue growth | Rule says | Actual | Hit | Close call | Same as last quarter says |
|---|---:|---:|---|---|---|---|---|
| FY2022Q1 | +0.3067 | +65.69% | above | above | hit |  | above |
| FY2022Q2 | -0.0410 | +3.91% | above | not above | miss | yes | above |
| FY2022Q3 | -0.0478 | -2.07% | above | not above | miss | yes | not above |
| FY2022Q4 | -0.0401 | -19.92% | above | not above | miss | yes | not above |
| FY2023Q1 | -0.2640 | -11.60% | not above | not above | hit |  | not above |
| FY2023Q2 | -0.3477 | -12.04% | not above | not above | hit |  | not above |
| FY2023Q3 | +0.0503 | -22.22% | above | not above | miss | yes | not above |
| FY2023Q4 | +0.0347 | -21.94% | above | not above | miss | yes | not above |

"Close call": the signal is within two standard errors of the threshold, so sampling noise alone could flip the prediction.

## Second score: two-year growth (reported beside the main test, not instead of it)

The same eight predictions, checked against growth over the same quarter two years earlier. FY2022 quarters are compared with the FY2020 figures in data/financials/revenue.csv (10-K quarterly tables). FY2023 quarters are compared with the FY2021 figures printed as the year-earlier column of the FY2022 filings. This score never counts as a pass.

- **The same predictions: 5 of 8.**
- Held-out quarters with two-year growth above +22.13%: 5 of 8. The rule said "above" for 6.
- With no information, a rule with this split would score 4.5 of 8 on average.
- Chance of at least 5 hits if the results were dealt to the quarters at random: 64.3%. Not below the 5% line.
- Chance of at least 5 hits by coin flips: 36.3%.
- Comparisons: "same as last quarter" 7 of 8; always "above" 5 of 8; always "not above" 3 of 8.
- Close calls: 5 of 8.

| Quarter | Signal | Two-year growth | Rule says | Actual | Hit | Close call | Same as last quarter says |
|---|---:|---:|---|---|---|---|---|
| FY2022Q1 | +0.3067 | +103.66% | above | above | hit |  | above |
| FY2022Q2 | -0.0410 | +81.50% | above | above | hit | yes | above |
| FY2022Q3 | -0.0478 | +80.88% | above | above | hit | yes | above |
| FY2022Q4 | -0.0401 | +73.42% | above | above | hit | yes | above |
| FY2023Q1 | -0.2640 | +46.47% | not above | above | miss |  | above |
| FY2023Q2 | -0.3477 | -8.61% | not above | not above | hit |  | above |
| FY2023Q3 | +0.0503 | -23.83% | above | not above | miss | yes | not above |
| FY2023Q4 | +0.0347 | -37.49% | above | not above | miss | yes | not above |

## Revenue used

"Elsewhere" columns: the same quarter's figure from revenue.csv, or from another held-out quarter's own filing row. They are cross-checks only.

| Quarter | Net sales (US$ thousands) | Year earlier, as printed | Year earlier, elsewhere | Two years earlier, used | Two years earlier, in revenue.csv | Source |
|---|---:|---:|---:|---:|---:|---|
| FY2022Q1 | 1,312,058 | 791,894 | 791,894 | 644,225 | 644,225 | Q1 10-Q statement of operations, three months (page 4) |
| FY2022Q2 | 1,306,267 | 1,257,158 | 1,257,158 | 719,691 | 719,691 | Q2 10-Q statement of operations, three months (page 5) |
| FY2022Q3 | 1,632,782 | 1,667,302 | 1,667,302 | 902,687 | 902,687 | Q3 10-Q statement of operations, three months (page 5) |
| FY2022Q4 | 1,229,994 | 1,535,925 | 1,535,925 | 709,248 | 709,248 | 10-K full year (page 71) minus Q3 10-Q nine months (page 5) |
| FY2023Q1 | 1,159,865 | 1,312,058 | 1,312,058 | 791,894 | 791,894 | Q1 10-Q statement of operations, three months (page 5) |
| FY2023Q2 | 1,148,951 | 1,306,267 | 1,306,267 | 1,257,158 | 1,257,158 | Q2 10-Q statement of operations, three months (page 5) |
| FY2023Q3 | 1,269,925 | 1,632,782 | 1,632,782 | 1,667,302 | 1,667,302 | Q3 10-Q statement of operations, three months (page 5) |
| FY2023Q4 | 960,077 | 1,229,994 | 1,229,994 | 1,535,925 | 1,535,925 | 10-K full year (page 65) minus Q3 10-Q nine months (page 5) |

## Differences found while loading

- None.
