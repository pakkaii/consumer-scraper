# Third test: which filings can be read

Checked on 16 Dec 2026, before any review was scored. Separate helpers opened each document and reported only "readable" or "not readable", never a figure. The full list is in [data/phase10_readable.csv](../data/phase10_readable.csv).

**Result:** all 12 companies stay in, with all 348 tested quarters usable.

**One fallback was used: Arlo is measured on total revenue for every quarter.** Its US line can't be read for 2022 Q3 (the filing labels the whole Americas region "United States") or for 2022 Q4, which depends on it. [rules3.md](../rules3.md) fixed this switch in advance.

## Breaks found while checking

As the rules require, these quarters are scored as normal. They are listed here and not added to the fixed list of flagged quarters.

| Company | Quarters | What was found |
|---|---|---|
| Arlo | 2018 Q4 | The annual report's full-year total does not match the first Q4 release. The release is used. |
| Arlo | 2021 Q1 on | Year-earlier figures were recast. Both figures come from the same document. |
| Brother | 2022 Q2 | The regional split was first published in November 2022, not with the August results. |
| Brother | 2016 Q2 on | Moved to international accounting standards and reorganised its segments in April 2016. |
| Fitbit | 2016 | Moved to a 4-4-5 week calendar; year-earlier quarters were not adjusted, so they end on slightly different dates. |
| GoPro | 2019 Q2 and Q3 | Changed how it assigns revenue to regions and reclassified earlier periods. 2019 Q1 is on the old basis. |
| Koss | 2019 Q3 to 2020 Q2 | Year-earlier column adjusted for an accounting change. |
| Nikon | 2017 Q2 on | Reports switch from Japanese to international accounting standards. |
| Nikon | 2018 Q2 to 2019 Q1 | New revenue accounting, year before not restated. |
| Pilot | 2017 Q1 | Read from the quarterly securities report, because the earnings summary has no segment table. |
| Pilot | 2022 Q1 | New revenue accounting; the filing mentions an effect on Japan only. |
| Spigen | 2022 Q4 | The 2022 annual report corrected 2021 sales, but the nine-month report subtracted from it did not, so the year-earlier quarter mixes two bases. |

## How the older documents were reached

- **Spigen:** the Korean exchange's filing site (KIND). DART asks automated tools to stay out of its document viewer, so it was not used.
- **Pilot, Brother, Nintendo:** their own investor sites.
- **US companies:** SEC filings, and Quartr where it has them.

The helpers saw sales figures on screen while checking. None reported any.
