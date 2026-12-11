"""Lead-scoring models with a time-based split, calibration, gains and permutation importance."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

CAT = ["source", "industry", "seniority", "region"]
NUM = ["employees_log", "free_email", "page_views", "pricing_visits", "emails_opened", "email_clicks", "webinar_attended",
       "content_downloads", "demo_requested", "trial_signup", "days_since_last_visit", "click_rate", "engagement_index"]


def features(df: pd.DataFrame) -> pd.DataFrame:
    X = df[CAT].copy()
    X["employees_log"] = np.log(df["employees"])
    for c in NUM[1:11]:
        X[c] = df[c]
    X["click_rate"] = df["email_clicks"] / df["emails_opened"].clip(lower=1)
    X["engagement_index"] = (np.minimum(df["page_views"], 25) + 3 * df["pricing_visits"] + 2 * df["email_clicks"]
                             + 4 * df["webinar_attended"] + 8 * df["demo_requested"] + 5 * df["trial_signup"])
    return X[CAT + NUM]


def _pre(scale: bool):
    return ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), CAT),
                              ("num", StandardScaler() if scale else "passthrough", NUM)])


def make(kind: str):
    if kind == "logistic":
        return Pipeline([("pre", _pre(True)), ("m", LogisticRegression(max_iter=3000, C=0.5))])
    if kind == "random_forest":
        return Pipeline([("pre", _pre(False)), ("m", RandomForestClassifier(n_estimators=300, min_samples_leaf=20, n_jobs=-1, random_state=0))])
    if kind == "gradient_boosting":
        base = Pipeline([("pre", _pre(False)), ("m", HistGradientBoostingClassifier(max_iter=250, learning_rate=0.05, max_leaf_nodes=15, l2_regularization=1.0, random_state=0))])
        return CalibratedClassifierCV(base, method="isotonic", cv=4)
    raise ValueError(kind)


def split(leads: pd.DataFrame, frac: float = 0.8):
    known = leads[leads["converted"] >= 0].sort_values("created_at")
    cut = int(len(known) * frac)
    return known.iloc[:cut], known.iloc[cut:], leads[leads["converted"] < 0]


def metrics(y, p) -> dict:
    order = np.argsort(-p)
    k = max(1, len(p) // 10)
    cum = np.cumsum(y[order]) / y.sum()
    xs = np.linspace(0.05, 1, 20)
    return {"auc": round(float(roc_auc_score(y, p)), 3), "pr_auc": round(float(average_precision_score(y, p)), 3),
            "brier": round(float(brier_score_loss(y, p)), 4) if p.max() <= 1 and p.min() >= 0 else None, "precision_top10": round(float(y[order[:k]].mean()), 3),
            "lift_top10": round(float(y[order[:k]].mean() / y.mean()), 2),
            "gains": [round(float(cum[int(x * len(p)) - 1]), 3) for x in xs]}


BANDS = [("A", 0.85), ("B", 0.60), ("C", 0.30), ("D", 0.0)]
SLA = {"A": "Call within 1 hour; AE joins", "B": "SDR call same day", "C": "Nurture email sequence", "D": "Marketing nurture only"}


def band(score_pct: np.ndarray) -> np.ndarray:
    out = np.full(len(score_pct), "D", dtype=object)
    for b, t in reversed(BANDS):
        out[score_pct >= t] = b
    return out


def importance(model, X: pd.DataFrame, y, n_repeats: int = 5) -> pd.Series:
    r = permutation_importance(model, X, y, scoring="roc_auc", n_repeats=n_repeats, random_state=0, n_jobs=1)
    return pd.Series(r.importances_mean, index=X.columns).sort_values(ascending=False)
