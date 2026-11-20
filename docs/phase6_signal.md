# Phase 6: the quarterly tone signal

Model `typesafe-ai/jev-1.14.0`, rubric `v1-45b0bfc3`. Written by `uv run python -m tone_signal.signal`; the numbers are also in `data/signal.csv`.

**Signal** = the quarter's mean tone minus the mean of the previous four quarters' mean tones. Tone runs from -5 to +5. Seller-or-delivery reviews are left out of the means and the tag shares.

- Quarters: 36 (FY2015Q1 to FY2023Q4); 32 have a signal (the first 4 have no four earlier quarters).
- Sparse quarters (fewer than 100 scored reviews): 0.
- Mean tone ranges from +0.81 to +2.12.
- The signal ranges from -0.69 to +0.31, with a standard deviation of 0.20.
- Typical sampling error of the signal: 0.07 (one standard error). 15 of the 32 signals are more than two standard errors from zero, so the rest could be sampling noise.
- The last 8 quarters (FY2022Q1 to FY2023Q4) are held out for the Phase 7 test. Their signals are computed here, but no financial results have been loaded for any quarter.

## Amazon's automatic titles change the mix of reviews

From mid-2014 to late 2018 Amazon gave a review the title "Five Stars" (or Four, Three...) when the reviewer left it blank. Those reviews are short and happier than the rest. Share of each quarter's reviews with such a title:

| Quarter | Auto-titled share | Mean star rating | Mean tone |
|---|---|---|---|
| FY2015Q1 | 0% | 4.18 | +2.03 |
| FY2015Q2 | 28% | 4.22 | +2.12 |
| FY2015Q3 | 30% | 4.21 | +2.08 |
| FY2018Q4 | 26% | 3.91 | +1.47 |
| FY2019Q1 | 25% | 3.84 | +1.33 |
| FY2019Q2 | 11% | 3.86 | +1.36 |
| FY2019Q3 | 1% | 3.95 | +1.40 |
| FY2019Q4 | 0% | 4.00 | +1.53 |

Between FY2015Q2 and FY2019Q1 the share stays at about 25% to 30%; from FY2019Q4 on it is zero or close to it. So the mix of reviews changes twice, without any change in how customers feel. The start (FY2015Q2) falls inside the baseline of only the first signal, FY2016Q1. The stop (FY2019Q2 to FY2019Q3) can move the signals from about FY2019Q2 to FY2020Q2, inside the period used to build the Phase 7 rule. The held-out quarters (FY2022 and FY2023) all come after it.
The change shows most in the reason tags: auto-titled reviews rarely give a reason, so the "other" share jumps from 7% in FY2015Q1 to 24% in FY2015Q2 and "performance" falls from 28% to 20%. A rule built on tag shares would need to allow for that.
`data/signal.csv` also carries each quarter's mean star rating and auto-titled share. The star rating does not depend on the title, so it is a check on whether a tone move is real.

## Charts

- `charts/signal.png`: mean tone and the signal.
- `charts/review_counts.png`: reviews per quarter in the dataset and how many were scored, with the dataset end marked. No scraped reviews exist yet (Phase 3 is on hold), so there is no switch from dataset to scraper to show; the chart marks where it would be.
- `charts/reason_shares.png`: the share of each reason tag over time.

## By quarter

