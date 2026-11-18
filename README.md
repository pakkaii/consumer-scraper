# Amazon review tone signal

Turns one company's Amazon US customer reviews into a quarterly tone signal and tests whether that signal leads the company's reported revenue. First company: Logitech (LOGI). The full brief is in `BUILD_PROMPT.md`.

**Status:** Phase 0 (setup) is built and the key check passes with a real key. Phases 1 to 8 are not started.

## Setup

You need Python 3.12 or later, git, and [uv](https://docs.astral.sh/uv/getting-started/installation/) (a tool that creates the project's private Python environment and runs commands inside it). All three are already installed on the computer this was built on.

1. Open a terminal in this folder (in File Explorer, right-click the folder and choose "Open in Terminal") and install the project's dependencies:

   ```powershell
   uv sync
   ```

2. Create a Vercel account, buy US$5 of AI Gateway credits, switch auto top-up off and create a key with a US$5 budget. The click-by-click steps are in [docs/phase0_setup.md](docs/phase0_setup.md), section 4.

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
uv run python -m tone_signal.storefront
```

```powershell
uv run python -m tone_signal.catalogue
```

The storefront step opens a browser window on your screen and browses Amazon's store pages slowly. It stops by itself if Amazon shows a CAPTCHA or block page. The results and the list of gaps are in [docs/phase1_catalogue.md](docs/phase1_catalogue.md).

## Folder layout

Items marked with a phase number do not exist yet.

```
BUILD_PROMPT.md          the brief
README.md                this file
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
src/tone_signal/
  settings.py            loads config.toml and .env, guards Claude billing
  check_gateway.py       free key check
  download.py            downloads the dataset files into data/raw/
  catalogue_scan.py      (Phase 1) wide net: possibly-Logitech products in the dataset
  review_scan.py         (Phase 1) pulls those products' reviews out of the big files
  storefront.py          (Phase 1) lists products on the live Amazon storefronts; you run it
  catalogue.py           (Phase 1) keep/leave-out rules; writes products.csv and the gap report
  historical.py          (Phase 2) dataset reviews into reviews.csv
  scrape.py              (Phase 3) recent reviews from a signed-in browser
  spend.py               (Phase 4) caps, ledger, dry run
  jev.py                 (Phase 4) one Jev request and its response
  score.py               (Phase 5) scoring runs
  signal.py              (Phase 6) quarterly signal and charts
  backtest.py            (Phase 7) prediction rule and held-out test
  weekly.py              (Phase 8) the weekly update command
tests/                   automated checks, including the "done" checks
data/
  products.csv           one row per parent ASIN
  products_excluded.csv  near-misses left out of the catalogue, with the reason
  interim/               working files rebuilt by the scripts (git-ignored)
  reviews.csv            (Phases 2 and 3)
  scores.csv             (Phase 5)
  ledger.csv             (Phase 4) one row per Jev request
  check_set.csv          (Phase 5) the 50 reviews re-scored every week
  financials/            (Phase 7) revenue, guidance, prices
  raw/                   dataset downloads, about 15 GB (git-ignored)
charts/                  (Phase 6) PNG files
browser_profile/         (Phase 3) saved Amazon sign-in (git-ignored)
logs/                    run logs and scraper checkpoints (git-ignored)
rubric.md                (Phase 5)
rules.md                 (Phase 7) committed before held-out results load
report.md                (Phase 7)
```

## Measured run times and costs

| Step | Run time | Cost |
|---|---|---|
| Phase 0 key check, public catalogue part | under 1 second | US$0 (no key used) |
| Phase 0 key check, with a key | about 2.5 seconds | US$0 (balance US$20 before and after) |

Later phases add their measured figures here.

## Data terms

The review dataset (Amazon Reviews 2023, Hou et al. 2024, arXiv:2403.03952) has no licence and was released for research. Keep this repository private and do not publish review text. Details are in `docs/phase0_setup.md`, section 6.
