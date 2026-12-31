# Retail Conversion Intelligence

**Explore online:** [Intelligence Hub](https://sammiclever9.github.io/studios/retail-conversion-intelligence/index.html) · [Launch Studio](https://sammiclever9.github.io/studios/retail-conversion-intelligence/studio.html)

**Which completed browsing sessions were more likely to end in a purchase, and does one review cutoff behave consistently month to month?** This independent retail case study turns the original UCI session file into audited SQL totals, a time-separated prediction experiment, and an interactive decision aid. It is not a study of a named retailer or a deployed customer-targeting system.

![Chart of conversion by observed month and precision among flagged November and December sessions](assets/holdout.png)

## Start here

- **Evidence hub:** open [web/index.html](web/index.html) in a browser after downloading the repository.
- **Launch studio:** open [web/studio.html](web/studio.html) to switch the test month and review threshold. Both pages work offline; no hosted services or individual session records are embedded.
- **Analysis handoff:** [model card](docs/model-card.md), [table and KPI dictionary](docs/data-model.md), [Power BI-ready CSVs](output/), [source attribution](data/README.md).
- **Reproduce the study:** see the commands below. The verified raw CSV is bundled, so rerunning requires no data download.

<details>
<summary>Preview the interactive Launch Studio</summary>

![Launch Studio showing default-cutoff precision, recall, counts, and model comparison](assets/studio-preview.png)

</details>

## What the evidence says

| Held-out metric, November and December | Training-prevalence baseline | Raw logistic | October-adjusted logistic |
|---|---:|---:|---:|
| Average precision (higher is better) | 0.207 | 0.342 | 0.342 |
| ROC AUC (higher is better) | 0.500 | 0.705 | 0.705 |
| Brier error (lower is better) | 0.1721 | **0.1545** | 0.1570 |

Of 4,725 held-out sessions, 976 ended in a purchase. A model built without transaction-derived page values ranked sessions better than the constant-score reference (average precision 0.342, fixed-model bootstrap 95% interval 0.321–0.372). October recalibration preserved the order of the scores but **slightly worsened probability error** relative to the unadjusted model. A better ranking is not a guarantee of accurate probability estimates.

The score cutoff intended to flag about one in five October sessions flagged **967 of 4,725** in the holdout. It found **357 of 976 purchases**: precision 36.9%, recall 36.6%. November precision was 42.1%, December precision 25.2%, even though the cutoff did not change. **Recommendation:** monitor observed purchase rates and calibration by month before designing a prospective experiment. A list of buyers is not evidence that contacting them changes their behavior.

## Engineering and validation

1. **Ingest:** verify a pinned SHA-256, enforce the 18-column schema, validate domains, and quantify repeated source rows without erasing legitimate sessions.
2. **Transform:** derive log-transformed counts/durations and product-page share, and fit encoders/scalers on training data only. SQL builds a monthly fact table and reconciles counts to source.
3. **Evaluate:** fit on the available February–September months (7,056 sessions), adjust score scale in October (549), and evaluate once on untouched November–December (4,725).
4. **Deliver:** aggregate CSVs, a chart, and a two-page self-contained web exhibit. The studio exposes both false positives and missed purchases as the cutoff changes.

## Run locally

Python 3.12 is the tested environment. From the repository root:

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
python -m unittest discover -s tests -v
```

Optional source refresh: `python run.py --refresh` retrieves the official UCI ZIP and verifies that the extracted CSV matches the pinned release. If UCI changes the file, the run stops instead of silently mixing versions. Inspect [the actual output JSON](output/summary.json) for full-precision metrics, the operating point, and interval definitions.

Optional browser QA: install Playwright and Chromium (separate test-only dependencies), then run `python tests/browser_smoke.py`. This checks month/threshold interaction, navigation and mobile overflow, and regenerates the dashboard screenshot.

## Teaching prompt

A store manager asks whether flagging 20% of visitors would *generate* more sales. Compare November with December in the studio. Explain the denominators behind precision and recall, why purchase intent is not incremental sales, and what data a randomized trial would need. [Worked discussion](docs/teaching-note.md).

## Data and scope

Source: C. Sakar & Y. Kastro (2018), [Online Shoppers Purchasing Intention Dataset](https://doi.org/10.24432/C5F88Q), UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source CSV unchanged. All transformations, estimates, and exhibits are independent adaptations; no affiliation or endorsement is implied. No employer, applicant, client, or proprietary data were used.
