from pathlib import Path

import numpy as np

from leadscore import db
from leadscore.data import campaign_spend, generate
from leadscore.model import band, features, make, metrics, split

SQL = Path(__file__).resolve().parents[1] / "sql" / "analytics.sql"


def small():
    return generate(n=2500, seed=1)


def test_split_is_chronological_and_open_leads_unlabelled():
    leads, _ = small()
    tr, te, op = split(leads)
    assert tr["created_at"].max() <= te["created_at"].min()
    assert (op["converted"] == -1).all() and len(op) > 0


def test_features_have_no_target_and_no_nans():
    leads, _ = small()
    X = features(leads)
    assert "converted" not in X.columns and not X.isna().any().any()


def test_models_beat_random_and_rank_well():
    leads, _ = small()
    tr, te, _ = split(leads)
    m = make("logistic").fit(features(tr), tr["converted"])
    r = metrics(te["converted"].to_numpy(), m.predict_proba(features(te))[:, 1])
    assert r["auc"] > 0.75 and r["lift_top10"] > 2
    assert r["gains"][-1] == 1.0


def test_bands():
    b = band(np.array([0.99, 0.86, 0.7, 0.4, 0.1]))
    assert list(b) == ["A", "A", "B", "C", "D"]


def test_sql_analytics_run(tmp_path):
    leads, opps = small()
    scores = leads[["lead_id"]].assign(split="test", p_convert=0.5, score=50, band="B")
    con = db.load(tmp_path / "t.db", leads, opps, campaign_spend(leads), scores)
    out = db.run_all(con, SQL)
    assert set(out) == {"funnel_by_source", "campaign_roi", "conversion_by_seniority", "monthly_trend", "pipeline_velocity", "score_band_performance"}
    f = out["funnel_by_source"]
    assert f["leads"].sum() == (leads["converted"] >= 0).sum()
    assert (f["lead_to_opp_rate"].between(0, 1)).all()
    assert out["campaign_roi"]["spend"].gt(0).all()


def test_opportunities_only_from_converted_leads():
    leads, opps = small()
    conv = set(leads.loc[leads["converted"] == 1, "lead_id"])
    assert set(opps["lead_id"]) <= conv
    assert (opps["closed_at"].isna() == (opps["stage"] == "Open")).all()
