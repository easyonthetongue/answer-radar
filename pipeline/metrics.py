"""Metric definitions shared by the site (web/build.py) and the weekly report. Change a definition here, once."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA, SEP  # noqa: E402

API_ENGINES = {"openai-api", "claude-api"}
UNBRANDED = {"informational", "category", "competitor", "use-case"}


def load_answers() -> pd.DataFrame:
    frames = [pd.read_csv(p, dtype=str, keep_default_na=False) for p in sorted((DATA / "ai-answers").glob("*/*.csv"))]
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["brand_position"] = pd.to_numeric(df["brand_position"], errors="coerce")
    df["unbranded"] = df["prompt_category"].isin(UNBRANDED)
    df["engine_set"] = df["engine"].map(lambda e: "API (GPT + Claude)" if e in API_ENGINES else "Baseline (web UIs)")
    return df


def load_emails() -> pd.DataFrame:
    frames = [pd.read_csv(p, dtype=str, keep_default_na=False) for p in sorted((DATA / "emails").glob("*.csv"))]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def load_site_checks() -> pd.DataFrame:
    frames = [pd.read_csv(p, dtype=str, keep_default_na=False) for p in sorted((DATA / "site-checks").glob("*/*.csv"))]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def ok(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["status"] == "OK"]


def scoreboard(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Per group: runs, mention rate (all / unbranded), citation rate, avg position when mentioned."""
    d = ok(df).copy()
    d["m"] = d["brand_mentioned"].eq("Y")
    d["c"] = d["brand_cited"].eq("Y")
    g = d.groupby(by)
    out = pd.DataFrame({
        "runs": g.size(),
        "mention_rate": g["m"].mean(),
        "unbranded_mention_rate": d[d["unbranded"]].groupby(by)["m"].mean(),
        "citation_rate": g["c"].mean(),
        "avg_position": d[d["m"]].groupby(by)["brand_position"].mean(),
    })
    return out.reset_index()


def share_of_voice(df: pd.DataFrame, by: list[str], unbranded_only: bool = True) -> pd.DataFrame:
    """Share of tracked-entity mentions. One mention per entity per answer."""
    d = ok(df)
    if unbranded_only:
        d = d[d["unbranded"]]
    rows = []
    for _, r in d.iterrows():
        for eid in filter(None, r["entities_mentioned"].split(SEP)):
            rows.append({**{k: r[k] for k in by}, "entity": eid.strip()})
    if not rows:
        return pd.DataFrame(columns=[*by, "entity", "mentions", "share"])
    m = pd.DataFrame(rows).groupby([*by, "entity"]).size().rename("mentions").reset_index()
    m["share"] = m["mentions"] / m.groupby(by)["mentions"].transform("sum")
    return m


def citation_domains(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    d = ok(df)
    rows = [{**{k: r[k] for k in by}, "domain": dom.strip()}
            for _, r in d.iterrows() for dom in filter(None, r["cited_domains"].split(SEP))]
    if not rows:
        return pd.DataFrame(columns=[*by, "domain", "citations"])
    return pd.DataFrame(rows).groupby([*by, "domain"]).size().rename("citations").reset_index()


def _read(pattern: str) -> pd.DataFrame:
    frames = [pd.read_csv(p, dtype=str, keep_default_na=False) for p in sorted(DATA.glob(pattern))]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def load_social_accounts() -> pd.DataFrame:
    return _read("social/accounts.csv")


def load_social_posts() -> pd.DataFrame:
    df = _read("social/posts.csv")
    for c in ["replies", "reposts", "likes", "views"]:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def load_ads() -> pd.DataFrame:
    df = _read("ads/*.csv")
    if "ads_found" in df:
        df["ads_found"] = pd.to_numeric(df["ads_found"], errors="coerce")
    return df
