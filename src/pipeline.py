"""Rebuild the audit, time-separated model evaluation and aggregate BI extracts."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sqlite3
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data/online_shoppers_intention.csv"
URL = "https://archive.ics.uci.edu/static/public/468/online+shoppers+purchasing+intention+dataset.zip"
EXPECTED = "b3055ee355f59134d851d32641183cb4a8b45def7124d2f50442a042f358e0d9"
MONTH = dict(Feb=2, Mar=3, May=5, June=6, Jul=7, Aug=8, Sep=9, Oct=10, Nov=11, Dec=12)
COUNT = ["Administrative", "Informational", "ProductRelated"]
DURATION = [c + "_Duration" for c in COUNT]
CONTEXT = ["OperatingSystems", "Browser", "Region", "TrafficType", "VisitorType", "Weekend"]
COLUMNS = COUNT + DURATION + ["BounceRates", "ExitRates", "PageValues", "SpecialDay", "Month", "Revenue"] + CONTEXT
NUM = ["log_" + c for c in COUNT + DURATION] + ["product_page_share", "SpecialDay"]
SEED = 1438


def verify(data: bytes) -> str:
    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED:
        raise ValueError("UCI source checksum changed; refusing to mix dataset versions.")
    return digest


def load(refresh=False):
    if refresh or not CSV.exists():
        with urllib.request.urlopen(URL, timeout=60) as response:
            content = response.read()
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            raw = archive.read(CSV.name)
        verify(raw)
        CSV.parent.mkdir(parents=True, exist_ok=True)
        CSV.write_bytes(raw)
    raw = CSV.read_bytes()
    verify(raw)
    return pd.read_csv(io.BytesIO(raw))


def validate(d):
    if set(d.columns) != set(COLUMNS) or len(d.columns) != len(COLUMNS):
        raise ValueError("Schema drift: unexpected columns.")
    if d.empty or d.isna().any().any():
        raise ValueError("Empty data or missing fields.")
    for c in ("Weekend", "Revenue"):
        if not pd.api.types.is_bool_dtype(d[c]):
            raise ValueError(f"{c} must be Boolean, not text.")
    if not d.Month.isin(MONTH).all() or not d.VisitorType.isin(["Returning_Visitor", "New_Visitor", "Other"]).all():
        raise ValueError("Unexpected month or visitor category.")
    numeric = COUNT + DURATION + ["PageValues", "SpecialDay", "BounceRates", "ExitRates"] + CONTEXT[:4]
    for c in numeric:
        a = pd.to_numeric(d[c], errors="raise")
        if not np.isfinite(a).all() or a.min() < 0:
            raise ValueError(f"{c} contains invalid values.")
        if c in COUNT + CONTEXT[:4] and not np.equal(a, np.floor(a)).all():
            raise ValueError(f"{c} must contain integer values.")
        if c in CONTEXT[:4] and a.min() < 1:
            raise ValueError(f"{c} codes must be positive.")
    if (d[["BounceRates", "ExitRates", "SpecialDay"]] > 1).any().any():
        raise ValueError("Proportion outside [0, 1].")


def partition(m):
    return np.select([m < 10, m == 10], ["train", "calibration"], default="test")


def features(d):
    # Explicit feature allowlist: never use outcome, month, PageValues, or aggregate bounce/exit rates.
    out = d[CONTEXT].astype(str).copy()
    for c in COUNT + DURATION:
        out["log_" + c] = np.log1p(d[c])
    denom = d[COUNT].sum(axis=1)
    out["product_page_share"] = d.ProductRelated.div(denom.where(denom > 0)).fillna(0)
    out["SpecialDay"] = d.SpecialDay
    return out


def score(y, p):
    return {"average_precision": float(average_precision_score(y, p)),
            "roc_auc": float(roc_auc_score(y, p)), "brier": float(brier_score_loss(y, p))}


def summarize(y, p, threshold):
    y, flags = np.asarray(y, dtype=bool), np.asarray(p) >= threshold
    tp, fp = int((y & flags).sum()), int((~y & flags).sum())
    fn, tn = int((y & ~flags).sum()), int((~y & ~flags).sum())
    n = len(y)
    return dict(threshold=round(float(threshold), 6), sessions=n, purchases=int(y.sum()),
                flagged=tp+fp, tp=tp, fp=fp, fn=fn, tn=tn, flagged_share=(tp+fp)/n,
                precision=tp/(tp+fp) if tp+fp else None, recall=tp/(tp+fn) if tp+fn else None)


def fit_baseline(d, tr, ca):
    """Exact V1 estimator: fit on training months, calibrate on October only."""
    x, y = features(d), d.Revenue.astype(int)
    prep = ColumnTransformer([("num", StandardScaler(), NUM),
                              ("cat", OneHotEncoder(handle_unknown="ignore"), CONTEXT)])
    model = Pipeline([("transform", prep), ("logistic", LogisticRegression(C=1, max_iter=1000, solver="lbfgs"))])
    model.fit(x.loc[tr], y.loc[tr])
    # Separate-month sigmoid recalibration of fitted logits. No tuning with Nov/Dec.
    calib = LogisticRegression(C=1, max_iter=1000)
    calib.fit(model.decision_function(x.loc[ca]).reshape(-1, 1), y.loc[ca])
    def predict(frame):
        return calib.predict_proba(model.decision_function(frame).reshape(-1, 1))[:, 1]
    return x, y, model, predict


def run(refresh=False, out=None):
    d = load(refresh)
    validate(d)
    out = Path(out or ROOT / "output")
    out.mkdir(parents=True, exist_ok=True)
    month = d.Month.map(MONTH)
    part = partition(month)
    tr, ca, te = [part == s for s in ["train", "calibration", "test"]]
    x, y, model, predict = fit_baseline(d, tr, ca)
    cp, pp = predict(x.loc[ca]), predict(x.loc[te])
    raw = model.predict_proba(x.loc[te])[:, 1]
    yt = y.loc[te].to_numpy()
    # Calibrate operating cutoff to ~20% October review capacity before accessing test labels.
    cutoff = float(np.quantile(cp, .80, method="higher"))
    prior = np.full(len(yt), float(y.loc[tr].mean()))
    metrics = [dict(model=k, **score(yt, p)) for k, p in
               [("training_prior", prior), ("logistic_uncalibrated", raw), ("logistic_recalibrated", pp)]]
    pd.DataFrame(metrics).to_csv(out / "model_metrics.csv", index=False)
    rng, sims = np.random.default_rng(SEED), []
    # Ordinary row bootstrap, within fixed held-out period; not model/refit or future-month uncertainty.
    for _ in range(500):
        idx = rng.integers(len(yt), size=len(yt))
        sims.append(score(yt[idx], pp[idx]))
    intervals = {k: [float(v) for v in np.quantile([z[k] for z in sims], [.025, .975])] for k in sims[0]}
    selected = summarize(yt, pp, cutoff)
    warehouse = pd.DataFrame(dict(month_number=month, month=d.Month, partition=part, purchased=y))
    with sqlite3.connect(":memory:") as conn:
        warehouse.to_sql("sessions", conn, index=False)
        monthly = pd.read_sql((ROOT / "sql/monthly.sql").read_text(), conn)
    monthly.to_csv(out / "monthly.csv", index=False)
    if monthly.sessions.sum() != len(d) or monthly.purchases.sum() != int(y.sum()):
        raise AssertionError("SQL mart failed reconciliation.")
    slices = []
    for col in ["Month", "VisitorType", "Weekend"]:
        for label, idx in d.loc[te].groupby(col, sort=True).indices.items():
            sub = summarize(yt[idx], pp[idx], cutoff)
            slices.append(dict(dimension=col, category=str(label), **sub,
                               observed_rate=float(yt[idx].mean()), mean_score=float(pp[idx].mean())))
    pd.DataFrame(slices).to_csv(out / "slices.csv", index=False)
    curves = []
    for lab, mask in [("All test", np.ones(len(yt), dtype=bool)), ("Nov", d.loc[te].Month.eq("Nov").to_numpy()),
                      ("Dec", d.loc[te].Month.eq("Dec").to_numpy())]:
        for t in sorted(set([i / 100 for i in range(0, 101, 5)] + [cutoff])):
            curves.append(dict(period=lab, **summarize(yt[mask], pp[mask], t)))
    pd.DataFrame(curves).to_csv(out / "thresholds.csv", index=False)
    bins = []
    for lo in np.arange(10)/10:
        mask = (pp >= lo) & ((pp < lo + .1) if lo < .9 else (pp <= 1))
        if mask.any():
            bins.append(dict(bin_lower=lo, count=int(mask.sum()), purchases=int(yt[mask].sum()),
                             mean_score=float(pp[mask].mean()), observed_rate=float(yt[mask].mean())))
    if sum(r["count"] for r in bins) != len(yt):
        raise AssertionError("Reliability bins do not reconcile.")
    pd.DataFrame(bins).to_csv(out / "reliability.csv", index=False)
    report = dict(source_sha256=EXPECTED, rows=len(d), purchases=int(y.sum()),
                  exact_duplicate_rows_after_first=int(d.duplicated().sum()), counts=pd.Series(part).value_counts().to_dict(),
                  holdout_prevalence=float(yt.mean()), threshold=cutoff, october_flagged_share=float((cp >= cutoff).mean()),
                  metrics=metrics, percentile_ci95=intervals, operating_point=selected)
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--refresh", action="store_true", help="Re-download the official UCI zip; require exact original checksum.")
    args = ap.parse_args()
    print(json.dumps(run(args.refresh), indent=2))
