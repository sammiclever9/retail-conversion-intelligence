# Model card: retrospective purchase classification

**Use:** explain how ranking, probability accuracy, and workload differ across periods in one public dataset. **Do not use:** live outreach, ad allocation, identification of specific customers, uplift claims, or clinical/credit/personnel decisions.

### Design fixed before test evaluation

Group the single source year's available records by calendar month. No daily timestamp, year, revenue amount, or synthetic ID is invented. January and April are absent, not zero-traffic periods. Train on February, March, May, June, July, August and September. October serves both as sigmoid-calibration sample and as the unlabeled score distribution from which to fix the review cutoff. November and December are held out entirely (2,998 and 1,727 sessions). The study estimates time transfer *within this dataset*, not performance on a future year or another retailer.

The sole candidate is an L2-regularized logistic regression (C=1). The benchmark assigns every test row the training purchase rate. Numeric predictors are log(1+x) page counts and time by category, product-page share (zero when the denominator is zero), and source holiday proximity. Numeric predictors are standardized on training data. Browser, OS, region, traffic source code, weekend flag, and visitor type are categorical one-hot inputs. New category levels get no active dummy for that variable. No upsampling or outcome-weighting is used: evaluation retains natural prevalence.

**Leakage controls:** the model never sees Revenue, Month, or PageValues as predictors. UCI describes PageValues in relation to completed transactions; without a point-in-time construction contract its historical availability is ambiguous. BounceRates and ExitRates are also excluded because their aggregation window is unspecified. Full-session durations/page totals still require a completed session. No event-time claim is warranted.

Fit a second regularized logistic model to October outcomes using the first model’s logit as its only predictor. Set the cutoff at October's empirical 80th score percentile (higher-order quantile; ties retained). Workload is a target, not a fixed quota: the fraction can shift on future data. Scenario thresholds in the studio are exploratory; they are not used to select a reported best test-set policy.

### Findings and uncertainty

The constant model’s average precision equals the holdout purchase rate, although the probability it assigns is the training purchase rate. Recalibrated average precision is 0.342, ROC AUC 0.705, and Brier 0.1570; respective 95% bootstrap intervals are 0.321–0.372, 0.689–0.722, and 0.1504–0.1635. These are 500 seeded percentile bootstrap replicates of held-out sessions with the fitted model and the combined period held fixed. They are **not** future-month prediction intervals, training uncertainty, uncertainty about an intervention, or a formal guarantee under temporal dependence.

At the October cutoff, 610 flagged sessions did not purchase; 619 purchases were missed. Observed purchase prevalence was 25.4% in November versus 12.5% in December; mean adjusted scores were 20.4% and 20.0% respectively. Ranking success can coexist with month-level under- and overprediction. The 'Other' visitor category had just 84 test sessions and 3 flags; high subgroup precision based on that denominator is unstable. No demographic fairness conclusion is supported.

### Audit and next sensible test

125 full-source rows repeat an earlier row exactly. Identical recorded features need not be duplicate events; UCI's collection design and lack of a session key do not justify deleting them. The month grouping prevents an exact full-row duplicate from straddling partitions, but repeated predictor vectors remain possible. The dataset may be unrepresentative and its encoded fields are not fully documented.

For a live pilot, gather consented, timestamped events, define a prediction moment, reconstruct only fields known then, and run multiple time-based test folds. Test any intervention prospectively with a randomized control group. This project has no revenue or intervention outcome from which to estimate monetary return.
