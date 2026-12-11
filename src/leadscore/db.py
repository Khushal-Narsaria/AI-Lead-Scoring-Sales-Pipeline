"""Load the funnel into SQLite and run the analytics queries in sql/analytics.sql."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd


def load(path, leads: pd.DataFrame, opps: pd.DataFrame, spend: pd.DataFrame, scores: pd.DataFrame | None = None) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    leads.assign(created_at=leads["created_at"].dt.strftime("%Y-%m-%d")).to_sql("leads", con, if_exists="replace", index=False)
    o = opps.copy()
    for c in ("opened_at", "closed_at"):
        o[c] = o[c].dt.strftime("%Y-%m-%d")
    o.to_sql("opportunities", con, if_exists="replace", index=False)
    spend.to_sql("campaign_spend", con, if_exists="replace", index=False)
    if scores is not None:
        scores.to_sql("lead_scores", con, if_exists="replace", index=False)
    con.execute("CREATE INDEX IF NOT EXISTS ix_opp_lead ON opportunities(lead_id)")
    return con


def queries(sql_file: str | Path) -> dict[str, str]:
    text = Path(sql_file).read_text()
    blocks = re.split(r"^-- name: (\S+)\s*$", text, flags=re.M)
    return {blocks[i]: blocks[i + 1].strip().rstrip(";") for i in range(1, len(blocks), 2)}


def run_all(con: sqlite3.Connection, sql_file: str | Path) -> dict[str, pd.DataFrame]:
    return {name: pd.read_sql_query(q, con) for name, q in queries(sql_file).items()}
