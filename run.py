"""Train and compare lead-scoring models, score open leads, run the SQL analytics, build the dashboard.

    python run.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

from leadscore import db  # noqa: E402
from leadscore.data import campaign_spend, generate  # noqa: E402
from leadscore.model import SLA, band, features, importance, make, metrics, split  # noqa: E402

NICE = {"demo_requested": "Demo requested", "seniority": "Seniority", "pricing_visits": "Pricing page visits", "source": "Lead source",
        "engagement_index": "Engagement index", "trial_signup": "Trial signup", "days_since_last_visit": "Days since last visit",
        "free_email": "Personal email", "industry": "Industry", "page_views": "Page views", "email_clicks": "Email clicks",
        "webinar_attended": "Webinar attended", "employees_log": "Company size", "click_rate": "Email click rate",
        "content_downloads": "Content downloads", "emails_opened": "Emails opened", "region": "Region"}


def main():
    leads, opps = generate()
    spend = campaign_spend(leads)
    (ROOT / "data").mkdir(exist_ok=True); (ROOT / "results").mkdir(exist_ok=True)
    leads.to_csv(ROOT / "data" / "leads.csv", index=False)
    opps.to_csv(ROOT / "data" / "opportunities.csv", index=False)

    train, test, open_ = split(leads)
    Xtr, ytr, Xte, yte = features(train), train["converted"].to_numpy(), features(test), test["converted"].to_numpy()
    results, models = {}, {}
    for kind in ("logistic", "random_forest", "gradient_boosting"):
        m = make(kind).fit(Xtr, ytr)
        models[kind] = m
        results[kind] = metrics(yte, m.predict_proba(Xte)[:, 1])
    # simple points-based rule score most marketing teams start with
    rule = (np.minimum(test["page_views"], 20) * 1 + test["pricing_visits"] * 10 + test["email_clicks"] * 3 + test["webinar_attended"] * 10
            + test["demo_requested"] * 30 + test["trial_signup"] * 20 + test["seniority"].isin(["C-level", "VP/Director"]) * 15).to_numpy(float)
    results["points_rule"] = metrics(yte, rule)
    # choose the model on a validation slice of the training period, never on the test period
    inner, val = train.iloc[: int(len(train) * 0.8)], train.iloc[int(len(train) * 0.8):]
    val_auc = {k: metrics(val["converted"].to_numpy(), make(k).fit(features(inner), inner["converted"]).predict_proba(features(val))[:, 1])["auc"]
               for k in ("logistic", "random_forest", "gradient_boosting")}
    best = max(val_auc, key=val_auc.get)
    model = models[best]
    imp = importance(model, Xte, yte)

    # score everything; bands are cut on training-score percentiles so they mean the same thing every month
    p_train = model.predict_proba(Xtr)[:, 1]

    def pct(p):
        return np.searchsorted(np.sort(p_train), p) / len(p_train)

    all_scored = []
    for name, part in (("train", train), ("test", test), ("open", open_)):
        p = model.predict_proba(features(part))[:, 1]
        all_scored.append(pd.DataFrame({"lead_id": part["lead_id"], "split": name, "p_convert": np.round(p, 4),
                                        "score": np.round(pct(p) * 100).astype(int), "band": band(pct(p))}))
    scores = pd.concat(all_scored)
    scores["sla"] = scores["band"].map(SLA)
    scores.to_csv(ROOT / "results" / "lead_scores.csv", index=False)

    con = db.load(ROOT / "pipeline.db", leads, opps, spend, scores)
    sql = db.run_all(con, ROOT / "sql" / "analytics.sql")
    for name, df in sql.items():
        df.to_csv(ROOT / "results" / f"sql_{name}.csv", index=False)

    out = {"best_model": best, "validation_auc": val_auc, "train_leads": len(train), "test_leads": len(test), "open_leads": len(open_),
           "test_period": [str(test["created_at"].min().date()), str(test["created_at"].max().date())],
           "base_rate_test": round(float(yte.mean()), 4), "models": results,
           "feature_importance_auc_drop": imp.round(4).to_dict(),
           "band_performance": sql["score_band_performance"].to_dict("records")}
    (ROOT / "results" / "metrics.json").write_text(json.dumps(out, indent=2))
    build_page(out, sql, scores, leads, opps, imp)
    print(json.dumps({k: {m: (v["auc"], v["pr_auc"], v["lift_top10"]) for m, v in out["models"].items()} if k == "models" else out[k]
                      for k in ("best_model", "models", "band_performance")}, indent=1))


def build_page(m, sql, scores, leads, opps, imp):
    best = m["models"][m["best_model"]]
    f = sql["funnel_by_source"]
    roi = sql["campaign_roi"]
    tr = sql["monthly_trend"]
    tr = tr[tr["leads"] >= 0.6 * tr["leads"].median()]  # drop the partial last month
    vel = sql["pipeline_velocity"].set_index("stage")
    bands = sql["score_band_performance"]
    open_hot = scores[(scores["split"] == "open")].merge(leads, on="lead_id").sort_values("p_convert", ascending=False).head(12)
    won = opps[opps["stage"] == "Closed Won"]
    xs = [f"{int(x * 100)}%" for x in np.linspace(0.05, 1, 20)]
    nice = {"logistic": "Logistic regression", "random_forest": "Random forest", "gradient_boosting": "Gradient boosting", "points_rule": "Points rule"}
    data = {
        "title": "AI-Driven Lead Scoring & Sales Pipeline Dashboard",
        "subtitle": "Behavioural + firmographic lead scoring (three models against a points-based rule), score bands with follow-up SLAs, "
                    "and SQL funnel, campaign ROI and pipeline-velocity analytics on a SQLite warehouse. Synthetic data, INR.",
        "kpis": [
            {"label": "Leads analysed", "value": f"{len(leads):,}", "note": f"{m['open_leads']} still open and scored"},
            {"label": "Best model AUC", "value": f"{best['auc']:.3f}", "note": nice[m['best_model']]},
            {"label": "Top-10% precision", "value": f"{best['precision_top10']:.0%}", "note": f"{best['lift_top10']}x the {m['base_rate_test']:.0%} base rate"},
            {"label": "Points rule AUC", "value": f"{m['models']['points_rule']['auc']:.3f}", "note": "the usual starting point"},
            {"label": "Won revenue", "value": f"₹{won['amount'].sum() / 1e7:.2f} Cr", "note": f"{len(won)} deals"},
            {"label": "Lead → opp → close", "value": f"{vel.loc['Closed Won', 'days_lead_to_opp'] + vel.loc['Closed Won', 'days_opp_to_close']:.0f} days", "note": "average for won deals"},
        ],
        "sections": [
            {"id": "gains", "type": "line", "title": "Cumulative gains on held-out leads", "sub": "Share of conversions found when calling the top X% of leads",
             "labels": xs, "format": "pct",
             "series": [{"name": nice[k], "values": v["gains"]} for k, v in m["models"].items()] + [{"name": "Random", "values": [round(x, 3) for x in np.linspace(0.05, 1, 20)], "dash": True}]},
            {"id": "models", "type": "bar", "title": "Model comparison", "sub": f"Time-based split: trained on older leads, tested on {m['test_period'][0]} to {m['test_period'][1]}",
             "labels": ["AUC", "PR-AUC", "Precision @ top 10%"], "format": "pct",
             "series": [{"name": nice[k], "values": [v["auc"], v["pr_auc"], v["precision_top10"]]} for k, v in m["models"].items()]},
            {"id": "bands", "type": "bar", "title": "Actual conversion by score band", "sub": "Bands: A = top 15%, B = next 25%, C = next 30%, D = rest",
             "labels": [f"Band {b}" for b in bands["band"]], "format": "pct", "series": [{"name": "conversion", "values": bands["actual_conversion"].tolist()}]},
            {"id": "importance", "type": "hbar", "title": "What drives conversion", "sub": "Drop in AUC when the feature is shuffled",
             "labels": [NICE.get(k, k) for k in imp.index[:10]], "values": [round(float(v), 3) for v in imp.values[:10]], "labelWidth": 160},
            {"id": "funnel", "type": "bar", "title": "Lead → opportunity rate by source", "format": "pct",
             "labels": f["source"].tolist(), "series": [{"name": "lead to opp", "values": f["lead_to_opp_rate"].tolist()},
                                                         {"name": "opp win rate", "values": f["opp_win_rate"].tolist()}]},
            {"id": "roi", "type": "hbar", "title": "Campaign ROI (won revenue ÷ spend)", "labels": roi["source"].tolist(), "values": roi["roi_multiple"].tolist(),
             "extra": [f"CPL ₹{int(c):,}" for c in roi["cost_per_lead"]], "labelWidth": 130},
            {"id": "trend", "type": "line", "title": "Monthly leads and opportunities", "labels": tr["month"].tolist(),
             "series": [{"name": "Leads", "values": tr["leads"].tolist()}, {"name": "Opportunities", "values": tr["opportunities"].tolist()}]},
            {"id": "velocity", "type": "table", "title": "Pipeline velocity", "sub": "From sql/analytics.sql",
             "columns": [{"key": "stage", "label": "Stage"}, {"key": "deals", "label": "Deals", "num": True}, {"key": "days_lead_to_opp", "label": "Lead → opp (days)", "num": True},
                         {"key": "days_opp_to_close", "label": "Opp → close (days)", "num": True}, {"key": "avg_amount", "label": "Avg amount", "num": True, "format": "inr"}],
             "rows": sql["pipeline_velocity"].fillna("").to_dict("records")},
            {"id": "hot", "type": "table", "span": 2, "title": "Open leads to call now", "sub": "Highest conversion probability among leads whose outcome is not known yet",
             "columns": [{"key": "lead_id", "label": "Lead"}, {"key": "source", "label": "Source"}, {"key": "industry", "label": "Industry"},
                         {"key": "seniority", "label": "Seniority"}, {"key": "employees", "label": "Employees", "num": True},
                         {"key": "pricing_visits", "label": "Pricing visits", "num": True}, {"key": "demo_requested", "label": "Demo req.", "num": True},
                         {"key": "p_convert", "label": "P(convert)", "num": True, "format": "pct"}, {"key": "score", "label": "Score", "num": True},
                         {"key": "band", "label": "Band", "badge": True}, {"key": "sla", "label": "Follow-up SLA"}],
             "rows": open_hot[["lead_id", "source", "industry", "seniority", "employees", "pricing_visits", "demo_requested", "p_convert", "score", "band", "sla"]].to_dict("records")},
        ],
        "footer": "Generated by run.py · Khushal Narsaria",
    }
    (ROOT / "docs" / "data.js").write_text("window.DATA = " + json.dumps(data, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o)) + ";\n")


if __name__ == "__main__":
    main()
