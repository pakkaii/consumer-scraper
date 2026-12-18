# Third test: results

Written by `uv run python -m tone_signal.backtest3 score`. The rules are in [rules3.md](../rules3.md).

## Verdict

| Signal | Verdict | Average quarterly correlation | Chance of luck | Pass mark |
|---|---|---:|---:|---:|
| Tone | **does not pass** | +0.009 | 42.2% | below 2% |
| Star rating | **does not pass** | -0.067 | 88.6% | below 2% |

Companies scored: 12 of 12. Company-quarters: 348 for tone, 348 for star rating.
This is the third test in the project. The first (Logitech, tone) did not pass. The second (Logitech, PC shipments and Google searches) is reported separately.

## Shown for information; none of this decides the verdict

| Check | Tone: correlation | Tone: chance of luck | Stars: correlation | Stars: chance of luck |
|---|---:|---:|---:|---:|
| The main test | +0.009 | 42.2% | -0.067 | 88.6% |
| After removing the two free forecasts | -0.044 | 80.1% | -0.122 | 97.6% |
| Against plain sales growth | -0.134 | 99.3% | -0.172 | 98.8% |
| Without the flagged quarters | +0.055 | 15.9% | +0.001 | 48.8% |
| Only to 2019 Q4 | +0.104 | 7.8% | -0.017 | 60.0% |
| Only 2020 Q1 to 2021 Q4 | -0.156 | 96.1% | -0.171 | 96.7% |
| Only from 2022 Q1 | -0.078 | 74.8% | -0.085 | 73.9% |
| Leaving out Turtle Beach | +0.036 | 25.7% | +0.001 | 49.6% |
| Leaving out GoPro | -0.012 | 57.7% | -0.076 | 89.6% |
| Leaving out Garmin | +0.021 | 34.7% | -0.054 | 83.6% |
| Leaving out Nintendo | +0.026 | 32.1% | -0.079 | 90.9% |
| Leaving out Pilot | +0.010 | 42.0% | -0.053 | 83.6% |
| Leaving out Brother | -0.000 | 49.8% | -0.067 | 87.8% |
| Leaving out Nikon | +0.021 | 34.0% | -0.040 | 75.7% |
| Leaving out Spigen | +0.009 | 42.2% | -0.100 | 94.6% |
| Leaving out Koss | -0.008 | 54.7% | -0.080 | 91.1% |
| Leaving out Roku | +0.019 | 35.9% | -0.071 | 88.7% |
| Leaving out Fitbit | -0.032 | 73.3% | -0.111 | 97.1% |
| Leaving out Arlo | +0.023 | 32.6% | -0.068 | 86.9% |

| Free forecast, scored alone | Correlation | Chance of luck |
|---|---:|---:|
| minus last quarter's change | +0.127 | 4.5% |
| minus the change a year earlier | +0.388 | under 0.1% |

| Direction of the change in growth | Right | Always guessing the more common direction |
|---|---:|---:|
| Tone | 174 of 348 | 176 of 348 |
| Star rating | 162 of 348 | 176 of 348 |

| Company on its own (correlation over time) | Quarters | Tone | Stars |
|---|---:|---:|---:|
| Turtle Beach | 32 | -0.29 | -0.43 |
| GoPro | 32 | +0.02 | -0.08 |
| Garmin | 32 | -0.11 | -0.14 |
| Nintendo | 32 | +0.01 | -0.04 |
| Pilot | 32 | -0.05 | +0.30 |
| Brother | 32 | +0.21 | +0.19 |
| Nikon | 32 | -0.02 | -0.05 |
| Spigen | 32 | +0.07 | +0.13 |
| Koss | 32 | +0.23 | +0.12 |
| Roku | 20 | -0.22 | -0.22 |
| Fitbit | 21 | +0.18 | +0.16 |
| Arlo | 19 | -0.27 | -0.27 |
| Logitech (not counted) | 31 | -0.40 | -0.37 |

Every company and quarter is in [data/phase10_results.csv](../data/phase10_results.csv).

## Order of events

- Plan tagged: d6df1f8, commit date 2026-12-16T16:28:51+08:00
- Signals tagged: a1140d7, commit date 2026-12-18T12:35:24+08:00
- sales12.csv added: a27a96c, commit date 2026-12-18T13:17:21+08:00
- fx12.csv added: a27a96c, commit date 2026-12-18T13:17:21+08:00
- phase10-prereg first seen by GitHub: not available from GitHub's event log (needs the gh CLI or GITHUB_TOKEN; kept about 90 days)
- phase10-signals first seen by GitHub: not available from GitHub's event log (needs the gh CLI or GITHUB_TOKEN; kept about 90 days)
