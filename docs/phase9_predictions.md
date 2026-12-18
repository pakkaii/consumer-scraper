# Second test: the 14 predictions

Written by `uv run python -m tone_signal.backtest2 predict` before any held-out revenue was loaded.

| Quarter | Calendar | IDC signal | IDC says | Trends signal | Trends says |
|---|---|---:|---|---:|---|
| FY2024Q1 | 2023Q2 | 15.6000 (IDC) | faster | -64.2238 | slower |
| FY2024Q2 | 2023Q3 | 5.8000 (IDC) | faster | -17.7122 | slower |
| FY2024Q3 | 2023Q4 | 4.9000 (IDC) | faster | 15.6181 | faster |
| FY2024Q4 | 2024Q1 | 4.2000 (IDC) | faster | -11.2655 | slower |
| FY2025Q1 | 2024Q2 | 1.5000 (IDC) | faster | 15.9023 | faster |
| FY2025Q2 | 2024Q3 | -5.4000 (IDC) | slower | 17.6608 | faster |
| FY2025Q3 | 2024Q4 | 4.2000 (IDC) | faster | 19.7411 | faster |
| FY2025Q4 | 2025Q1 | 3.1000 (IDC) | faster | 18.0011 | faster |
| FY2026Q1 | 2025Q2 | 1.6000 (IDC) | faster | 74.1208 | faster |
| FY2026Q2 | 2025Q3 | 2.9000 (IDC) | faster | 121.0317 | faster |
| FY2026Q3 | 2025Q4 | 0.2000 (IDC) | faster | -59.1270 | slower |
| FY2026Q4 | 2026Q1 | -7.1000 (IDC) | slower | -47.3545 | slower |
| FY2027Q1 | 2026Q2 | -7.4000 (IDC) | slower | -109.6296 | slower |
| FY2027Q2 | 2026Q3 | -15.2000 (IDC) | slower | -44.6561 | slower |

- IDC signals exactly zero (counted as 'slower', close calls): 0.
- IDC gaps over calendar 2023Q1-2026Q3: no IDC release for none; neither firm for none. No predictor is ever dropped; a quarter with no prediction counts as a miss.
- The two predictors agree on 9 of 14 held-out quarters.
- Trends downloads: pull_1.csv on 2026-11-21 (topic); pull_2.csv on 2026-11-22 (topic) change:2016-01 change:2017-01 change:2022-01; pull_3.csv on 2026-12-18 (topic) change:2016-01 change:2017-01 change:2022-01
- Google data-collection changes used for flags: 2016-01, 2017-01, 2022-01.

## Score needed to pass (below 2.5%), for each possible number of 'faster' quarters

| 'Faster' quarters | IDC needs | Trends needs |
|---:|---:|---:|
| 0 | cannot pass | cannot pass |
| 1 | cannot pass | cannot pass |
| 2 | cannot pass | cannot pass |
| 3 | cannot pass | cannot pass |
| 4 | cannot pass | cannot pass |
| 5 | cannot pass | 12 of 14 |
| 6 | cannot pass | 13 of 14 |
| 7 | cannot pass | 12 of 14 |
| 8 | 12 of 14 | 13 of 14 |
| 9 | 13 of 14 | 12 of 14 |
| 10 | 14 of 14 | cannot pass |
| 11 | 13 of 14 | cannot pass |
| 12 | cannot pass | cannot pass |
| 13 | cannot pass | cannot pass |
| 14 | cannot pass | cannot pass |

## Training quarters (description only; nothing here can change the test)

- idc: 13 of 18 directions right (13 quarters without a signal). Size model (unscored): b = 0.9479; mean absolute error 8.74 pp against 12.27 pp for 'no change'.
- trends: 16 of 31 directions right (0 quarters without a signal). Size model (unscored): b = 0.1086; mean absolute error 10.82 pp against 11.01 pp for 'no change'.
- The two predictors agree on 6 of 31; when they agree they are right 5 times.
- IDC gaps in training (calendar 2015Q2-2022Q4): no IDC release for 2015Q3, 2015Q4, 2016Q1, 2016Q2, 2016Q3, 2016Q4, 2017Q1, 2018Q2, 2018Q3, 2021Q3; neither firm for 2015Q3, 2015Q4, 2016Q1, 2016Q2, 2016Q3, 2016Q4, 2017Q1, 2018Q2, 2018Q3, 2021Q3.
- Free forecast, same change as last quarter: 16 of 30
- Free forecast, comps: 16 of 27
- Free forecast, always slower: 16 of 30
- Free forecast, always faster: 14 of 30

