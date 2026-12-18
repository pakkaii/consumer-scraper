# Exploration: review tone and star ratings against share prices

Written by `uv run python -m tone_signal.explore_prices`. **Exploration, not a test**, run after the third test at
the owner's request. Prices: Yahoo Finance via the unofficial yfinance library, adjusted for splits and dividends,
approved by the owner for personal research.

- **Companies:** 10 (Turtle Beach, GoPro, Garmin, Nintendo, Pilot, Brother, Nikon, Spigen, Koss, Arlo). Left out: Roku, Fitbit (no usable price data).
- **Share result:** the calendar-quarter share return, both raw and against the home market (S&P 500, Nikkei 225,
  KOSDAQ). Koss 2021 Q1 (the meme-stock spike) is left out.
- **Delay:** share quarter = review quarter + delay. **Delay +1 is the usable version:** reviews known at the end of
  a quarter against the next quarter's share return.
- **Versions tried:** 80 (tone and stars x 5 readings x 2 share results x 4 delays).
- **Chances of luck:** whole review histories dealt to other companies' share histories, re-ranked each time,
  2,000 shuffles, two-sided. The corrected chance asks how often the best of all 80 versions in a
  shuffled world does at least as well; below 5% would be worth a fresh test.

**Best corrected chance of luck: 79.0%.**

## In short (checked independently on 18 Dec 2026)

- **Nothing here.** No version comes close to a corrected 5%. The version an investor could have used (this
  quarter's tone against next quarter's return against the home market) is about zero.
- **The top row is not a lead:** its own chance is about 5% (5.1% with 20,000 shuffles), it uses raw returns, which
  rank yen, won and dollar returns together and so partly measure market differences, and at delay -1 the reviews
  come after the share moves.
- **Brother on its own (+0.46)** would be unusual for one company chosen in advance (about 1%), but with 10 companies
  looked at, the most extreme reaching that far happens about 12% of the time. Not evidence on its own.
- **Caveats:** the indices are price indices (no dividends) while the shares include dividends, which flatters
  every dividend payer's return against its market by roughly its quarterly yield; ranks make this matter little.
  Roku is out because two requests to Yahoo returned no usable data and no more were made (it may well be
  available); Fitbit is out because it was delisted in 2021 and Yahoo has no data.

## The 12 versions with the smallest own chance of luck

| Measure | Reading | Share result | Delay | Company-quarters | Correlation | Own chance | Corrected chance |
|---|---|---|---:|---:|---:|---:|---:|
| tone | change on last quarter | share return | -1 | 327 | -0.109 | 4.9% | 79.0% |
| stars | change on last quarter | share return | -1 | 327 | -0.095 | 8.3% | 94.2% |
| tone | change on last quarter | share return vs home market | -1 | 327 | -0.092 | 9.2% | 95.0% |
| stars | two quarters in a row (+1 up, -1 down, 0 mixed) | share return vs home market | +0 | 322 | +0.094 | 10.6% | 95.0% |
| tone | two quarters in a row (+1 up, -1 down, 0 mixed) | share return | +0 | 322 | +0.090 | 11.7% | 95.5% |
| tone | vs previous 4 (the test's signal) | share return | -1 | 304 | -0.092 | 12.0% | 96.9% |
| stars | change on last quarter | share return vs home market | -1 | 327 | -0.073 | 15.4% | 99.8% |
| tone | two quarters in a row (+1 up, -1 down, 0 mixed) | share return vs home market | +0 | 322 | +0.081 | 17.5% | 99.0% |
| stars | two quarters in a row (+1 up, -1 down, 0 mixed) | share return | +0 | 322 | +0.078 | 17.9% | 99.5% |
| stars | change on last quarter | share return vs home market | +0 | 330 | +0.074 | 20.2% | 99.8% |
| tone | vs previous 4 (the test's signal) | share return vs home market | -1 | 304 | -0.070 | 22.6% | 100.0% |
| tone | change on a year earlier | share return vs home market | +1 | 306 | -0.080 | 22.8% | 99.4% |

## The test's tone signal at each delay

| Share result | delay -1 | delay +0 | delay +1 | delay +2 |
|---|---:|---:|---:|---:|
| tone, share return vs home market | -0.070 (22.6%) | +0.038 (55.3%) | -0.016 (79.5%) | -0.038 (50.8%) |
| stars, share return vs home market | +0.003 (96.1%) | +0.065 (39.8%) | -0.042 (58.1%) | -0.024 (68.7%) |
| tone, share return | -0.092 (12.0%) | +0.051 (46.4%) | +0.004 (94.8%) | -0.018 (74.3%) |
| stars, share return | -0.031 (61.1%) | +0.054 (49.4%) | -0.044 (55.7%) | -0.020 (73.9%) |

Correlation, with the own chance of luck in brackets.

## Each company on its own: tone signal against next quarter's return vs its home market

With 32 quarters, correlations between about -0.35 and +0.35 are within chance (about -0.46 to +0.46 for Arlo's 19).
Brother is outside that band, but with 10 companies one doing so happens about 12% of the time.

| Company | Quarters | Correlation |
|---|---:|---:|
| Turtle Beach | 32 | -0.14 |
| GoPro | 32 | -0.14 |
| Garmin | 32 | +0.02 |
| Nintendo | 32 | +0.06 |
| Pilot | 32 | +0.09 |
| Brother | 32 | +0.46 |
| Nikon | 32 | -0.12 |
| Spigen | 32 | -0.32 |
| Koss | 31 | -0.11 |
| Arlo | 19 | -0.03 |

Every version is in [data/exploration_prices.csv](../data/exploration_prices.csv).
