"""Retrospective review capacity and probability monitoring for V1's fixed specification.

No test outcomes enter fitting, ranking, the chosen cutoff, bins or tie-breaking.
Only aggregate tables leave memory. Run from the repository root with python -m src.monitor.
"""
import hashlib
import json
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
from scipy.stats import hypergeom, ks_2samp

from .pipeline import ROOT, MONTH, fit_baseline, load, partition, validate

BUDGETS = (50, 100, 250, 500)
PERIODS = ("Oct", "Nov", "Dec")
QUANTILES = (.20, .40, .60, .80)
OUT = ROOT / "output/monitor"


def ratio(n, d):
    return float(n / d) if d else None


def wilson(x, n):
    """Two-sided 95% Wilson score interval for a proportion; empty cells are undefined."""
    if not n:
        return None, None
    z = NormalDist().inv_cdf(.975)
    p, z2 = x / n, z*z
    center = (p + z2/(2*n)) / (1 + z2/n)
    half = z * (p*(1-p)/n + z2/(4*n*n))**.5 / (1 + z2/n)
    return (0. if x == 0 else max(0., center-half),
            1. if x == n else min(1., center+half))


def ranked_ids(scores, row_ids):
    """Stable ordering; break exact score ties with a hash of the pinned source row index."""
    scores, row_ids = np.asarray(scores), np.asarray(row_ids)
    if len(row_ids) != len(scores) or len(set(row_ids)) != len(row_ids) or not np.isfinite(scores).all():
        raise ValueError("Scores must be finite and row keys unique.")
    ties = [hashlib.sha256(f"retail-capacity-v1:{i}".encode()).digest() for i in row_ids]
    return np.lexsort((row_ids, np.asarray(ties, dtype="V32"), -scores))


def capacity(y, order, k):
    """Compare the top k to a uniform random sample without replacement of exactly k."""
    y = np.asarray(y, dtype=int)
    n, purchases = len(y), int(y.sum())
    if not isinstance(k, (int, np.integer)) or k < 0 or k > n or not n:
        raise ValueError("Budget must be a whole number from zero to the nonempty cohort size.")
    hits = int(y[order[:k]].sum())
    expect = k*purchases/n
    lo, hi = hypergeom.ppf([.025,.975], n, purchases, k)
    return dict(budget=int(k), reviewed=int(k), purchases=purchases, sessions=n, captured=hits,
                missed=purchases-hits, nonbuyers_reviewed=k-hits, precision=ratio(hits,k),
                recall=ratio(hits,purchases), random_expected=expect, random_p025=int(lo),
                random_p975=int(hi), random_precision=ratio(expect,k), random_recall=ratio(expect,purchases),
                concentration_ratio=ratio(hits,expect))


def cohort_inputs():
    d = load()
    validate(d)
    part = partition(d.Month.map(MONTH))
    x, y, model, calibrated = fit_baseline(d, part=="train", part=="calibration")
    cohorts = {}
    for period in PERIODS:
        mask = d.Month.eq(period)
        cohorts[period] = (y.loc[mask].to_numpy(), model.predict_proba(x.loc[mask])[:,1],
                          calibrated(x.loc[mask]), d.index[mask].to_numpy())
    return cohorts


def monitor_tables():
    cohorts = cohort_inputs()
    ref = cohorts["Oct"][2]
    cutoff = float(np.quantile(ref, .8, method="higher"))
    # Define all bands using October scores only. Identical scores are never split across bands.
    edges = np.r_[0., np.unique(np.quantile(ref, QUANTILES, method="higher")), 1.]
    v1 = json.loads((ROOT / "output/summary.json").read_text())
    if not np.isclose(cutoff, v1["threshold"], atol=1e-9, rtol=0):
        raise AssertionError("October cutoff does not reproduce V1.")
    monthly, policy, bands, drift = [], [], [], []
    for month, (y, raw, p, ids) in cohorts.items():
        n, obs = len(y), int(y.sum())
        order = ranked_ids(p, ids)
        reviewed = p >= cutoff
        tp = int(y[reviewed].sum())
        expected = float(p.sum())
        lower, upper = wilson(obs,n)
        monthly.append(dict(month=month, sessions=n, purchases=obs, prevalence=obs/n,
            prevalence_lo95=lower, prevalence_hi95=upper,
            mean_score=expected/n, expected_purchases=expected, observed_minus_expected=obs-expected,
            gap_pp=100*(obs/n-expected/n), brier_raw=float(np.mean((y-raw)**2)),
            brier_adjusted=float(np.mean((y-p)**2)), cutoff=cutoff, cutoff_reviewed=int(reviewed.sum()),
            cutoff_captured=tp, cutoff_precision=ratio(tp,reviewed.sum()), cutoff_recall=ratio(tp,obs)))
        if month != "Oct":
            for k in BUDGETS:
                policy.append(dict(month=month, **capacity(y, order, k)))
        for j,(lo,hi) in enumerate(zip(edges[:-1],edges[1:])):
            inside = (p>=lo) & ((p<hi) if hi<1 else (p<=hi))
            count, hits = int(inside.sum()), int(y[inside].sum())
            l, u = wilson(hits,count)
            bands.append(dict(month=month, band=j+1, lower=lo, upper=hi, sessions=count, purchases=hits,
                mean_score=ratio(p[inside].sum(),count), observed=ratio(hits,count), wilson_lo95=l, wilson_hi95=u))
        # Descriptive, unbinned KS distance; also expose the point and direction of the largest CDF difference.
        ks = ks_2samp(ref,p, method="asymp")
        at = float(ks.statistic_location)
        drift.append(dict(month=month, reference="Oct", reference_n=len(ref), sessions=n,
            ks_distance=float(ks.statistic), score_at_max_gap=at,
            reference_cdf=float((ref<=at).mean()), month_cdf=float((p<=at).mean()),
            p10=float(np.quantile(p,.10)), p50=float(np.median(p)), p90=float(np.quantile(p,.90))))
    hold = [m for m in monthly if m["month"] != "Oct"]
    expected = v1["operating_point"]
    for fields in [("sessions","sessions"),("purchases","purchases"),("cutoff_reviewed","flagged"),("cutoff_captured","tp")]:
        if sum(m[fields[0]] for m in hold) != expected[fields[1]]:
            raise AssertionError(f"V1 mismatch: {fields[0]}")
    return dict(monthly=monthly, capacity=policy, reliability=bands, drift=drift)


def run(out=OUT):
    tables = monitor_tables()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        pd.DataFrame(rows).to_csv(out / f"{name}.csv", index=False)
    return tables


if __name__ == "__main__":
    run()
