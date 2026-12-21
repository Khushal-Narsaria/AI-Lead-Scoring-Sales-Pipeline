# Lead scoring and sales pipeline

[**Explore pipeline ↗**](https://khushal-narsaria.github.io/lead-scoring.html) · [Run it](#run-it) · [Results](#results) · [Portfolio](https://khushal-narsaria.github.io/)

Start with the conversion chart, then filter the call list. Both views use the same 9,000 synthetic leads, so you can check whether higher scores translate into more opportunities.

![tests](https://github.com/Khushal-Narsaria/AI-Lead-Scoring-Sales-Pipeline/actions/workflows/ci.yml/badge.svg)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)

Predicts which inbound leads will turn into sales opportunities from how they behave (page views, pricing-page visits, email clicks, webinars, demo and trial requests, recency) and who they are (seniority, company size, industry, source). Three machine-learning models are compared with the points-based rule most marketing teams start with. Scores become A-D bands with follow-up SLAs, and a SQLite warehouse answers the funnel, campaign ROI and pipeline-velocity questions in plain SQL.

[![Lead scoring and sales pipeline dashboard](docs/img/dashboard.png)](https://khushal-narsaria.github.io/lead-scoring.html)

## What's inside

| Path | What it does |
| --- | --- |
| `src/leadscore/data.py` | Synthetic funnel: 9,000 leads over 18 months, behaviour and firmographics, campaigns with spend, opportunities with stages and amounts (INR) |
| `src/leadscore/model.py` | Feature engineering, three models, time-based split, metrics (AUC, PR-AUC, Brier, precision and lift at top 10%, cumulative gains), score bands, permutation importance |
| `src/leadscore/db.py` | Loads leads, opportunities, spend and scores into SQLite and runs named queries |
| `sql/analytics.sql` | Funnel by source, campaign ROI, conversion by seniority, monthly trend, pipeline velocity, score-band performance |
| `run.py` | Trains, picks the model on a validation slice, tests, scores open leads, runs the SQL, builds the dashboard |

## Results

Time-based split: trained on older leads, tested on 1,663 leads created 2026-08-02 to 2026-11-11 (base conversion 29.3%). Model family picked on a validation slice of the training period: **Logistic regression**.

| Scorer | AUC | PR-AUC | Precision @ top 10% | Lift @ top 10% |
| --- | --- | --- | --- | --- |
| Logistic regression | 0.865 | 0.752 | 89.8% | 3.07x |
| Random forest | 0.86 | 0.74 | 87.3% | 2.98x |
| Gradient boosting (calibrated) | 0.855 | 0.73 | 87.3% | 2.98x |
| Points-based rule | 0.835 | 0.695 | 84.3% | 2.88x |

**Score bands on the test period** (bands cut on training-score percentiles):

| Band | Leads | Actual conversion | Follow-up SLA |
| --- | --- | --- | --- |
| A | 283 | 78.8% | Call within 1 hour; AE joins |
| B | 402 | 43.0% | SDR call same day |
| C | 480 | 15.4% | Nurture email sequence |
| D | 498 | 3.4% | Marketing nurture only |

**Top drivers** (drop in AUC when shuffled): engagement index (0.110), seniority (0.023), days since last visit (0.020), pricing visits (0.016), demo requested (0.011).

**Campaign ROI** from `sql/analytics.sql`:

| Source | Spend | Won revenue | Cost per lead | ROI |
| --- | --- | --- | --- | --- |
| Referral | ₹2.2 L | ₹3.50 Cr | ₹300 | 155.76x |
| Organic search | ₹8.0 L | ₹8.36 Cr | ₹400 | 104.69x |
| Webinar | ₹10.2 L | ₹4.09 Cr | ₹900 | 40.2x |
| Cold outbound | ₹18.5 L | ₹3.82 Cr | ₹1,200 | 20.67x |
| Paid search | ₹29.8 L | ₹6.08 Cr | ₹1,800 | 20.38x |
| LinkedIn ads | ₹34.3 L | ₹5.65 Cr | ₹2,600 | 16.45x |
| Events | ₹21.1 L | ₹1.99 Cr | ₹3,500 | 9.41x |

## Screenshots

**Cumulative gains:** how many conversions you reach by calling the top X% first

![Gains](docs/img/gains.png)

**Actual conversion by score band**

![Bands](docs/img/bands.png)

**Open leads to call now**

![Hot leads](docs/img/hot.png)

**Campaign ROI**

![ROI](docs/img/roi.png)

## Run it

```bash
pip install -r requirements.txt
python run.py      # writes data/, results/ (metrics, scores, SQL outputs), pipeline.db and docs/data.js
pytest -q
sqlite3 pipeline.db < sql/analytics.sql
```

Open `docs/index.html` for the dashboard.

## Notes

- The split is by time, not random, so the test mimics scoring next month's leads with last month's model.
- The points rule is a strong baseline because the obvious signals (demo request, pricing visits) carry most of the information; the models add the interactions and the negatives (personal email, students, stale visits).
- The data is synthetic; on real CRM exports, replace `data.generate` with a loader that produces the same columns.

## Tech

Python · pandas · scikit-learn · SQLite / SQL · vanilla JS + SVG dashboard
