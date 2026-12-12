"""Shared helpers: config loading, ISO weeks, brand detection, CSV IO."""
from __future__ import annotations

import csv
import datetime as dt
import re
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
DATA = ROOT / "data"
SEP = " | "


def load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_brands() -> dict:
    return load_yaml(CONFIG / "brands.yaml")


def load_settings() -> dict:
    return load_yaml(CONFIG / "settings.yaml")


def load_prompts(brand_id: str) -> list[dict]:
    return load_yaml(CONFIG / "prompts" / f"{brand_id}.yaml")["prompts"]


def active_brands(only: str | None = None) -> list[dict]:
    brands = [b for b in load_brands()["brands"] if b.get("active", True)]
    if only:
        brands = [b for b in brands if b["id"] == only]
        if not brands:
            raise SystemExit(f"Unknown or inactive brand: {only}")
    return brands


def iso_week(d: dt.date | dt.datetime | None = None) -> str:
    d = d or dt.datetime.now(dt.timezone.utc)
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def domain_of(url: str) -> str:
    try:
        host = urlparse(url.strip()).netloc.lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def clean_url(url: str) -> str:
    """Strip utm_source=chatgpt.com style tracking so the same page dedupes."""
    url = url.strip()
    url = re.sub(r"([?&])utm_[a-z]+=[^&#]*", r"\1", url)
    url = re.sub(r"[?&]+(#|$)", r"\1", url).replace("?&", "?")
    return url


def _alias_pattern(alias: str, case_sensitive: bool = False) -> re.Pattern:
    return re.compile(r"(?<![\w.])" + re.escape(alias) + r"(?![\w])", 0 if case_sensitive else re.IGNORECASE)


def entity_order(text: str, entity_ids: list[str], entities: dict) -> list[str]:
    """Tracked entities found in text, ordered by first mention."""
    hits = []
    for eid in entity_ids:
        cs = entities[eid].get("case_sensitive", False)
        positions = [m.start() for a in entities[eid]["aliases"] for m in _alias_pattern(a, cs).finditer(text or "")]
        if positions:
            hits.append((min(positions), eid))
    return [eid for _, eid in sorted(hits)]


def match_entity_name(name: str, entities: dict) -> str | None:
    """Map a free-text brand name (e.g. from the baseline log) to an entity id."""
    n = name.strip().lower()
    for eid, e in entities.items():
        if any(n == a.lower() for a in e["aliases"]) or n == e["name"].lower():
            return eid
    return None


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in columns})


def schema_columns(name: str) -> list[str]:
    return [c["name"] for c in load_yaml(DATA / "schema" / f"{name}.yaml")["columns"]]


# Topic tags used across emails, social posts and ads. Edit freely; keep patterns lowercase.
TOPIC_WORDS = {"ApoB": r"\bapo ?b\b", "Lp(a)": r"\blp\(a\)", "hs-CRP": r"hs-?crp|inflammation",
               "HbA1c": r"hba1c|insulin", "kidney/eGFR": r"egfr|kidney", "risk models": r"\bprevent\b|ascvd|risk model|calculator",
               "guidelines": r"guideline", "calcium score": r"calcium (scan|score)|\bcac\b", "medication": r"statin|pcsk9|ezetimibe",
               "nutrition": r"nutrition|eating|diet", "exercise/VO2max": r"vo2|exercise|strength training",
               "family history": r"family history", "Medicare/insurance": r"medicare|insurance|hsa|fsa",
               "LDL/cholesterol": r"\bldl\b|cholesterol", "wearables": r"apple watch|samsung|wearable|\becg\b|heart rate",
               "parents/family": r"parent|grandparent|family|their turn|our turn", "cancer screening": r"galleri|cancer",
               "new drugs/trials": r"inclisiran|pelacarsen|study|trial|fda"}


def tag_topics(text: str) -> list[str]:
    t = (text or "").lower()
    return [name for name, pat in TOPIC_WORDS.items() if re.search(pat, t)]
