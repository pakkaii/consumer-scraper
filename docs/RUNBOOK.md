# Run-book: building and running the pipeline

The project write-up is the [README](../README.md) and the [full report](REPORT.md). This page is the original working README: setup, the commands for each phase, folder layout, measured run times and the data terms. Its status notes describe the project as of the first test (20 Nov 2026); the later tests are in [REPORT.md](REPORT.md).

Turns one company's Amazon US customer reviews into a quarterly tone signal and tests whether that signal leads the company's reported revenue. First company: Logitech (LOGI). The full brief is in `BUILD_PROMPT.md`.

**Status:**

- Phase 0 (setup), Phase 1 (catalogue, dataset half) and Phase 2 (historical reviews) are built.
- Phase 3 (recent reviews) and Phase 8 (weekly update) are on hold. Amazon refused the automated browser and temporarily locked the account used to test it (ASSUMPTIONS.md A3). The study runs on historical data only for now.
- Phase 4 (Jev walkthrough and 10-review test) and Phase 5 (scoring) are done. An even sample of 72,000 reviews (2,000 from each full fiscal quarter) is scored with an eight-tag rubric: see [docs/phase5_scoring.md](phase5_scoring.md). Claude scored 200 of them as a check ([docs/phase5_agreement.md](phase5_agreement.md)) and the 100 reviews Jev was least sure of. The other 437,848 reviews are not scored.
- Phase 6 (signal) is done: see [docs/phase6_signal.md](phase6_signal.md) and the charts in `charts/`. Phase 7 (test) is done: the findings are in [report.md](../report.md). The prediction rule in [rules.md](../rules.md) was approved on 20 Nov 2026 and pre-registered (git tag `phase7-prereg`). The held-out test is done: see [docs/phase7_results.md](phase7_results.md). A second score against two-year growth was added at the owner's request to soften the pandemic base effect. A second test with free market data ([rules2.md](../rules2.md)) was approved on 20 Nov 2026 and is collecting its predictors.

## Setup

