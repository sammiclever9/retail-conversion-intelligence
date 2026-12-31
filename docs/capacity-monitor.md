# Capacity and probability monitoring

A manager has time to review a fixed number of completed visits. The question is not how many sales a campaign would create. It is how many historical purchasing sessions the team's review list would contain, what share of purchases the list would miss, and how trustworthy the displayed probabilities were in each month.

## What is fixed

The source is the same checksummed UCI file as V1. The model, feature allowlist, training months, October sigmoid adjustment and October operating cutoff are unchanged. The monitor and original study call the same fitting routine. The monitor does not select a model, adjust any coefficients, change a cutoff, fit a transform to November or December, or search the tested budgets for an optimum. October is a calibration reference, not held-out evidence. The two monitored months are the original test set, not a second test set. See the [model card](model-card.md) for features, timing limitations and source exclusions.

## How the two policies work

The original policy reviews every session at or above the October score cutoff of 0.232682. Workload can rise or fall. The capacity policy ranks a whole month's completed sessions by their October-adjusted score, takes the first 50, 100, 250 or 500, and stops. These are illustrative workload scenarios, not staffing forecasts. Exact score ties are resolved by a deterministic hash of the source row's zero-based position in the pinned CSV, with the row position as the final tiebreak. Neither the outcome nor other future information determines the order. Positions are bookkeeping keys, not visitor IDs. They are never published in the exhibit.

For a month with N sessions, M purchases and a capacity of k, the same-budget random reference is a uniform sample of k distinct sessions. Its expected number of purchases is k*M/N. The middle 95% range uses the 2.5th and 97.5th percentiles of the exact hypergeometric distribution. With discrete counts its coverage can exceed 95%. This range describes variation across random lists from this *specific* month. It is not a confidence interval for model performance, a future sales forecast or an estimate of treatment effect. The count can be fractional in expectation even though a realized list contains a whole number of buyers.

| Period | Sessions | Purchases | Ranked buyers / 100 | Random expected / 100 (central 95% range) | Ranked precision | Ranked recall |
|---|---:|---:|---:|---:|---:|---:|
| November | 2,998 | 760 | 47 | 25.35 (17 to 34) | 47.0% | 6.2% |
| December | 1,727 | 216 | 25 | 12.51 (7 to 19) | 25.0% | 11.6% |

November yielded more buyers per 100 reviews but covered less of the buying population: 47 of 760 versus 25 of 216. At the unchanged cutoff, November required 673 reviews to find 283 buyers; December required 294 reviews to find 74. The cutoff is reported separately: it did not spend the same number of reviews as the ranked and random lists.

## Probability calibration and distribution shift

Compare the observed purchase count with the sum of adjusted probabilities (the expected count). The rate gap is observed prevalence minus the mean adjusted probability, in percentage points. November had 760 purchases against 612.25 expected (+4.93 points); December had 216 against 345.30 expected (-7.49 points). Opposite errors partly cancel if the months are pooled. Brier error, the mean of squared probability errors, uses the actual outcome for every session. It was 0.18338 before the October adjustment and 0.18347 after in November; December values were 0.10441 and 0.11092. Compare raw versus adjusted *within* a month. Brier error is also sensitive to prevalence, so the smaller December value does not establish better calibration.

We define five score bands from the 20th, 40th, 60th and 80th percentiles of the October scores using the higher order statistic. Lower boundaries are inclusive. Only the last band includes its upper limit. Ties stay together, so counts need not be identical. Each test month uses these same bands. The reliability table shows session count, mean estimated probability, observed purchase fraction and the 95% Wilson score interval for that fraction. The intervals are descriptive, assume independent sessions and do not cover model estimation uncertainty or simultaneous conclusions across bands. The source does not supply a visitor key to check clustering.

The score distribution can change without a meaningful change in its mean. The two-sample KS distance is the **largest absolute difference between cumulative proportions** across all score cut points; no p-value or alarm threshold is used. Against October (549 sessions), the distance was 0.096 in November and 0.133 in December. For December the largest gap was near 0.184: 29.2% of December scores versus 15.8% of October scores lay at or below the exact cut point. This says nothing about why traffic changed. The drift file includes score percentiles and sample sizes for context.

## Reproduce and inspect

Run `python run.py` in the pinned environment to rebuild the study, charts and all three offline pages. To rebuild the monitor alone, use `python -m src.monitor_present`. All new data files are aggregate:

| File under `output/monitor/` | Grain | Contents |
|---|---|---|
| `capacity.csv` | Held-out month and budget (8 rows) | Ranked and random counts, missed buyers, precision, recall and ratio of ranked to expected random buyer counts. |
| `monthly.csv` | Reference or held-out month (3 rows) | Session and purchase counts, prevalence, forecast sum and mean, rate gap, Brier error and fixed-cutoff results. |
| `reliability.csv` | Month and reference band (15 rows) | Numeric band boundaries, counts, observed rate, mean probability and 95% Wilson interval. |
| `drift.csv` | Month versus October (3 rows) | KS distance, largest-gap score and both cumulative fractions, plus p10, p50 and p90. The October self-comparison is a zero-distance check. |

Before an operational pilot, specify when a review could occur, collect features available by that time, define the actual intervention and its cost, and reserve a genuinely later validation period. To estimate incremental sales, randomize an intervention against a control and measure outcomes. None of these steps was carried out in this retrospective case study.
