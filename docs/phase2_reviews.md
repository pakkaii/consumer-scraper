# Phase 2: historical reviews

Written by `uv run python -m tone_signal.historical`. Re-run it to refresh this file.

- Reviews in `data/reviews.csv`: **509,848**, all from the dataset
- Quarters with full data: **36**, from FY2015Q1 to FY2023Q4
- Products with at least one kept review: 3,068 of the 3,659 in `data/products.csv`. The rest have reviews only before the study starts or before their brand joined the company.
- Last review date: 2023-09-10. Later quarters are empty because the dataset ends there.
- Review dates are the UTC calendar date of the dataset's timestamp. A review posted on a US evening is dated the next day.
- `data/reviews.csv` is about 250 MB, is not stored in git, and has cells that span several lines. Open it with code, not Notepad or Excel.

## Reviews by fiscal quarter

| Quarter | Dates | Reviews | Mean stars | Verified | Note |
|---|---|---|---|---|---|
| FY2015Q1 | 2014-04-01 to 2014-06-27 | 9,859 | 4.11 | 91% |  |
| FY2015Q2 | 2014-06-28 to 2014-09-26 | 14,240 | 4.23 | 87% |  |
| FY2015Q3 | 2014-09-27 to 2014-12-26 | 15,234 | 4.21 | 89% |  |
| FY2015Q4 | 2014-12-27 to 2015-03-31 | 19,650 | 4.25 | 93% |  |
| FY2016Q1 | 2015-04-01 to 2015-06-26 | 14,044 | 4.19 | 93% |  |
| FY2016Q2 | 2015-06-27 to 2015-09-25 | 15,026 | 4.15 | 92% |  |
| FY2016Q3 | 2015-09-26 to 2015-12-25 | 14,375 | 4.13 | 91% |  |
| FY2016Q4 | 2015-12-26 to 2016-03-31 | 17,893 | 4.15 | 91% |  |
| FY2017Q1 | 2016-04-01 to 2016-07-01 | 13,918 | 4.08 | 91% |  |
| FY2017Q2 | 2016-07-02 to 2016-09-30 | 15,107 | 4.07 | 89% |  |
| FY2017Q3 | 2016-10-01 to 2016-12-30 | 15,942 | 4.05 | 89% |  |
| FY2017Q4 | 2016-12-31 to 2017-03-31 | 16,770 | 4.08 | 91% |  |
| FY2018Q1 | 2017-04-01 to 2017-06-30 | 12,804 | 4.00 | 90% |  |
| FY2018Q2 | 2017-07-01 to 2017-09-29 | 13,263 | 3.95 | 89% |  |
| FY2018Q3 | 2017-09-30 to 2017-12-29 | 12,779 | 3.89 | 88% |  |
| FY2018Q4 | 2017-12-30 to 2018-03-31 | 15,834 | 3.92 | 92% |  |
| FY2019Q1 | 2018-04-01 to 2018-06-29 | 12,977 | 3.87 | 93% |  |
| FY2019Q2 | 2018-06-30 to 2018-09-28 | 11,784 | 3.87 | 91% |  |
| FY2019Q3 | 2018-09-29 to 2018-12-28 | 12,236 | 3.92 | 90% |  |
| FY2019Q4 | 2018-12-29 to 2019-03-31 | 15,597 | 3.98 | 93% |  |
| FY2020Q1 | 2019-04-01 to 2019-06-28 | 12,771 | 4.00 | 93% |  |
| FY2020Q2 | 2019-06-29 to 2019-09-27 | 15,101 | 4.03 | 92% |  |
| FY2020Q3 | 2019-09-28 to 2019-12-27 | 13,957 | 4.00 | 93% |  |
| FY2020Q4 | 2019-12-28 to 2020-03-31 | 18,307 | 4.07 | 95% |  |
| FY2021Q1 | 2020-04-01 to 2020-06-26 | 12,683 | 3.66 | 92% |  |
| FY2021Q2 | 2020-06-27 to 2020-09-25 | 13,574 | 3.73 | 93% |  |
| FY2021Q3 | 2020-09-26 to 2020-12-25 | 13,415 | 3.74 | 92% |  |
| FY2021Q4 | 2020-12-26 to 2021-03-31 | 17,208 | 3.91 | 94% |  |
| FY2022Q1 | 2021-04-01 to 2021-07-02 | 15,770 | 3.93 | 94% |  |
| FY2022Q2 | 2021-07-03 to 2021-10-01 | 12,333 | 3.82 | 93% |  |
| FY2022Q3 | 2021-10-02 to 2021-12-31 | 11,310 | 3.79 | 92% |  |
| FY2022Q4 | 2022-01-01 to 2022-03-31 | 13,236 | 3.87 | 94% |  |
| FY2023Q1 | 2022-04-01 to 2022-07-01 | 10,874 | 3.77 | 94% |  |
| FY2023Q2 | 2022-07-02 to 2022-09-30 | 11,469 | 3.70 | 94% |  |
| FY2023Q3 | 2022-10-01 to 2022-12-30 | 10,871 | 3.76 | 92% |  |
| FY2023Q4 | 2022-12-31 to 2023-03-31 | 12,312 | 3.81 | 94% |  |
| FY2024Q1 | 2023-04-01 to 2023-06-30 | 4,247 | 3.67 | 95% | thin: under half the usual volume, dataset tailing off |
| FY2024Q2 | 2023-07-01 to 2023-09-29 | 1,078 | 3.99 | 96% | partial: the dataset ends before the quarter does |
| FY2024Q3 | 2023-09-30 to 2023-12-29 | 0 | | | no data: after the dataset ends |
| FY2024Q4 | 2023-12-30 to 2024-03-31 | 0 | | | no data: after the dataset ends |
| FY2025Q1 | 2024-04-01 to 2024-06-28 | 0 | | | no data: after the dataset ends |
| FY2025Q2 | 2024-06-29 to 2024-09-27 | 0 | | | no data: after the dataset ends |
| FY2025Q3 | 2024-09-28 to 2024-12-27 | 0 | | | no data: after the dataset ends |
| FY2025Q4 | 2024-12-28 to 2025-03-31 | 0 | | | no data: after the dataset ends |
| FY2026Q1 | 2025-04-01 to 2025-06-27 | 0 | | | no data: after the dataset ends |
| FY2026Q2 | 2025-06-28 to 2025-09-26 | 0 | | | no data: after the dataset ends |
| FY2026Q3 | 2025-09-27 to 2025-12-26 | 0 | | | no data: after the dataset ends |
| FY2026Q4 | 2025-12-27 to 2026-03-31 | 0 | | | no data: after the dataset ends |
| FY2027Q1 | 2026-04-01 to 2026-06-26 | 0 | | | no data: after the dataset ends |
| FY2027Q2 | 2026-06-27 to 2026-09-25 | 0 | | | no data: after the dataset ends |

