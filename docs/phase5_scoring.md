# Phase 5: the full scoring run

Model `typesafe-ai/jev-1.14.0`, rubric `v1-45b0bfc3`. Written by `uv run python -m tone_signal.checks`.

- Reviews scored: 72,000, across 36 fiscal quarters (2,000 to 2,000 a quarter).
- Only about the seller or delivery, so left out of the averages: 595 (0.8%).
- Cut to 4,000 characters before scoring: 111.
- Mean tone of the rest, on the -5 to +5 scale: +1.51.

## Tone against the star rating

Jev never sees the stars, so this is an independent check that tone means what it should. This table and the next leave out the seller-or-delivery reviews, as the averages do.

| Stars | Reviews | Mean tone | Share with tone above zero |
|---|---|---|---|
| 1 | 9,381 | -3.51 | 1% |
| 2 | 5,077 | -2.45 | 4% |
| 3 | 5,795 | -0.85 | 30% |
| 4 | 9,674 | +1.73 | 90% |
| 5 | 41,478 | +3.41 | 99% |

## Reason tags

| Tag | Reviews | Share | Mean tone |
|---|---|---|---|
| defect | 2,270 | 3.2% | -2.63 |
| durability | 8,241 | 11.5% | -1.05 |
| software or connectivity | 9,200 | 12.9% | +0.03 |
| design or comfort | 20,163 | 28.2% | +2.24 |
| performance | 13,963 | 19.6% | +2.03 |
| quality decline | 373 | 0.5% | -2.11 |
| price | 4,493 | 6.3% | +2.64 |
| other | 12,702 | 17.8% | +2.96 |

## How sure Jev was

Confidence runs from 0 to 1. Jev reports it for each answer.

| Answer | Lowest | Lowest 1% below | Lowest 5% below | Median | Below 0.5 |
|---|---|---|---|---|---|
| Tone | 0.00 | 0.41 | 0.60 | 0.85 | 1,225 (1.7%) |
| Reason tag | 0.12 | 0.30 | 0.42 | 0.90 | 7,542 (10.5%) |

## The 100 reviews Jev was least sure of on tone

Tone confidence from 0.00 to 0.13. 43 of them were scored within one level of neutral, and their star ratings are: 21 with 1, 8 with 2, 7 with 3, 2 with 4, 62 with 5.
2 are seller-or-delivery reviews, which never enter an average.
The list ranks on tone confidence only, because tone is what the quarterly signal is built from. Reason tags are the less certain answer (see the table above) and were checked on the 200 ordinary reviews instead.
The list with excerpts is in `data/interim/phase5_low_confidence.md` (git-ignored because it holds review text).

Claude scored 100 of them without seeing Jev's answers or the star ratings:

| Same reason tag | Same seller-only answer | Tone within one level | Tone on the same side | Mean tone gap | Tone correlation |
|---|---|---|---|---|---|
| 82% | 96% | 25% | 91% | 2.00 | 0.70 |

Jev's tone is on average -0.73 against Claude's on these reviews. For comparison, on 200 ordinary reviews the two agreed within one level 96% of the time (see [phase5_agreement.md](phase5_agreement.md)).
Claude's own two readings of these reviews agreed within one level 91% of the time (mean gap 0.59), so the reviews can be read consistently: where Jev reports low confidence, its tone is unreliable, not the review.
Mean tone on these reviews: Jev +0.35, Claude +1.07, and +1.15 if each review had the typical tone for its star rating. Jev pulls its uncertain answers towards the middle of the scale.

## The check set

`data/check_set.csv` holds 50 reviews (10 with 1 stars, 10 with 2 stars, 10 with 3 stars, 10 with 4 stars, 10 with 5 stars), each with Jev's tone and tag as the baseline. It is fixed: the weekly update re-scores these reviews and compares the answers.
Baseline mean tone -0.397; the alarm is a move of more than 0.3 either way.
A move in the mean catches the model reading every review as happier or unhappier. It does not catch the scale stretching or squeezing, because the set is balanced across star ratings and the two ends cancel. The weekly comparison should therefore also report the mean change per review, ignoring direction.
