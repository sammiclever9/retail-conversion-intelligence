import unittest
import json
import numpy as np
import pandas as pd
from src.pipeline import ROOT, COUNT, EXPECTED, features, load, partition, summarize, validate, verify


class DataContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = load()

    def test_verified_release(self):
        self.assertEqual(len(self.source), 12330)
        validate(self.source)
        self.assertEqual(self.source.Revenue.sum(), 1908)
        with self.assertRaisesRegex(ValueError, "checksum"):
            verify(b"different release")

    def test_bad_values_rejected(self):
        for field, value in [("Region", 0), ("ProductRelated", -1), ("ExitRates", 1.1), ("Month", "Jan")]:
            bad = self.source.iloc[:6].copy(); bad.loc[0, field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(bad)

    def test_time_split(self):
        self.assertEqual(partition(np.array([2,9,10,11,12])).tolist(), ["train","train","calibration","test","test"])

    def test_leakage_firewall_and_zero_division(self):
        x = self.source.iloc[:8].copy()
        for c in COUNT: x[c] = 0
        before = features(x)
        for c in ["Month","PageValues","BounceRates","ExitRates","Revenue"]: x[c] = "not a feature"
        pd.testing.assert_frame_equal(before,features(x))
        self.assertTrue(before.product_page_share.eq(0).all())

    def test_confusion_edges(self):
        y, p = [True, False, True], [.1,.9,.8]
        self.assertEqual(summarize(y,p,.8)["tp"], 1)
        self.assertEqual(summarize(y,p,.8)["fp"], 1)
        self.assertIsNone(summarize(y,p,1)["precision"])

    def test_checked_outputs(self):
        s=json.loads((ROOT/"output/summary.json").read_text())
        self.assertEqual(s["source_sha256"], EXPECTED)
        m=pd.read_csv(ROOT/"output/monthly.csv")
        self.assertEqual(int(m.sessions.sum()),s["rows"])
        self.assertEqual(m.loc[m.partition.eq("test"),"purchases"].sum(),s["operating_point"]["purchases"])
        cv=pd.read_csv(ROOT/"output/thresholds.csv")
        self.assertTrue((cv.tp+cv.fp+cv.fn+cv.tn).equals(cv.sessions))
        self.assertEqual(len(cv.period.unique()),3)
        for page in ["index","studio"]:
            text=(ROOT / f"web/{page}.html").read_text()
            self.assertNotIn("/*DATA*/",text)
            self.assertIn("<html",text)


if __name__ == "__main__":
    unittest.main()
