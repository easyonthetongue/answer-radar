"""Run each brand's prompts on ChatGPT (OpenAI API) and Claude (Anthropic API) with web search.

Writes data/ai-answers/<week>/<brand>.csv and raw/<brand>.jsonl (full answers + citations).

Usage:
  python pipeline/run_prompts.py                       # all active brands, this ISO week
  python pipeline/run_prompts.py --brand empirical-health --engines claude-api --limit 3
Env: OPENAI_API_KEY, ANTHROPIC_API_KEY
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import (DATA, SEP, active_brands, clean_url, domain_of, entity_order, iso_week,  # noqa: E402
                    load_brands, load_prompts, load_settings, schema_columns, utc_now, write_csv)


# ---------- engines ----------

def ask_openai(prompt: str, cfg: dict, geo: dict) -> dict:
    from openai import OpenAI
    client = OpenAI()
    resp = client.responses.create(
        model=cfg["model"],
        tools=[{"type": "web_search", "user_location": {"type": "approximate", **geo}}],
        input=prompt,
        include=["web_search_call.action.sources"],
    )
    cited, consulted = [], []
    for item in resp.output:
        if item.type == "message":
            for part in item.content:
                for ann in getattr(part, "annotations", None) or []:
                    if getattr(ann, "type", "") == "url_citation":
                        cited.append(ann.url)
        elif item.type == "web_search_call":
            action = getattr(item, "action", None)
            for s in getattr(action, "sources", None) or []:
                url = getattr(s, "url", None)
                if url:
                    consulted.append(url)
    return {"model": resp.model, "text": resp.output_text, "cited": cited, "consulted": consulted}


def ask_claude(prompt: str, cfg: dict, geo: dict) -> dict:
    import anthropic
    client = anthropic.Anthropic()
    tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": cfg.get("max_searches", 5),
              "user_location": {"type": "approximate", **geo}}]
    messages = [{"role": "user", "content": prompt}]
    content = []
    for _ in range(5):  # server tools can pause long turns; resend to continue
        resp = client.beta.messages.create(
            model=cfg["model"], max_tokens=16000, messages=messages, tools=tools,
            output_config={"effort": cfg.get("effort", "low")},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        )
        content.extend(resp.content)
        if resp.stop_reason != "pause_turn":
            break
        messages = [messages[0], {"role": "assistant", "content": content}]
    if resp.stop_reason == "refusal":
        raise RuntimeError("refusal")
    text, cited, consulted = [], [], []
    for block in content:
        if block.type == "text":
            text.append(block.text)
            for c in getattr(block, "citations", None) or []:
                if getattr(c, "url", None):
                    cited.append(c.url)
        elif block.type == "web_search_tool_result" and isinstance(block.content, list):
            consulted.extend(r.url for r in block.content if getattr(r, "url", None))
    return {"model": resp.model, "text": "".join(text), "cited": cited, "consulted": consulted}


ENGINES = {"openai-api": ask_openai, "claude-api": ask_claude}


# ---------- analysis ----------

def analyse(answer: dict, brand: dict, entities: dict) -> dict:
    tracked = [brand["id"], *brand["competitors"]]
    order = entity_order(answer["text"], tracked, entities)
    urls = list(dict.fromkeys(clean_url(u) for u in answer["cited"]))
    domains = list(dict.fromkeys(d for d in (domain_of(u) for u in urls) if d))
    brand_domain = entities[brand["id"]]["domain"]
    return {
        "brand_mentioned": "Y" if brand["id"] in order else "N",
        "brand_position": order.index(brand["id"]) + 1 if brand["id"] in order else "",
        "entities_mentioned": SEP.join(order),
        "brand_cited": "Y" if any(d == brand_domain or d.endswith("." + brand_domain) for d in domains) else "N",
        "cited_urls": SEP.join(urls),
        "cited_domains": SEP.join(domains),
    }


def run_one(engine: str, prompt: dict, brand: dict, ctx: dict) -> tuple[dict, dict]:
    settings, entities, week = ctx["settings"], ctx["entities"], ctx["week"]
    cfg = settings["engines"][engine]
    base = {"week": week, "run_date_utc": utc_now(), "brand": brand["id"], "engine": engine,
            "model": cfg["model"], "source": "pipeline", "prompt_id": prompt["id"],
            "prompt_category": prompt["category"], "prompt_text": prompt["text"],
            "geo": f"{settings['geo']['country']}-{settings['geo'].get('region', '')}".rstrip("-")}
    try:
        ans = ENGINES[engine](prompt["text"], cfg, settings["geo"])
    except Exception as e:  # keep the week going; the row records the failure
        msg = f"{type(e).__name__}: {e}"[:300]
        print(f"  ! {engine} {prompt['id']}: {msg}", file=sys.stderr)
        return {**base, "status": "ERROR", "not_run_reason": msg}, {**base, "error": msg}
    row = {**base, "model": ans["model"] or cfg["model"], "status": "OK", **analyse(ans, brand, entities),
           "answer_excerpt": " ".join(ans["text"].split())[: settings.get("excerpt_chars", 300)]}
    return row, {**base, **ans}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand")
    ap.add_argument("--engines", help="comma list, default: all enabled")
    ap.add_argument("--week", default=iso_week())
    ap.add_argument("--limit", type=int, help="first N prompts only (smoke test)")
    args = ap.parse_args()

    settings = load_settings()
    engines = args.engines.split(",") if args.engines else [e for e, c in settings["engines"].items() if c.get("enabled")]
    keys = {"openai-api": "OPENAI_API_KEY", "claude-api": "ANTHROPIC_API_KEY"}
    import os
    missing = [e for e in engines if not os.environ.get(keys.get(e, ""))]
    for e in missing:
        print(f"! {e}: {keys[e]} not set, skipping this engine", file=sys.stderr)
    engines = [e for e in engines if e not in missing]
    if not engines:
        sys.exit("No engine has an API key; nothing to run.")
    ctx = {"settings": settings, "entities": load_brands()["entities"], "week": args.week}
    cols = schema_columns("ai_answers")

    for brand in active_brands(args.brand):
        prompts = load_prompts(brand["id"])[: args.limit]
        jobs = [(e, p) for e in engines for p in prompts]
        print(f"{brand['id']}: {len(jobs)} runs ({', '.join(engines)})")
        with ThreadPoolExecutor(settings.get("concurrency", 4) * len(engines)) as pool:
            results = list(pool.map(lambda j: run_one(j[0], j[1], brand, ctx), jobs))
        out_dir = DATA / "ai-answers" / args.week
        rows = sorted((r for r, _ in results), key=lambda r: (r["engine"], r["prompt_id"]))
        write_csv(out_dir / f"{brand['id']}.csv", rows, cols)
        (out_dir / "raw").mkdir(parents=True, exist_ok=True)
        with open(out_dir / "raw" / f"{brand['id']}.jsonl", "w", encoding="utf-8") as f:
            for _, raw in results:
                f.write(json.dumps(raw, ensure_ascii=False) + "\n")
        ok = sum(r["status"] == "OK" for r in rows)
        print(f"  wrote {len(rows)} rows ({ok} OK) -> {out_dir / (brand['id'] + '.csv')}")


if __name__ == "__main__":
    main()
