"""Regression and decision-policy checks for the V1.1 aggregate release."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from src.monitor import BUDGETS, PERIODS, capacity, cohort_inputs, ranked_ids, run, wilson, ROOT


class ReviewPolicyTest(unittest.TestCase):
    def test_tied_rank_is_stable_and_label_free(self):
        scores, ids = np.array([.3,.9,.9,.9,.1]), np.array([9,5,7,4,1])
        base = ranked_ids(scores, ids)
        self.assertTrue(np.all(np.diff(scores[base]) <= 0))
        idx = np.array([4,1,3,0,2])
        np.testing.assert_array_equal(ids[base], ids[idx][ranked_ids(scores[idx],ids[idx])])
        with self.assertRaises(ValueError):
            ranked_ids([0,1],[8,8])

    def test_equal_budget_comparator_and_edges(self):
        y = np.array([1,0,1,0])
        order = np.arange(4)
        mid = capacity(y,order,2)
        self.assertEqual(mid["random_expected"],1)
        self.assertEqual((mid["random_p025"],mid["random_p975"]),(0,2))
        full = capacity(y,order,4)
        self.assertEqual((full["captured"], full["random_p025"], full["random_p975"]),(2,2,2))
        self.assertIsNone(capacity(y,order,0)["precision"])
        self.assertIsNone(capacity(np.zeros(4,dtype=int),order,2)["recall"])
        self.assertIsNone(capacity(np.zeros(4,dtype=int),order,2)["concentration_ratio"])
        for k in [-1,5,1.5]:
            with self.assertRaises(ValueError): capacity(y,order,k)

    def test_early_period_estimator_ignores_holdout_labels(self):
        from src.pipeline import load
        data = load()
        before = cohort_inputs()
        changed = data.copy()
        mask = changed.Month.isin(["Nov","Dec"])
        changed.loc[mask,"Revenue"] = ~changed.loc[mask,"Revenue"]
        with patch("src.monitor.load",return_value=changed): after=cohort_inputs()
        for m in PERIODS:
            for i in (1,2,3): np.testing.assert_array_equal(before[m][i],after[m][i])
        self.assertFalse(np.array_equal(before["Nov"][0],after["Nov"][0]))

    def test_intervals(self):
        self.assertEqual(wilson(0,0),(None,None))
        self.assertEqual(wilson(0,20)[0],0)
        self.assertEqual(wilson(20,20)[1],1)
        lo,hi=wilson(4,10)
        self.assertLess(lo,.4); self.assertGreater(hi,.4)


class ReleaseEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as out:
            cls.tables=run(out)
            for k in cls.tables:
                rebuilt=pd.read_csv(Path(out)/f"{k}.csv")
                public=pd.read_csv(ROOT/"output/monitor"/f"{k}.csv")
                pd.testing.assert_frame_equal(public,rebuilt,rtol=1e-9,atol=1e-10)
        cls.m={r["month"]:r for r in cls.tables["monthly"]}

    def test_source_release_baseline(self):
        v1=json.loads((ROOT/"output/summary.json").read_text())
        self.assertEqual(sum(self.m[m]["cutoff_reviewed"] for m in ("Nov","Dec")),967)
        self.assertEqual(sum(self.m[m]["cutoff_captured"] for m in ("Nov","Dec")),357)
        v=self.m["Nov"]; d=self.m["Dec"]
        self.assertEqual((v["sessions"],v["purchases"],d["sessions"],d["purchases"]),(2998,760,1727,216))
        for i,k in [(1,"brier_raw"),(2,"brier_adjusted")]:
            expected=(v[k]*v["sessions"]+d[k]*d["sessions"])/4725
            self.assertAlmostEqual(expected,v1["metrics"][i]["brier"],10)

    def test_all_budgets_reconcile(self):
        capacity=self.tables["capacity"]
        self.assertEqual(len(capacity),2*len(BUDGETS))
        for r in capacity:
            self.assertEqual(r["reviewed"],r["budget"])
            self.assertEqual(r["captured"]+r["missed"],r["purchases"])
            self.assertEqual(r["captured"]+r["nonbuyers_reviewed"],r["reviewed"])
            self.assertAlmostEqual(r["random_expected"],r["reviewed"]*self.m[r["month"]]["prevalence"])
        self.assertEqual([r["captured"] for r in capacity if r["budget"]==100],[47,25])

    def test_pooling_and_expected_counts(self):
        for m,monthly in self.m.items():
            bands=[b for b in self.tables["reliability"] if b["month"]==m]
            self.assertEqual(len(bands),5)
            self.assertEqual(sum(b["sessions"] for b in bands),monthly["sessions"])
            self.assertEqual(sum(b["purchases"] for b in bands),monthly["purchases"])
            self.assertAlmostEqual(sum(b["sessions"]*b["mean_score"] for b in bands),monthly["expected_purchases"])
            self.assertTrue(all(b["wilson_lo95"]<=b["observed"]<=b["wilson_hi95"] for b in bands))
            self.assertTrue(all(b["sessions"]>1 for b in bands))
            self.assertEqual(bands[-1]["sessions"],monthly["cutoff_reviewed"])

    def test_drift(self):
        ref,nov,dec=self.tables["drift"]
        self.assertEqual(ref["ks_distance"],0)
        for d in (nov,dec):
            self.assertAlmostEqual(abs(d["reference_cdf"]-d["month_cdf"]),d["ks_distance"])
            self.assertTrue(0<=d["p10"]<=d["p50"]<=d["p90"]<=1)
            self.assertEqual(d["reference_n"],549)
        self.assertAlmostEqual(nov["ks_distance"],.0956411743,9)
        self.assertAlmostEqual(dec["ks_distance"],.1333656076,9)

    def test_web_contains_only_public_aggregates(self):
        html=(ROOT/"web/monitor.html").read_text()
        payload=json.loads(html.split("const D=",1)[1].split(";\n",1)[0])
        self.assertEqual(set(payload),{"monthly","capacity","reliability","drift"})
        self.assertEqual({k:len(v) for k,v in payload.items()},
                         {"monthly":3,"capacity":8,"reliability":15,"drift":3})
        for k,rows in payload.items():
            for r in rows:
                self.assertEqual(set(r), set(self.tables[k][0]))
                self.assertFalse(set(r)&{"Revenue","session_id","source_index","row_id","VisitorType"})
