# Google Trends downloads (second test)

The owner downloads each file by hand (rules2.md). The first three successful downloads are binding. Each is committed and pushed when it arrives; `trends_manifest.csv` is written after the third.

| File | Downloaded (owner's machine) | SHA-256 | Months | Kind | Notes shown by Google |
|---|---|---|---|---|---|
| pull_1.csv | 2026-11-21 12:14 (+08:00) | 4f4cc2fa3d1351607d60d60c151708ad23d00b75a10e25e2331bfa48c06063d1 | 2004-01 to 2026-10 (274) | topic (confirmed by the owner) | none (confirmed by the owner) |
| pull_2.csv | 2026-11-22 04:40 (+08:00) | d1d3082a43702b1332aa8c6d3b31756edebebc3d4bf3ec436fadc4c3c781b416 | 2004-01 to 2026-10 (274) | topic (same page as download 1) | change:2016-01 change:2017-01 change:2022-01 (reported by the owner) |
| pull_3.csv | 2026-12-18 13:28 (+08:00) | 6b049639fcdfc652c7ef375295b9c9b520c8098a03959cf03fd9c8e2d6315341 | 2004-01 to 2026-10 (274) | topic (same page and column heading as downloads 1 and 2) | change:2016-01 change:2017-01 change:2022-01 (reported by the owner) |

Notes on download 2 (22 Nov 2026):

- The owner reported three notes on the chart, at 1 Jan 2016, 1 Jan 2017 and 1 Jan 2022, each saying Google improved its data collection system.
- The frozen code already flags 2016-01 and 2022-01. The 2017-01 note is new; it goes in the manifest's notes field and adds a "crosses a data change" flag to quarters whose year-over-year comparison spans January 2017. Those are design-period quarters; no held-out quarter (FY2024Q1 to FY2027Q2) is affected.
- Download 1 was recorded as showing no notes. Google attaches these notes to the date range, not to the day of download, so they were probably on the chart then as well and not noticed. This is an inference; the download 1 record is left as the owner confirmed it. The flags are the union across files, so the test is the same either way.
- The file passes the same checks as download 1 (monthly rows, 274 months, whole numbers 0 to 100). Its values differ from download 1 in many months by a few points, which is Google's re-sampling and the reason the rule takes three downloads. No values after 2022 were inspected.

Notes on download 3 (18 Dec 2026):

- The owner reported the same three notes as download 2, at the same dates and with the same wording.
- The file passes the same checks (monthly rows, 274 months, whole numbers 0 to 100) and was copied from the owner's Downloads folder unchanged.
- When the owner attached the file, its full contents, including months after March 2023, were shown to Claude. These are predictor values, not Logitech results; no Logitech revenue for the held-out quarters had been loaded.
- This is the third successful download, so the three are now binding and `trends_manifest.csv` is written.
