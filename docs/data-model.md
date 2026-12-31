# Warehouse and dashboard contract

The bundled source is one row per **recorded session**, with no primary/customer key. The in-memory SQLite staging table `sessions` is a row-preserving projection: month_number (calendar month), month (UCI label), partition (train / calibration / test) and purchased (0/1). [SQL](../sql/monthly.sql) produces the published monthly mart. Source shaping is in [pipeline.py](../src/pipeline.py); it validates column domains and source hash before fitting and reconciles mart counts back to the raw file.

| Extract in output/ | Unique analytical grain | Intended use |
|---|---|---|
| monthly.csv | month_number | Traffic and observed purchase trends; sort month by month_number |
| model_metrics.csv | model | Fixed Nov–Dec model comparison |
| thresholds.csv | period × threshold | Workload and precision–recall tradeoffs; select exactly one period and threshold |
| slices.csv | dimension × category | Default-cutoff audit; select exactly one dimension |
| reliability.csv | distinct occupied score decile (bin_lower) | Predicted/observed rates for test sessions (fixed-width 0.1 bins, not equal-sized groups) |
| summary.json | one run | Data audit, metrics, fixed-model bootstrap intervals and frozen operating point |

**Metric definitions.** Sessions = count of source rows. Purchases = sum of binary Revenue (not dollars). TP/FP = flagged purchasers/nonpurchasers, FN/TN = unflagged purchasers/nonpurchasers. Flagged share = (TP+FP)/sessions; precision = TP/(TP+FP); recall = TP/(TP+FN); purchase rate = purchases/sessions. A zero denominator is blank, not 0. Brier is mean squared probability error; ROC AUC is the pairwise discrimination measure; average precision is the recall-weighted average of successive precision levels (not trapezoidal PR area). Score cutoff values are rounded to six decimals **for display/export**; the analysis uses full precision.

**Power BI or spreadsheet use:** import the CSVs as separate aggregate tables, not transaction tables. Set ratios to decimal/percentage; don't sum rates or connect overlapping populations. For example, on a single selected thresholds period and cutoff, `DIVIDE(SUM(thresholds[tp]), SUM(thresholds[flagged]))` gives precision. “All test” overlaps both individual month rows. Each session occurs in three different dimensions in slices.csv; summing across dimensions triple counts. Reliability bins exclude empty intervals; weight rates by their bin counts. There is no native PBIX deliverable in this release.
