"""One-off: convert the Grok agent's browser run log (2026-12-12 Empirical audit) to the ai_answers schema.

Baseline engines are the consumer web UIs (chatgpt-web, gemini-web, google-aio; perplexity/grok blocked),
NOT the API engines used from week 2 on. Keep that in mind when comparing weeks.

Rules:
  - Gemini runs whose notes say the answer was localized to Pakistan -> EXCLUDED (not US-geo).
  - NOT RUN rows kept with their reason, so coverage gaps stay visible.
  - Free-text brand names mapped to tracked entity ids; the rest kept in other_brands.

Usage: python pipeline/import_baseline.py data/baseline/empirical_2026-W50_grok_agent_runlog.csv
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import (DATA, SEP, clean_url, domain_of, iso_week, load_brands, load_prompts,  # noqa: E402
                    match_entity_name, schema_columns, write_csv)

ENGINE_MAP = {"ChatGPT": "chatgpt-web", "Gemini": "gemini-web", "Google AI Overviews": "google-aio",
              "Perplexity": "perplexity-web", "Grok": "grok-web"}
# The 8 Gemini runs whose answers were localized to Pakistan, per the audit's merge review (P15/P17 had PK egress
# but US/global answers, so they stay in).
PK_LOCALIZED = {"P12", "P13", "P14", "P16", "P22", "P28", "P29", "P32"}
NYC = re.compile(r"NY(C)?-localized|New York|Manhattan", re.I)


def convert(path: Path, brand_id: str = "empirical-health") -> list[dict]:
    import csv
    cfg = load_brands()
    entities = cfg["entities"]
    brand = next(b for b in cfg["brands"] if b["id"] == brand_id)
    tracked = [brand_id, *brand["competitors"]]
    cats = {p["id"]: p["category"] for p in load_prompts(brand_id)}
    rows = []
    for r in csv.DictReader(open(path, encoding="utf-8")):
        engine = ENGINE_MAP[r["engine"]]
        notes = r["notes"]
        status, reason = "OK", ""
        if r["status"] != "RUN":
            status, reason = "NOT_RUN", r["not_run_reason"]
        elif engine == "gemini-web" and r["prompt_id"] in PK_LOCALIZED:
            status, reason = "EXCLUDED", "Answer localized to Pakistan (browser egress); not a US result"
        geo = "PK" if status == "EXCLUDED" else ("US-New York" if NYC.search(notes) else "US")

        names = [n.strip() for n in r["brands_mentioned"].split("|") if n.strip()]
        ents, others = [], []
        for n in names:
            eid = match_entity_name(n, entities)
            if eid in tracked and eid not in ents:
                ents.append(eid)
            elif not eid:
                others.append(n)
        mentioned = r["empirical_mentioned"] if status == "OK" else ""
        if mentioned == "Y" and brand_id not in ents:
            ents.insert(max(int(r["empirical_position"] or 1) - 1, 0), brand_id)
        urls = [clean_url(u.split(" (")[0]) for u in r["cited_urls"].split(" | ") if u.strip().startswith("http")]
        urls = list(dict.fromkeys(urls))
        rows.append({
            "week": iso_week(__import__("datetime").datetime.fromisoformat(r["run_date_utc"].replace("Z", "+00:00"))),
            "run_date_utc": r["run_date_utc"], "brand": brand_id, "engine": engine, "model": "consumer web UI (logged out)",
            "source": "grok-agent-baseline", "prompt_id": r["prompt_id"], "prompt_category": cats[r["prompt_id"]],
            "prompt_text": r["prompt_text"], "geo": geo, "status": status, "not_run_reason": reason,
            "brand_mentioned": mentioned,
            "brand_position": (ents.index(brand_id) + 1) if mentioned == "Y" else "",
            "entities_mentioned": SEP.join(ents) if status == "OK" else "",
            "other_brands": SEP.join(others) if status == "OK" else "",
            "brand_cited": r["empirical_cited"] if status == "OK" else "",
            "cited_urls": SEP.join(urls), "cited_domains": SEP.join(dict.fromkeys(filter(None, map(domain_of, urls)))),
            "sentiment": r["sentiment_empirical"] if status == "OK" else "",
            "answer_excerpt": " ".join(r["answer_quote"].split())[:300], "notes": notes,
        })
    return rows


if __name__ == "__main__":
    src = Path(sys.argv[1])
    rows = convert(src)
    week = rows[0]["week"]
    out = DATA / "ai-answers" / week / "empirical-health.csv"
    write_csv(out, sorted(rows, key=lambda r: (r["engine"], r["prompt_id"])), schema_columns("ai_answers"))
    from collections import Counter
    print(out, Counter((r["engine"], r["status"]) for r in rows))
