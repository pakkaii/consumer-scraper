"""Third test (rules3.md): how often would it pass, and how often by luck?

  uv run python docs/third_test_simulation.py

Simulated data only. The one thing taken from real data is how much Logitech's tone and
star averages move and wobble (data/signal.csv, data/reviews.csv). No revenue is used.
"""
import csv
import statistics as st

import numpy as np

RUNS, SHUFFLES, MARK, QUARTERS = 4000, 1999, 0.02, 32
# Company order: 9 full histories, then Roku, Fitbit, Arlo. Spans are positions in 2015Q2..2023Q1.
SPANS = [(0, 32)] * 9 + [(10, 30), (1, 22), (13, 32)]
# Rough median reviews per quarter: Turtle Beach, GoPro, Garmin Fitness, Nintendo, Pilot, Brother, Nikon, Spigen, Koss, Roku, Fitbit, Arlo
REVIEWS = np.array([1470, 1290, 1560, 7540, 4100, 3600, 1500, 17000, 556, 1400, 1130, 1680.0])
rng = np.random.default_rng(7)
HAVE = np.zeros((12, QUARTERS), bool)
for i, (a, b) in enumerate(SPANS):
    HAVE[i, a:b] = True
SHUFFLE = np.array([rng.permutation(12) for _ in range(SHUFFLES)])


def lag4(z):
    """The project's signal: this quarter minus the mean of the previous four."""
    return z[:, 4:] - sum(z[:, 4 - k:-k] for k in (1, 2, 3, 4)) / 4


def ranks(z):
    """Centred within-quarter ranks scaled to unit length; empty cells are zero. (Simulated values never tie.)"""
    out = np.zeros_like(z)
    for t in range(QUARTERS):
        k = HAVE[:, t]
        r = z[k, t].argsort().argsort().astype(float)
        r -= r.mean()
        out[k, t] = r / np.sqrt((r ** 2).sum())
    return out


def p_value(signal, result):
    x, y = ranks(signal) * np.sqrt(HAVE.sum(0) - 1.0), ranks(result)
    total, size = x @ y.T, (x ** 2) @ (y ** 2).T      # [i, j]: company i's reviews against company j's sales
    score = np.trace(total) / np.sqrt(np.trace(size))
    i = np.arange(12)
    shuffled = total[i, SHUFFLE].sum(1) / np.sqrt(size[i, SHUFFLE].sum(1))
    return (1 + (shuffled >= score).sum()) / (1 + SHUFFLES)


def run(link, noise_to_signal):
    """noise_to_signal: sampling error of one quarter's average over the sd of the true signal, per company."""
    steps = rng.standard_normal((12, QUARTERS + 4))
    level = np.zeros_like(steps)
    level[:, 0] = steps[:, 0]
    for t in range(1, QUARTERS + 4):
        level[:, t] = 0.6 * level[:, t - 1] + 0.8 * steps[:, t]
    true = lag4(level)
    true /= true.std()
    seen = true + lag4(rng.standard_normal((12, QUARTERS + 4)) * noise_to_signal[:, None])
    shock = rng.standard_t(4, (12, QUARTERS + 1)) / np.sqrt(2)
    growth = np.zeros_like(shock)
    growth[:, 0] = shock[:, 0] / 0.6
    for t in range(1, QUARTERS + 1):
        growth[:, t] = 0.8 * growth[:, t - 1] + 0.6 * shock[:, t]
    change = np.diff(growth, axis=1)
    change /= change.std()
    result = (link * true + np.sqrt(1 - link ** 2) * change) * np.exp(rng.normal(0, 0.6, (12, 1)))
    return p_value(seen, result) < MARK


rows = [r for r in csv.DictReader(open("data/signal.csv", encoding="utf-8")) if r["mean_tone"]]
counts = np.array([int(r["reviews_in_mean"]) for r in rows])
tone_sd = float(np.mean([float(r["mean_tone_se"]) for r in rows] * np.sqrt(counts)))
csv.field_size_limit(10 ** 8)
star_sd = st.pstdev(float(r["rating"]) for r in csv.DictReader(open("data/reviews.csv", encoding="utf-8")))


def true_sd(column, sd):
    z = lag4(np.array([[float(r[column]) for r in rows]]))[0]
    return float(np.sqrt(max(z.var(ddof=1) - 1.25 * sd ** 2 / counts.mean(), 1e-9)))


tone_true, star_true = true_sd("mean_tone", tone_sd), true_sd("mean_rating", star_sd)
print(f"single-review sd: tone {tone_sd:.2f}, stars {star_sd:.2f}; true signal sd: tone {tone_true:.3f}, stars {star_true:.3f}")
print("company-quarters", HAVE.sum())
for share, label in ((1.0, "moves as much as Logitech's"), (0.5, "moves half as much")):
    for name, noise in (("tone, 250 reviews", np.full(12, tone_sd / np.sqrt(250) / tone_true)),
                        ("tone, 500 reviews", np.full(12, tone_sd / np.sqrt(500) / tone_true)),
                        ("stars, all reviews", star_sd / np.sqrt(REVIEWS) / star_true)):
        cells = [f"{link:.1f}: {100 * np.mean([run(link, noise / share) for _ in range(RUNS)]):.1f}%" for link in (0, .1, .2, .3)]
        print(f"{label} | {name} | " + " | ".join(cells), flush=True)