You need Python 3.12 or later, git, and [uv](https://docs.astral.sh/uv/getting-started/installation/) (a tool that creates the project's private Python environment and runs commands inside it). All three are already installed on the computer this was built on.

1. Open a terminal in this folder (in File Explorer, right-click the folder and choose "Open in Terminal") and install the project's dependencies:

   ```powershell
   uv sync
   ```

2. Create a Vercel account, buy AI Gateway credits (the smallest purchase offered was US$20), switch auto top-up off and create a key with a US$5 budget. The click-by-click steps are in [docs/phase0_setup.md](phase0_setup.md), section 4.

3. Copy the key placeholder file, then paste your key into it after `AI_GATEWAY_API_KEY=`:

   ```powershell
   Copy-Item .env.example .env
   ```

   ```powershell
   notepad .env
   ```

   `.env` is git-ignored, so the key never enters the repository.

4. Check the key. This sends no scoring request, and Vercel's docs list no charge for the lookups it makes:

   ```powershell
   uv run python -m tone_signal.check_gateway
   ```

5. Run the tests:

   ```powershell
   uv run pytest
   ```

Claude work in this project runs on a Claude Max plan through Claude Code. Do not set `ANTHROPIC_API_KEY` anywhere: Claude Code would bill that key instead of the plan. The key check above reports it if one is set.

## Phase 1: building the catalogue

Run these in order. The first three are slow and only need to run once.

```powershell
uv run python -m tone_signal.download
```

```powershell
uv run python -m tone_signal.catalogue_scan
```

```powershell
uv run python -m tone_signal.review_scan
```

```powershell
uv run python -m tone_signal.catalogue
```

The results and the list of gaps are in [docs/phase1_catalogue.md](phase1_catalogue.md).

**Do not run `tone_signal.storefront`.** It was meant to list products on the live Amazon stores. Amazon refused it, and a signed-in test ended with a temporary account lock (ASSUMPTIONS.md A3). The file is kept only as a record.

## Phase 2: historical reviews

Needs the Phase 1 commands to have run first.

```powershell
uv run python -m tone_signal.historical
```

It writes `data/reviews.csv` (about 250 MB, kept out of git) and the counts by fiscal quarter in [docs/phase2_reviews.md](phase2_reviews.md).

## Phase 4: scoring with Jev

Every Jev request goes through the spend controls in `src/tone_signal/spend.py`. Always look at the dry run first; it sends nothing.

```powershell
uv run python -m tone_signal.score --sample ten --dry-run
```

The real runs are `--sample one --show-raw` (one review, raw request and reply), `--sample ten` (the 10-review test) and `--limit 200` (the next 200 unscored reviews in the sample plan).

The sample plan is the list of reviews to score: 2,000 from each full fiscal quarter, 72,000 in all (ASSUMPTIONS.md A2c). Build it once with:

```powershell
uv run python -m tone_signal.sample
```

Raising `per_quarter` under `[sample]` in `config.toml` and running that command again adds more reviews without changing the ones already picked. Until one request has succeeded, a real run also needs `--owner-confirmed-settings`, which you add only after checking that Auto-reload is off and the key budget is set in Vercel. Spend is recorded in `data/ledger.csv`, scores in `data/scores.csv`, and the questions asked are in [rubric.md](../rubric.md).

`--all` scores everything left in the sample plan. A run can be stopped at any time and the same command carries on where it stopped. If the computer crashed mid-run, delete `data/score.lock` first.

Phase 6 builds the quarterly signal, its report and the charts from the scores (free, offline):

```powershell
uv run python -m tone_signal.signal
```

Phase 7 scores the rule on the training quarters (free, offline). The `--holdout` run refuses to start until rules.md is approved, committed, tagged `phase7-prereg` and pushed:

```powershell
uv run python -m tone_signal.backtest
```

The unscored guidance and share-price charts are built from the release files in `data/financials/` and the price files in `data/prices/` (free, offline once the prices are downloaded):

```powershell
uv run python -m tone_signal.events
```

After the full run, this writes the summary, the list of lowest-confidence reviews and (once only) the check set:

```powershell
uv run python -m tone_signal.checks
```

## Folder layout

Items marked with a phase number do not exist yet.

```
BUILD_PROMPT.md          the brief
README.md                project landing page (this run-book is docs/RUNBOOK.md)
ASSUMPTIONS.md           open decisions and what was assumed
config.toml              company, marketplace, dates, Jev price, spend caps
.env                     your AI Gateway key (git-ignored; you create it)
.env.example             template for .env
.gitignore               files git must never store (the key, raw downloads)
pyproject.toml           Python dependencies
uv.lock                  exact dependency versions, written by uv
.venv/                   private Python environment made by "uv sync" (git-ignored)
docs/
  phase0_setup.md        confirmed facts with sources, Vercel walkthrough
  phase1_catalogue.md    catalogue results and gaps
  phase2_reviews.md      review counts by fiscal quarter
  phase5_agreement.md    Jev against Claude on the same 200 reviews
  phase5_scoring.md      summary of the full scoring run
  phase6_signal.md       the quarterly signal, quarter by quarter
  phase7_training.md     the rule on the training quarters
  phase7_results.md      the held-out test, all eight quarters
src/tone_signal/
  settings.py            loads config.toml and .env, guards Claude billing
  check_gateway.py       free key check
  download.py            downloads the dataset files into data/raw/
  catalogue_scan.py      (Phase 1) wide net: possibly-Logitech products in the dataset
  review_scan.py         (Phase 1) pulls those products' reviews out of the big files
  storefront.py          (Phase 1) live storefront collector; blocked by Amazon, do not run
  catalogue.py           (Phase 1) keep/leave-out rules; writes products.csv and the gap report
  fiscal.py              turns a date into a fiscal quarter
  historical.py          (Phase 2) dataset reviews into reviews.csv
  scrape.py              (Phase 3, on hold) recent reviews
  sample.py              (Phase 5) picks the reviews to score, evenly by quarter
  compare.py             (Phase 5) Jev against Claude on the same reviews
  checks.py              (Phase 5) run summary, lowest-confidence reviews, the 50-review check set
  spend.py               (Phase 4) caps, ledger, dry run
  jev.py                 (Phase 4) one Jev request and its response
  score.py               (Phase 5) scoring runs
  signal.py              quarterly signal, its report and charts
  backtest.py            prediction rule, its guards and the held-out test
  events.py              unscored guidance and share-price charts at each earnings release
  weekly.py              (Phase 8, on hold) the weekly update command
tests/                   automated checks, including the "done" checks
data/
  products.csv           one row per parent ASIN
  products_excluded.csv  near-misses left out of the catalogue, with the reason
  interim/               working files rebuilt by the scripts (git-ignored)
  reviews.csv            every review, 250 MB (git-ignored)
  review_counts_by_quarter.csv  reviews per fiscal quarter
  scores.csv             one row per scored review (filter to the current model and rubric version)
  sample_plan.csv        the 72,000 reviews chosen for scoring, in scoring order
  claude_scores.csv      Claude's scores for the 200-review check
  claude_low_confidence.csv  Claude's scores for the 100 reviews Jev was least sure of
  ledger.csv             (Phase 4) one row per Jev request
  signal.csv             one row per fiscal quarter: mean tone, counts, tag shares, signal
  check_set.csv          the fixed 50 reviews re-scored every week, with their baseline scores
  backtest_training.csv  the rule quarter by quarter on the training quarters
  backtest_training_two_year.csv  the same for the second score (two-year growth)
  backtest_results.csv   the held-out test quarter by quarter (backtest_results_two_year.csv: second score)
  release_events.csv     each earnings release: price window, LOGI less S&P 500, outlook change
  financials/            revenue.csv (training quarters), revenue_holdout.csv (held-out quarters, loaded after
                         the tag), releases.csv and guidance.csv (earnings releases), quartr_standardized_revenue.csv
                         (cross-check); all read from Quartr
  prices/                LOGI.json and GSPC.json, daily prices from Yahoo Finance, July 2017 to June 2023
  raw/                   dataset downloads, about 15 GB (git-ignored)
charts/                  signal.png, review_counts.png, reason_shares.png, phase7_results.png,
                         phase7_guidance_and_price.png
browser_profile/         (Phase 3) saved Amazon sign-in (git-ignored)
logs/                    run logs and scraper checkpoints (git-ignored)
rubric.md                the questions Jev is asked
rules.md                 the prediction rule, committed and tagged before held-out results load
report.md                the findings, ending with what an expert would notice
```

## Measured run times and costs

| Step | Run time | Cost |
|---|---|---|
| Phase 0 key check, public catalogue part | under 1 second | US$0 (no key used) |
| Phase 0 key check, with a key | about 2.5 seconds | US$0 (balance US$20 before and after) |
| Dataset download (10 files, 15 GB) | about 20 minutes at 15 MB a second | US$0 |
| Metadata scan (4 million products) | about 4 minutes | US$0 |
| Review scan (85 million reviews) | about 10 minutes | US$0 |
| Catalogue build | under 1 minute | US$0 |
| Historical reviews build | about 1 minute | US$0 |
| Jev 10-review test (10 requests, 11,289 tokens) | about 1 second a request | US$0.000474 (Vercel's usage page shows US$0) |
| Scoring stage 1: 10 reviews, eight-tag rubric (12,868 tokens) | about 1 second a request | US$0.000540 (projected US$0.000544) |
| Scoring stage 2: 200 reviews (264,883 tokens) | 1 minute 56 seconds | US$0.011125 (projected US$0.011162) |
| Scoring stage 3: 1,000 reviews (1,320,517 tokens) | 11 minutes 36 seconds (0.7 seconds a request) | US$0.055462 (projected US$0.055604) |
| Scoring, the rest: 70,790 reviews in three sittings (93,194,331 tokens; one request failed and succeeded on retry) | 12 hours 37 minutes (0.64 seconds a request) | US$3.914163 (projected US$3.913714) |
| Whole project so far: 72,011 Jev requests (94,803,888 tokens) | | US$3.981763 by the ledger, matching Vercel's per-request figures exactly |
| Claude check on the same 200, scored twice | about 1 minute | US$0 on the Jev side; about 510,000 tokens of Claude plan usage |
| Claude check on the 100 reviews Jev was least sure of, scored twice, plus a review of the checks script | about 3 minutes | US$0 on the Jev side; about 425,000 tokens of Claude plan usage |
| Summary, low-confidence list and check set (`tone_signal.checks`) | about 5 seconds | US$0 |
| Phase 6 signal, report and three charts (`tone_signal.signal`) | about 5 seconds | US$0 |
| Phase 7 training revenue: 16 earnings releases and 6 annual reports read twice from Quartr by Claude agents | about 3.5 minutes | US$0; about 1,960,000 tokens of Claude plan usage |
| Phase 7 rule proposal: two rounds of independent review | about 8.5 minutes | US$0; about 500,000 tokens of Claude plan usage |
| Phase 7 training run (`tone_signal.backtest`) | under 1 second | US$0 |
| Phase 7 two-year check: computed, then rechecked by two independent Claude agents | about 2 minutes | US$0; about 137,000 tokens of Claude plan usage |
| Phase 7 second-score review: two rounds by independent Claude agents | about 6.5 minutes | US$0; about 433,000 tokens of Claude plan usage |
| Phase 7 held-out revenue: 6 quarterly reports, 2 annual reports and 8 earnings releases read twice from Quartr | about 2.5 minutes | US$0; about 403,000 tokens of Claude plan usage |
| Phase 7 held-out run (`tone_signal.backtest --holdout`) | under 1 second | US$0 |
| Price download: LOGI and S&P 500 daily prices from Yahoo Finance (322 KB) | about 2 seconds | US$0 |
| Guidance and release times: 24 earnings releases read twice from Quartr | about 2.5 minutes | US$0; about 658,000 tokens of Claude plan usage |
| Guidance and price charts (`tone_signal.events`) | about 3 seconds | US$0 |

Later phases add their measured figures here.

## Data terms

The review dataset (Amazon Reviews 2023, Hou et al. 2024, arXiv:2403.03952) has no licence and was released for research. Keep this repository private and do not publish review text. Details are in `docs/phase0_setup.md`, section 6.

The share prices in `data/prices/` come from Yahoo Finance's chart endpoint for personal use. Keep them in the private repository and do not republish them. The filing and earnings-release figures in `data/financials/` were read through the owner's Quartr connection from Logitech's public SEC filings.
