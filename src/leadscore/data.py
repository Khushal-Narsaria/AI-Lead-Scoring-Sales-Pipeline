"""Synthetic marketing + sales funnel: leads with firmographics and behaviour, the
campaigns that produced them (with spend), and the opportunities that came out of them."""
from __future__ import annotations

import numpy as np
import pandas as pd

SOURCES = {"Organic search": 0.0, "Paid search": 0.0, "LinkedIn ads": 0.0, "Webinar": 0.0, "Referral": 0.0, "Events": 0.0, "Cold outbound": 0.0}
SRC_EFFECT = {"Organic search": 0.2, "Paid search": -0.1, "LinkedIn ads": -0.25, "Webinar": 0.1, "Referral": 0.9, "Events": 0.15, "Cold outbound": -0.6}
CPL = {"Organic search": 400, "Paid search": 1800, "LinkedIn ads": 2600, "Webinar": 900, "Referral": 300, "Events": 3500, "Cold outbound": 1200}
INDUSTRIES = ["SaaS", "Fintech", "E-commerce", "Healthcare", "Manufacturing", "Education", "Logistics"]
IND_EFFECT = {"SaaS": 0.35, "Fintech": 0.25, "E-commerce": 0.1, "Healthcare": 0.0, "Manufacturing": -0.2, "Education": -0.35, "Logistics": 0.05}
REGIONS = ["North India", "South India", "West India", "East India", "International"]
SENIORITY = ["C-level", "VP/Director", "Manager", "Individual contributor", "Student/Other"]
SEN_EFFECT = {"C-level": 0.5, "VP/Director": 0.45, "Manager": 0.15, "Individual contributor": -0.3, "Student/Other": -1.4}


def generate(n: int = 9000, seed: int = 42, start: str = "2025-07-01", months: int = 18) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    t0 = pd.Timestamp(start)
    created = t0 + pd.to_timedelta(rng.integers(0, months * 30, n), "D")
    source = rng.choice(list(SOURCES), n, p=[0.22, 0.18, 0.15, 0.12, 0.08, 0.07, 0.18])
    industry = rng.choice(INDUSTRIES, n)
    seniority = rng.choice(SENIORITY, n, p=[0.08, 0.17, 0.33, 0.32, 0.10])
    employees = (rng.lognormal(4.6, 1.3, n)).astype(int) + 5
    region = rng.choice(REGIONS, n, p=[0.24, 0.30, 0.26, 0.08, 0.12])
    engaged = rng.gamma(1.5, 1.0, n)  # hidden engagement propensity
    page_views = rng.poisson(2 + 4 * engaged)
    pricing_visits = rng.poisson(0.2 + 0.6 * engaged)
    emails_opened = rng.poisson(1 + 2 * engaged)
    email_clicks = rng.binomial(emails_opened, np.clip(0.15 + 0.1 * engaged, 0, 0.9))
    webinar = (rng.random(n) < np.clip(0.08 + 0.08 * engaged + (source == "Webinar") * 0.6, 0, 1)).astype(int)
    content_dl = rng.poisson(0.3 + 0.4 * engaged)
    demo_request = (rng.random(n) < np.clip(0.03 + 0.06 * engaged, 0, 0.6)).astype(int)
    trial = (rng.random(n) < np.clip(0.05 + 0.05 * engaged, 0, 0.6)).astype(int)
    days_since_visit = np.round(rng.exponential(np.clip(20 / (0.5 + engaged), 1, 90))).astype(int)
    free_email = (rng.random(n) < np.where(seniority == "Student/Other", 0.8, 0.15)).astype(int)

    z = (-3.1 + 0.18 * np.minimum(page_views, 25) ** 0.8 + 0.55 * np.minimum(pricing_visits, 4) + 0.12 * email_clicks
         + 0.45 * webinar + 0.2 * np.minimum(content_dl, 3) + 1.5 * demo_request + 0.8 * trial - 0.025 * days_since_visit
         + 0.25 * np.log(employees / 100).clip(-2, 3) - 0.8 * free_email
         + np.vectorize(SRC_EFFECT.get)(source) + np.vectorize(IND_EFFECT.get)(industry) + np.vectorize(SEN_EFFECT.get)(seniority)
         + 0.4 * (demo_request * (seniority == "VP/Director")) + rng.normal(0, 0.7, n))
    converted = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)

    leads = pd.DataFrame({
        "lead_id": [f"LD{i:05d}" for i in range(1, n + 1)], "created_at": created, "source": source, "industry": industry,
        "seniority": seniority, "employees": employees, "region": region, "free_email": free_email,
        "page_views": page_views, "pricing_visits": pricing_visits, "emails_opened": emails_opened, "email_clicks": email_clicks,
        "webinar_attended": webinar, "content_downloads": content_dl, "demo_requested": demo_request, "trial_signup": trial,
        "days_since_last_visit": days_since_visit, "converted": converted,
    }).sort_values("created_at").reset_index(drop=True)
    # the most recent 6 weeks are still open: outcome unknown yet
    cutoff = t0 + pd.Timedelta(days=months * 30 - 42)
    leads.loc[leads["created_at"] > cutoff, "converted"] = -1

    conv = leads[leads["converted"] == 1]
    m = len(conv)
    to_opp = rng.integers(3, 30, m)
    won = rng.random(m) < np.clip(0.35 + 0.1 * (conv["seniority"].isin(["C-level", "VP/Director"])).to_numpy() + 0.1 * conv["demo_requested"].to_numpy(), 0, 0.9)
    cycle = rng.integers(20, 110, m)
    value = np.round(np.clip(rng.lognormal(12.6, 0.6, m) * (conv["employees"].to_numpy() / 200) ** 0.35, 5e4, 5e7), -3)
    opps = pd.DataFrame({
        "opp_id": [f"OP{i:05d}" for i in range(1, m + 1)], "lead_id": conv["lead_id"].to_numpy(),
        "opened_at": conv["created_at"].to_numpy() + pd.to_timedelta(to_opp, "D").to_numpy(),
        "stage": np.where(won, "Closed Won", np.where(rng.random(m) < 0.75, "Closed Lost", "Open")),
        "amount": value,
    })
    opps["closed_at"] = np.where(opps["stage"] == "Open", pd.NaT, opps["opened_at"] + pd.to_timedelta(cycle, "D"))
    opps["closed_at"] = pd.to_datetime(opps["closed_at"])
    return leads, opps


def campaign_spend(leads: pd.DataFrame) -> pd.DataFrame:
    c = leads.groupby("source").size().rename("leads").reset_index()
    c["spend"] = c["source"].map(CPL) * c["leads"]
    return c
