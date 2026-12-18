# Exploration after the third test: delays and other ways of reading the reviews

Written by `uv run python -m tone_signal.explore3`. **This is exploration, not a test.** It was written after
the third test's results were seen, at the owner's request. Nothing here can change any test's verdict.

## In short (checked independently on 18 Dec 2026)

- **Nothing survives the correction for trying 120 versions.** The best corrected chance of luck is 6.8%; below 5% would have been worth a fresh test.
- **The owner's idea, two quarters of falling tone followed by a worse quarter, shows nothing.** After two falls,
  the next quarter's pick-up in growth was about the same as the other companies' (table at the end).
- **After two quarters of rising tone, the next quarter looked better** (about 37% below the quarter's median
  against about 48% expected). A separate shuffle test, run by the checker, gives a one-sided chance of luck of
  about 3-4%, but this pattern was picked after looking and is outside the correction, and the ranked version
  of the same idea shows nothing (correlation +0.01). At most a lead for a fresh test on new data.
- **The strongest pattern runs the other way:** better tone or stars go with LOWER year-on-year sales growth, at
  delays -1, 0 and +1 (about -0.13 to -0.21). It appears just as much when the reviews come after the sales, so it
  looks like reviews reacting to sales booms (new buyers, stock-outs, launch problems), not forecasting them. It
  stays negative when any one company is left out, but is roughly halved without Turtle Beach or Fitbit and
  weakens a lot without 2020-2021. The delay-0 version was already in the third test's report.
- **Why chances differ from the test's:** the test was one-sided with 100,000 shuffles; here they are two-sided
  with 10,000. Each version's own chance also reuses the real pairing's ranks in every shuffle, as the test
  did; re-ranking each time makes the top rows' own chances about 0.6-1.0% instead of 0.3-0.7%. The corrected
  chances are the figures that matter.

- **Versions tried:** 120 = 2 review measures (tone, stars) x 5 ways of reading them x 2 sales targets x 6 delays.
- **Delay:** the sales quarter compared is the review quarter plus the delay. Delay 1 means this quarter's
  reviews against next quarter's sales. Delay -1 means reviews that come after the sales quarter.
- **Score:** the same within-quarter ranking as the third test (correlation from -1 to +1), two-sided.
- **Own chance of luck:** how often shuffling whole review histories across companies scores at least as far
  from zero, 10,000 shuffles.
- **Corrected chance of luck:** how often the BEST of all 120 versions in a shuffled world does at least
  as well. This is the honest figure when picking the best of many tries. Below 5% would be worth a fresh test.

## The 15 versions with the smallest own chance of luck

| Measure | Reading | Sales target | Delay | Company-quarters | Correlation | Own chance | Corrected chance |
|---|---|---|---:|---:|---:|---:|---:|
| tone | change on a year earlier | growth on a year earlier | -1 | 348 | -0.179 | 0.3% | 14.2% |
| tone | vs previous 4 (the test's signal) | growth on a year earlier | +1 | 336 | -0.152 | 0.6% | 46.4% |
| tone | vs previous 4 (the test's signal) | growth on a year earlier | -1 | 348 | -0.160 | 0.7% | 31.8% |
| stars | vs previous 4 (the test's signal) | growth on a year earlier | +1 | 336 | -0.210 | 0.8% | 6.8% |
| stars | vs previous 4 (the test's signal) | pick-up in growth | +4 | 300 | +0.168 | 0.9% | 42.2% |
| tone | two quarters in a row (+1 up, -1 down, 0 mixed) | growth on a year earlier | +1 | 360 | -0.131 | 0.9% | 55.6% |
| tone | last 2 quarters vs 4 before | growth on a year earlier | +0 | 336 | -0.176 | 1.1% | 24.1% |
| tone | last 2 quarters vs 4 before | growth on a year earlier | -1 | 336 | -0.166 | 1.1% | 31.5% |
| tone | vs previous 4 (the test's signal) | growth on a year earlier | +0 | 348 | -0.134 | 1.2% | 71.0% |
| tone | change on a year earlier | growth on a year earlier | +0 | 348 | -0.146 | 1.4% | 54.6% |
| stars | vs previous 4 (the test's signal) | growth on a year earlier | +0 | 348 | -0.172 | 1.5% | 24.7% |
| stars | two quarters in a row (+1 up, -1 down, 0 mixed) | pick-up in growth | +2 | 348 | +0.110 | 1.8% | 88.6% |
| stars | last 2 quarters vs 4 before | pick-up in growth | +3 | 300 | +0.124 | 2.0% | 92.0% |
| tone | last 2 quarters vs 4 before | pick-up in growth | +2 | 312 | +0.115 | 2.0% | 95.5% |
| tone | change on last quarter | growth on a year earlier | +1 | 360 | -0.092 | 2.8% | 98.8% |

## Tone, the test's own reading, at each delay

| Sales target | delay -1 | delay +0 | delay +1 | delay +2 | delay +3 | delay +4 |
|---|---:|---:|---:|---:|---:|---:|
| pick-up in growth | -0.015 (78.6%) | +0.009 (85.9%) | -0.032 (57.6%) | +0.101 (10.4%) | +0.055 (34.6%) | +0.081 (18.7%) |
| growth on a year earlier | -0.160 (0.7%) | -0.134 (1.2%) | -0.152 (0.6%) | -0.044 (51.7%) | +0.028 (66.5%) | +0.101 (11.9%) |

Correlation, with the own chance of luck in brackets.

## After two quarters of falling tone, was the next quarter worse?

Next quarter's pick-up in growth, measured against that quarter's figures for all companies, so shocks that hit
everyone cancel. Percentage points. The mean is pulled around by a few huge quarters (pick-ups run from about -48
to +42 pp), so the median is the better guide. About 50% below the median is what chance gives.

| Before | Cases | Mean vs quarter mean | Median vs quarter median | Share below quarter median |
|---|---:|---:|---:|---:|
| tone fell two quarters in a row | 75 | +0.34 pp | +0.05 pp | 49% |
| mixed | 219 | -1.03 pp | -0.22 pp | 51% |
| tone rose two quarters in a row | 54 | +3.72 pp | +1.59 pp | 37% |

Cases overlap (a three-quarter rise counts twice), so they are not independent. Checker's shuffle test of the
share below the median: rose twice, one-sided chance about 4%; fell twice, about 41% (no effect).

Every version is in [data/exploration3.csv](../data/exploration3.csv).
