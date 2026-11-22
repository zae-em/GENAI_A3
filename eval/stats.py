import math

import numpy as np
from scipy.stats import binomtest, chi2


def bootstrap(values, resamples=10000, seed=1):
    values = np.asarray(values, dtype=float)
    if not len(values):
        return {"mean": None, "ci95": None, "n": 0}
    generator = np.random.default_rng(seed)
    means = np.array([np.mean(generator.choice(values, len(values), replace=True)) for _ in range(resamples)])
    return {"mean": float(values.mean()), "ci95": np.quantile(means, [0.025, 0.975]).tolist(),
            "n": len(values), "resamples": resamples, "seed": seed}

def paired_difference(baseline, candidate, **kwargs):
    return bootstrap(np.asarray(candidate, dtype=float)-np.asarray(baseline, dtype=float), **kwargs)

def mcnemar(baseline, candidate):
    b = sum(bool(a) and not bool(c) for a, c in zip(baseline, candidate, strict=True))
    c = sum(not bool(a) and bool(d) for a, d in zip(baseline, candidate, strict=True))
    return {"baseline_only_correct": b, "candidate_only_correct": c,
            "p_exact_two_sided": float(binomtest(b, b+c, 0.5).pvalue) if b+c else 1.0,
            "interpretation": "exploratory; within-scenario probe dependence is not modeled"}

def main_study_size(differences, delta):
    if delta is None or not 0 < delta < 1:
        raise ValueError("Students must specify the smallest worthwhile difference before pilot runs")
    n = len(differences)
    if n < 2:
        raise ValueError("At least two independent scenarios are required")
    sd = float(np.std(differences, ddof=1))
    sd_upper = sd * math.sqrt((n-1) / float(chi2.ppf(0.20, n-1)))
    raw = ((1.96+0.84)*sd_upper/delta)**2
    return {"pilot_scenarios": n, "sd": sd, "sd_upper": sd_upper, "delta": delta,
            "new_scenarios_raw": raw, "new_scenarios_ceiling": max(2, math.ceil(raw)),
            "alpha": 0.05, "power": 0.80,
            "note": "Approximation from the supplied spec; use new scenarios for the main study"}
