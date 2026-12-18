# Second test: results

**Verdict: does not pass (no predictor below 2.5%).**

- idc: 11 of 14; exact chance of at least that by random dealing 9.49%.
- trends: 8 of 14; exact chance of at least that by random dealing 50.00%.
- Free forecast, same change as last quarter: 7 of 14 (exact chance 87.41%).
- Free forecast, comps: 9 of 14 (exact chance 12.59%).
- Free forecast, always slower: 5 of 14 (exact chance 100.00%).
- Free forecast, always faster: 9 of 14 (exact chance 100.00%).
- A coin: expected 7 of 14 (spread ±1.9).
- FY2027 Q1-Q2, after Claude's knowledge (reported, not scored separately): idc 2 of 2; trends 2 of 2.
- Size model, idc (unscored): mean absolute error 4.70 pp against 4.31 pp for 'no change'.
- Size model, trends (unscored): mean absolute error 6.98 pp against 4.31 pp for 'no change'.
- Both predictors agree on 9 of 14; right on 7 of those (unscored).

- `phase9-prereg`: 485c67b, commit date 2026-11-20T23:52:59+08:00; pushed not available from GitHub's event log (needs the gh CLI or GITHUB_TOKEN; kept about 90 days).
- `phase9-predictions`: 2f44285, commit date 2026-12-18T13:30:11+08:00; pushed not available from GitHub's event log (needs the gh CLI or GITHUB_TOKEN; kept about 90 days).
- Held-out revenue first committed: 555308e, commit date 2026-12-18T13:34:51+08:00.

| Quarter | Growth | Change (pp) | Actual | Per-day actual | IDC | Trends | Day-count close call |
|---|---:|---:|---|---|---|---|---|
| FY2024Q1 | -15.98% | +5.96 | faster | faster | faster (hit) | slower (miss) |  |
| FY2024Q2 | -8.00% | +7.98 | faster | faster | faster (hit) | slower (miss) |  |
| FY2024Q3 | -1.14% | +6.86 | faster | faster | faster (hit) | faster (hit) |  |
| FY2024Q4 | +5.35% | +6.49 | faster | faster | faster (hit) | slower (miss) |  |
| FY2025Q1 | +11.67% | +6.31 | faster | faster | faster (hit) | faster (hit) |  |
| FY2025Q2 | +5.58% | -6.09 | slower | slower | slower (hit) | faster (miss) |  |
| FY2025Q3 | +6.76% | +1.17 | faster | faster | faster (hit) | faster (hit) |  |
| FY2025Q4 | -0.11% | -6.87 | slower | slower | faster (miss) | faster (miss) |  |
| FY2026Q1 | +5.47% | +5.58 | faster | faster | faster (hit) | faster (hit) |  |
| FY2026Q2 | +6.27% | +0.81 | faster | slower | faster (hit) | faster (hit) | yes |
| FY2026Q3 | +6.06% | -0.22 | slower | slower | faster (miss) | slower (hit) |  |
| FY2026Q4 | +7.44% | +1.38 | faster | faster | slower (miss) | slower (miss) |  |
| FY2027Q1 | +6.93% | -0.51 | slower | faster | slower (hit) | slower (hit) | yes |
| FY2027Q2 | +2.76% | -4.17 | slower | slower | slower (hit) | slower (hit) |  |