## Reviews left out, and why

| Reason | Reviews |
|---|---|
| product not in products.csv (lookalike or near-miss) | 154,093 |
| dated before the study starts (2014-04-01) | 136,404 |
| brand not yet owned by the company on the review date (Blue Microphones) | 11,460 |
| brand not yet owned by the company on the review date (Jaybird) | 6,532 |
| repeat of a review already written (same reviewer, product and time) | 4,880 |
| brand not yet owned by the company on the review date (ASTRO Gaming) | 4,134 |
| brand not yet owned by the company on the review date (Saitek) | 1,033 |
| brand not yet owned by the company on the review date (Loupedeck) | 396 |
| brand not yet owned by the company on the review date (Mevo) | 372 |

## Reviews before the study starts, by calendar year

Left out because the fiscal calendar in `config.toml` starts in April 2014 (ASSUMPTIONS.md A10).

| Year | Reviews |
|---|---|
| 2008 | 7,525 |
| 2009 | 8,924 |
| 2010 | 11,090 |
| 2011 | 16,673 |
| 2012 | 20,972 |
| 2013 | 43,057 |
| 2014 | 14,453 |

## Jaybird reviews by quarter

Logitech decided to discontinue Jaybird in late 2021 (ASSUMPTIONS.md A12). No cut-off is applied.

| Quarter | Reviews |
|---|---|
| FY2017Q1 | 694 |
| FY2017Q2 | 1,249 |
| FY2017Q3 | 991 |
| FY2017Q4 | 734 |
| FY2018Q1 | 593 |
| FY2018Q2 | 646 |
| FY2018Q3 | 740 |
| FY2018Q4 | 722 |
| FY2019Q1 | 536 |
| FY2019Q2 | 513 |
| FY2019Q3 | 420 |
| FY2019Q4 | 514 |
| FY2020Q1 | 405 |
| FY2020Q2 | 459 |
| FY2020Q3 | 403 |
| FY2020Q4 | 523 |
| FY2021Q1 | 271 |
| FY2021Q2 | 302 |
| FY2021Q3 | 285 |
| FY2021Q4 | 313 |
| FY2022Q1 | 267 |
| FY2022Q2 | 240 |
| FY2022Q3 | 178 |
| FY2022Q4 | 156 |
| FY2023Q1 | 195 |
| FY2023Q2 | 187 |
| FY2023Q3 | 125 |
| FY2023Q4 | 111 |
| FY2024Q1 | 32 |
| FY2024Q2 | 8 |
