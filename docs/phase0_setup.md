# Phase 0: setup facts and walkthrough

Everything here was looked up on 2026-11-18 and re-checked by a second, independent pass. Amazon's pages could not be opened by a program, so anything about Amazon comes from search listings or an archived copy and says so. Where something could not be confirmed, it says so.

## Words used in this file

- **Token:** the unit Jev bills in. A token is a piece of a word, roughly four characters of English.
- **10-K, 10-Q, 8-K:** the annual report, the quarterly report and the news filing a US-listed company sends to the SEC. An earnings release is attached to an 8-K as "Exhibit 99.1".
- **EDGAR:** the SEC's public website for those filings.
- **API key:** a long password that lets a program use a paid service on your account.
- **Endpoint:** the web address a program sends its request to.
- **ASIN:** Amazon's ID for a product listing. A "parent ASIN" groups the colour and size variants of one product.

## 1. Logitech's fiscal quarters

Logitech's fiscal year ends on 31 March. Fiscal year 2027 runs from 1 April 2026 to 31 March 2027. The first three quarters are, in the filing's words, "generally thirteen-week periods, each ending on a Friday"; the fourth always ends on 31 March. Filings label the quarters as ending 30 June, 30 September and 31 December, but the real cut-off is the Friday.

- Fiscal-year wording: [FY2026 Form 10-K](https://www.sec.gov/Archives/edgar/data/1032975/000103297526000021/logi-20260331.htm), filed 2026-05-21.
- Real end date of each quarter: stated near the top of each 10-Q, with the prior year's date beside it. Example: the [10-Q for the quarter ended 25 September 2026](https://www.sec.gov/Archives/edgar/data/1032975/000103297526000063/logi-20260930.htm). All of them are in [EDGAR's list of Logitech 10-Qs](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0001032975&type=10-Q&dateb=&owner=include&count=40).
- Company record (SEC ID 0001032975, fiscal year end 0331): [EDGAR submissions file](https://data.sec.gov/submissions/CIK0001032975.json).

| Fiscal year | Q1 ends | Q2 ends | Q3 ends | Q4 ends |
|---|---|---|---|---|
| FY2015 | 2014-06-27 (derived) | 2014-09-26 | 2014-12-26 (derived) | 2015-03-31 |
| FY2016 | 2015-06-26 | 2015-09-25 | 2015-12-25 | 2016-03-31 |
| FY2017 | 2016-07-01 | 2016-09-30 | 2016-12-30 | 2017-03-31 |
| FY2018 | 2017-06-30 | 2017-09-29 | 2017-12-29 | 2018-03-31 |
| FY2019 | 2018-06-29 | 2018-09-28 | 2018-12-28 | 2019-03-31 |
| FY2020 | 2019-06-28 | 2019-09-27 | 2019-12-27 | 2020-03-31 |
| FY2021 | 2020-06-26 | 2020-09-25 | 2020-12-25 | 2021-03-31 |
| FY2022 | 2021-07-02 | 2021-10-01 | 2021-12-31 | 2022-03-31 |
| FY2023 | 2022-07-01 | 2022-09-30 | 2022-12-30 | 2023-03-31 |
| FY2024 | 2023-06-30 | 2023-09-29 | 2023-12-29 | 2024-03-31 |
| FY2025 | 2024-06-28 | 2024-09-27 | 2024-12-27 | 2025-03-31 |
| FY2026 | 2025-06-27 | 2025-09-26 | 2025-12-26 | 2026-03-31 |
| FY2027 | 2026-06-26 | 2026-09-25 | not yet reported | not yet reported |

That is 50 complete quarters from Q1 FY2015 to Q2 FY2027. The two FY2015 dates marked "derived" are not quoted in a filing; they are 13 weeks either side of the quoted Q2 date. The first and fourth quarters vary in length by a few days, because the year is pinned to 31 March while the quarter ends move with the Fridays.

Other facts needed later:

- Logitech has filed US forms (10-K, 10-Q, 8-K) since 2008, so quarterly revenue is available from EDGAR's data service: [companyfacts file](https://data.sec.gov/api/xbrl/companyfacts/CIK0001032975.json). Revenue sits under three different labels over the years and all three are needed. There is no separate fourth-quarter figure; it is the full year minus the first nine months.
- Some quarters appear twice with different values, because Logitech later restated them. The figure "as first reported" is the earliest-filed one across the three labels.
- Earnings releases usually arrive three to six weeks after the quarter ends. They cannot be picked out by filing type alone: one earnings 8-K is filed under an unusual item code, and two 8-Ks that look like earnings are not (a profit warning on 2023-01-12 that cut the outlook, and the outlook withdrawal on 2025-04-10).
- Release timing changed. Up to October 2024 results came out in the US evening before the EDGAR filing date. From January 2025 they come out just after the US market closes (about 4:10 pm Eastern) on the filing date. The share-price step in Phase 7 uses the filing's acceptance time, not its date, to pick the "close before".
- Logitech withdrew its full-year outlook on 2025-04-10. Since then most releases give only a next-quarter outlook; the January 2026 release is the exception, with a full-year FY2026 figure ([Q3 FY2026 release](https://www.sec.gov/Archives/edgar/data/1032975/000103297526000006/exhibit991q3fy26.htm)).

## 2. Logitech's Amazon storefront: not yet confirmed

Amazon refused every automated attempt to open its pages (an error page for plain fetches, and an "Access restricted" page aimed at AI agents in the browser). I did not try to get past it. So the links below come from search-engine listings only, and none has been opened.

- Most likely main store: <https://www.amazon.com/stores/Logitech/page/01EFDE77-7D1A-41D7-9EEA-7C2FA22AB12F>. At least seven other pages are also listed with the bare title "Logitech", so this one is a best guess.
- Logitech G: <https://www.amazon.com/stores/LogitechG/page/0F4BFDF6-CD4A-4A8C-83A2-3104165D740C>. The main store also has its own Logitech G page, so the same product can appear in both stores.
- Logitech for Creators (Blue Yeti, Mevo): <https://www.amazon.com/stores/LogitechforCreators/page/4FCCA640-68DD-4C0F-A38E-D746EB693E8F>
- ASTRO Gaming: <https://www.amazon.com/stores/ASTROGaming/Homepage/page/28E3BA2A-66B6-4B57-B7B7-A268B6C2618A>
- Loupedeck: <https://www.amazon.com/stores/Loupedeck/page/6EE92301-AEF6-4A74-8FBB-1925F2580ED9>
- Jaybird (store title is "JAYBIRD"): <https://www.amazon.com/stores/JAYBIRD/page/04DCAC9B-293C-4B65-98B1-E5B83331CD01>
- Ultimate Ears: no store link for the consumer speakers could be confirmed. A separate "Ultimate Ears Professional" store is listed at <https://www.amazon.com/stores/UltimateEarsProfessional/page/7FE25610-54AA-4171-9AD8-0BD4D7AEE46F>.

**Update 2026-11-18, opened by hand in a normal browser:** the Logitech G address above is confirmed. The Ultimate Ears store is <https://www.amazon.com/stores/page/45EF8D61-7F9E-4098-B52C-3D5162F4A9E0> and shows only in-ear monitors. The main Logitech store address above is confirmed too.

Brands whose sales are inside Logitech's reported revenue, with the date they joined (from Logitech's 10-K filings and press releases): Ultimate Ears (announced 14 August 2008), Jaybird (20 April 2016; Logitech decided to discontinue it in late 2021), Saitek (15 September 2016), ASTRO Gaming (11 August 2017), Blue Microphones (21 August 2018), Streamlabs (31 October 2019, software), Mevo (17 February 2021), Loupedeck (18 July 2023).

Listings to leave out: "(Renewed)" refurbished units sold through Amazon Renewed, third-party accessories titled "for Logitech", the unrelated Japanese company Logitec, and an unrelated "StreamLabs®" water-monitor store.

Two facts that limit what Amazon US reviews can say about total revenue: the United States was 33% of Logitech's FY2026 sales, and management says about 60% of sales are to consumers ([FY2026 10-K](https://www.sec.gov/Archives/edgar/data/1032975/000103297526000021/logi-20260331.htm) for the US share; the consumer share is from investor-event remarks, not the 10-K).

## 3. Accounts and keys you need

| What | Needed for | Key or secret? | Cost |
|---|---|---|---|
| Vercel account (Hobby plan) with a payment card | Jev scoring | `AI_GATEWAY_API_KEY`, stored in `.env` | US$5 of credits |
| Amazon account (your existing one) | Phase 3 sign-in | None. You sign in by hand in the browser window | Free |
| Claude Max plan (you have it) | Building, and the Claude comparison scores | None. There must be **no** `ANTHROPIC_API_KEY` | Your plan |
| SEC EDGAR | Revenue and earnings releases | No account. SEC asks for a contact name and email in each request | Free |
| Dataset (UCSD / Hugging Face) | Historical reviews | None | Free, about 15 GB of downloads |
| Yahoo Finance | Share prices | None | Free |

No GitHub account is needed. The repository stays on this computer.

## 4. Vercel walkthrough

**Does the free credit cover Jev? No.** Vercel's model list marks all three Jev entries as not eligible for the free credit, so a request without purchased credits is refused. You need to buy US$5. Sources: [model list](https://vercel.com/ai-gateway/models?q=typesafe), [pricing page](https://vercel.com/docs/ai-gateway/pricing).

US$5 goes a long way. Jev costs US$0.042 per million input tokens and nothing for output ([Jev 1.14.0 model page](https://vercel.com/ai-gateway/models/jev-1.14.0)). Vercel's own sample request used 282 tokens and cost US$0.0000118. My guess, before anything is measured, is 300 to 1,500 tokens per review, which would put 100,000 reviews at US$1.30 to US$6.30. Phase 4 measures the real figure.

Steps:

1. **Create the account.** Go to <https://vercel.com/signup> and sign up with email (Vercel sends a six-digit code) or Google. Choose the free Hobby plan if asked.
2. **Buy US$5 of credits.** In the dashboard's left menu open **AI Gateway**. Click the **balance button** at the top right, choose US$5, click **Continue to Payment**, choose or add a payment card, then **Confirm and Pay**. Vercel's docs do not say where else a card can be added, which card types are accepted, or how much the card-processing fee is. Some users report that debit cards are refused, so use a credit card if you can. If the dialog does not offer US$5, stop and tell me the smallest amount it offers.
3. **Check auto top-up is off.** Click the balance button at the top right again. Find **Auto-reload** and click **Change**. It should already be off. Leave it off and save.
4. **Create the key with a budget.** Open **AI Gateway > API Keys** and click **Create key** (some pages call it "Create API Key"). Name it `tone-signal`. Switch on the budget option (it may be labelled "Spend Quota"), enter **5** dollars, and choose the refresh period that **never resets**. Create the key and copy it. Vercel shows it only once.
5. **Store the key.** Run the two commands below in a terminal opened in this project folder. The first makes your private `.env` file; the second opens it in Notepad. Paste the key directly after `AI_GATEWAY_API_KEY=`, on the same line, and save. Do not paste the key into this chat.

   ```powershell
   Copy-Item .env.example .env
   ```

   ```powershell
   notepad .env
   ```

6. **Test it.**

   ```powershell
   uv run python -m tone_signal.check_gateway
   ```

   The check looks up your balance and whether Jev is available to your account. It sends no scoring request, and Vercel's docs list no charge for these lookups. A pass ends with the line `All checks passed. No scoring request was sent.`
7. **Tell me three things:** that Auto-reload shows as off, that the key shows a US$5 budget that never resets, and the output of the check (it never contains the key). I will ask you to confirm the first two again before the first paid request in Phase 4.

**What happened on 2026-11-18:** the dialog's smallest purchase was US$20, so the balance is US$20. The key budget is US$5 with no refresh, and Auto-reload is off. The key check passed: key accepted, balance US$20, nothing used, Jev available to the account.

Three things to know about these controls ([budgets](https://vercel.com/docs/ai-gateway/observability-and-spend/budgets), [FAQ](https://vercel.com/docs/ai-gateway/faq)):

- The key budget is a soft limit. The request that crosses it still completes, and a new budget can take a few minutes to apply.
- With auto-reload off, the US$5 balance is close to a hard ceiling: requests are refused once there is no positive balance. Vercel's docs do not say whether the last request can take the balance slightly below zero.
- Buying credits ends the free tier for the account, and purchased credits expire after one year.

Where to read actual spend later: **AI Gateway > Overview** has a Spend chart, and the **Logs** tab shows cost per request about 90 seconds after it happens.

## 5. How Jev is called

- Model name: `typesafe-ai/jev-1.14.0`. The gateway accepts this pinned version, so scores stay comparable over time ([public catalogue](https://ai-gateway.vercel.sh/v1/models)).
- Endpoint: `https://ai-gateway.vercel.sh/v1/decisions`. Jev does not answer on the usual chat endpoint ([Decision API](https://vercel.com/docs/ai-gateway/sdks-and-apis/openai-decisions)).
- A request carries the review as `input` and a list of `questions`. The three question types are `score`, `choice` and `predicate`. "Predicate" is the yes/no type that TypeSafe's own interface calls Noul.
- The response carries one answer per question, the token count and the cost. Score and choice answers include a confidence when Jev returns one. The yes/no answer has no confidence; it carries the probability of "yes" instead. A question Jev declines comes back marked as a refusal.
- **A Score question allows at most 10 levels**, so the planned eleven levels from -5 to +5 will be rejected. See ASSUMPTIONS.md A1 for the proposed fix.
- Error replies the scorer will treat as "stop and tell you":
  - **402**: the balance is used up, or the key's budget is.
  - **403**: the account may not use the model. On a Hobby account that means no payment card on file or no purchased credits. "No providers available" is the same kind of block on paid team plans.
  - **429** means "too many requests, slow down" and is retried within the retry limit.

## 6. Dataset usage terms

Amazon Reviews 2023 has **no licence**. The Hugging Face card has no licence field, the project site and paper state no terms, and the maintainer's only statement is that the lab cannot assign a licence and released the data "primarily for research purposes" ([licence discussion](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/discussions/1), [paper](https://arxiv.org/abs/2403.03952)).

| Use | What the terms say |
|---|---|
| Private research on your own computer | Matches the stated purpose |
| Publishing totals and averages | Not addressed. Cite Hou et al. 2024 |
| Putting review text in a public repository | Nothing permits it. Treat as not allowed |
| Commercial or trading use | Not granted by the lab; Amazon's own site terms allow only personal, non-commercial use |

The Amazon terms were read from an archive.org copy saved on 3 November 2026 (dated "Last updated: August 14, 2026"), because Amazon's live page blocks automated reading.

Practical consequences: keep this repository private, and do not store the dataset's raw reviewer IDs (they appear to be real Amazon identifiers).

Data-quality facts that affect the plan:

- The dataset thins out sharply before its end. Electronics has about 420,000 reviews a month in early 2023, then 257,000 in April, 96,000 in June, 81,000 in July, 57,000 in August and 3,800 in September.
- Reviews were collected by sampling reviewers, not products, so any product may be missing some of its reviews.
- About a quarter of reviewed products have no description record at all (48.19 million reviewed items, 35.39 million with one), and the brand field was filled in about 78% of a sample. Matching by brand will therefore miss some Logitech products; Phase 1 lists them as a gap.
- The raw files contain repeats. About 1% of rows in the one file checked share the same reviewer, product and timestamp, so they collapse into one review under the planned review key. Phase 2 reports how many.