| Quarter | In dataset | Scored | Seller only | Mean tone | Std. error | Signal | Signal std. error | Defect | Durability | Quality decline | Price |
|---|---|---|---|---|---|---|---|---|---|---|---|
| FY2015Q1 | 9,859 | 2,000 | 4 | +2.03 | 0.06 |  |  | 1.8% | 9.6% | 0.5% | 5.9% |
| FY2015Q2 | 14,240 | 2,000 | 15 | +2.12 | 0.06 |  |  | 2.1% | 8.8% | 0.2% | 6.6% |
| FY2015Q3 | 15,234 | 2,000 | 24 | +2.08 | 0.06 |  |  | 2.0% | 9.6% | 0.6% | 7.0% |
| FY2015Q4 | 19,650 | 2,000 | 16 | +2.12 | 0.05 |  |  | 1.5% | 8.3% | 0.4% | 4.8% |
| FY2016Q1 | 14,044 | 2,000 | 20 | +1.99 | 0.06 | -0.10 | 0.06 | 1.9% | 8.6% | 0.5% | 6.2% |
| FY2016Q2 | 15,026 | 2,000 | 16 | +1.94 | 0.06 | -0.14 | 0.06 | 1.7% | 9.6% | 0.4% | 6.8% |
| FY2016Q3 | 14,375 | 2,000 | 18 | +1.86 | 0.06 | -0.18 | 0.07 | 2.0% | 9.4% | 0.7% | 5.9% |
| FY2016Q4 | 17,893 | 2,000 | 19 | +2.03 | 0.06 | +0.06 | 0.06 | 2.9% | 8.4% | 0.2% | 5.8% |
| FY2017Q1 | 13,918 | 2,000 | 13 | +1.76 | 0.06 | -0.20 | 0.07 | 1.8% | 10.6% | 0.5% | 4.6% |
| FY2017Q2 | 15,107 | 2,000 | 18 | +1.74 | 0.06 | -0.16 | 0.07 | 2.8% | 11.7% | 0.4% | 5.8% |
| FY2017Q3 | 15,942 | 2,000 | 16 | +1.65 | 0.06 | -0.20 | 0.07 | 2.7% | 10.1% | 0.4% | 5.8% |
| FY2017Q4 | 16,770 | 2,000 | 20 | +1.73 | 0.06 | -0.07 | 0.07 | 2.3% | 9.8% | 0.4% | 5.6% |
| FY2018Q1 | 12,804 | 2,000 | 8 | +1.63 | 0.06 | -0.09 | 0.07 | 2.2% | 11.0% | 0.5% | 4.9% |
| FY2018Q2 | 13,263 | 2,000 | 15 | +1.57 | 0.06 | -0.11 | 0.07 | 2.4% | 11.5% | 0.9% | 4.9% |
| FY2018Q3 | 12,779 | 2,000 | 15 | +1.33 | 0.07 | -0.31 | 0.07 | 2.9% | 13.9% | 0.6% | 5.1% |
| FY2018Q4 | 15,834 | 2,000 | 14 | +1.47 | 0.07 | -0.10 | 0.07 | 3.3% | 11.8% | 0.6% | 5.9% |
| FY2019Q1 | 12,977 | 2,000 | 17 | +1.33 | 0.07 | -0.17 | 0.07 | 2.7% | 13.1% | 0.6% | 4.8% |
| FY2019Q2 | 11,784 | 2,000 | 17 | +1.36 | 0.07 | -0.07 | 0.08 | 3.6% | 13.8% | 0.8% | 5.5% |
| FY2019Q3 | 12,236 | 2,000 | 18 | +1.40 | 0.07 | +0.03 | 0.08 | 3.5% | 13.2% | 0.6% | 7.8% |
| FY2019Q4 | 15,597 | 2,000 | 13 | +1.53 | 0.06 | +0.14 | 0.07 | 2.8% | 13.2% | 0.5% | 7.8% |
| FY2020Q1 | 12,771 | 2,000 | 16 | +1.52 | 0.06 | +0.11 | 0.07 | 3.5% | 11.5% | 0.5% | 7.8% |
| FY2020Q2 | 15,101 | 2,000 | 11 | +1.59 | 0.06 | +0.14 | 0.07 | 2.8% | 12.6% | 0.6% | 7.8% |
| FY2020Q3 | 13,957 | 2,000 | 19 | +1.50 | 0.07 | -0.01 | 0.07 | 4.0% | 11.3% | 0.7% | 9.2% |
| FY2020Q4 | 18,307 | 2,000 | 23 | +1.68 | 0.06 | +0.14 | 0.07 | 3.0% | 10.5% | 0.4% | 8.1% |
| FY2021Q1 | 12,683 | 2,000 | 23 | +0.88 | 0.07 | -0.69 | 0.08 | 5.9% | 16.0% | 0.3% | 6.6% |
| FY2021Q2 | 13,574 | 2,000 | 19 | +1.04 | 0.07 | -0.37 | 0.08 | 5.1% | 14.7% | 0.4% | 6.2% |
| FY2021Q3 | 13,415 | 2,000 | 28 | +1.01 | 0.07 | -0.27 | 0.08 | 3.8% | 14.4% | 0.7% | 6.7% |
| FY2021Q4 | 17,208 | 2,000 | 13 | +1.41 | 0.07 | +0.26 | 0.07 | 3.9% | 10.8% | 0.7% | 6.2% |
| FY2022Q1 (held out) | 15,770 | 2,000 | 13 | +1.39 | 0.07 | +0.31 | 0.07 | 3.6% | 11.5% | 0.3% | 6.9% |
| FY2022Q2 (held out) | 12,333 | 2,000 | 12 | +1.17 | 0.07 | -0.04 | 0.08 | 4.9% | 11.8% | 0.5% | 5.8% |
| FY2022Q3 (held out) | 11,310 | 2,000 | 13 | +1.20 | 0.07 | -0.05 | 0.08 | 3.9% | 12.5% | 0.9% | 5.6% |
| FY2022Q4 (held out) | 13,236 | 2,000 | 19 | +1.26 | 0.07 | -0.04 | 0.08 | 3.8% | 9.9% | 0.7% | 6.7% |
| FY2023Q1 (held out) | 10,874 | 2,000 | 11 | +0.99 | 0.07 | -0.26 | 0.08 | 4.2% | 13.5% | 0.5% | 6.5% |
| FY2023Q2 (held out) | 11,469 | 2,000 | 21 | +0.81 | 0.07 | -0.35 | 0.08 | 4.3% | 14.2% | 0.7% | 5.8% |
| FY2023Q3 (held out) | 10,871 | 2,000 | 18 | +1.11 | 0.07 | +0.05 | 0.08 | 4.4% | 11.9% | 0.7% | 6.6% |
| FY2023Q4 (held out) | 12,312 | 2,000 | 20 | +1.08 | 0.07 | +0.03 | 0.08 | 4.4% | 12.3% | 0.6% | 6.4% |

All eight tag shares are in `data/signal.csv`.
