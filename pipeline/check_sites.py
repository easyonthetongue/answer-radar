"""Weekly site checks per brand: AI crawler access, llms.txt, sitemap, page basics, structured data.

Usage: python pipeline/check_sites.py [--brand empirical-health]
Output: data/site-checks/<week>/<brand>.csv
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA, active_brands, iso_week, schema_columns, utc_now, write_csv  # noqa: E402

UA = "Mozilla/5.0 (compatible; AnswerRadar/1.0; +site audit)"
AI_BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
           "PerplexityBot", "Google-Extended", "Googlebot", "Bingbot", "Applebot-Extended", "CCBot"]


def get(url: str) -> requests.Response | None:
    try:
        return requests.get(url, headers={"User-Agent": UA}, timeout=20, allow_redirects=True)
    except requests.RequestException:
        return None


def site_checks(origin: str) -> list[dict]:
    out = []
    r = get(urljoin(origin, "/robots.txt"))
    if r is None or r.status_code >= 400:
        out.append({"url": origin + "/robots.txt", "check": "robots_txt", "value": getattr(r, "status_code", "error"),
                    "status": "warn", "notes": "No robots.txt; all crawlers allowed by default."})
    else:
        rp = RobotFileParser(); rp.parse(r.text.splitlines())
        out.append({"url": r.url, "check": "robots_txt", "value": "200", "status": "pass"})
        for bot in AI_BOTS:
            ok = rp.can_fetch(bot, origin + "/")
            named = bool(re.search(rf"user-agent:\s*{re.escape(bot)}\b", r.text, re.I))
            out.append({"url": r.url, "check": f"robots_allows:{bot}", "value": "allowed" if ok else "blocked",
                        "status": "pass" if ok else "fail", "notes": "named rule" if named else "default rule"})
        sm = re.findall(r"(?im)^sitemap:\s*(\S+)", r.text)
        out.append({"url": r.url, "check": "sitemap_declared", "value": " | ".join(sm) or "none",
                    "status": "pass" if sm else "warn"})
    for name in ["/llms.txt", "/llms-full.txt"]:
        r = get(urljoin(origin, name))
        ok = r is not None and r.status_code == 200 and "text/html" not in r.headers.get("content-type", "")
        out.append({"url": origin + name, "check": name.strip("/"), "value": getattr(r, "status_code", "error"),
                    "status": "pass" if ok else "info", "notes": f"{len(r.text)} chars" if ok else "not present"})
    return out


def page_checks(url: str) -> list[dict]:
    r = get(url)
    if r is None:
        return [{"url": url, "check": "http_status", "value": "error", "status": "fail"}]
    out = [{"url": url, "check": "http_status", "value": r.status_code, "status": "pass" if r.status_code < 400 else "fail",
            "notes": f"final URL {r.url}" if r.url.rstrip('/') != url.rstrip('/') else ""}]
    h = r.text
    title = re.search(r"<title[^>]*>(.*?)</title>", h, re.S | re.I)
    t = " ".join(title.group(1).split()) if title else ""
    out.append({"url": url, "check": "title", "value": t[:200], "status": "pass" if 10 <= len(t) <= 65 else "warn",
                "notes": f"{len(t)} chars"})
    md = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)', h, re.I)
    d = md.group(1).strip() if md else ""
    out.append({"url": url, "check": "meta_description", "value": d[:300], "status": "pass" if 50 <= len(d) <= 160 else "warn",
                "notes": f"{len(d)} chars"})
    can = re.search(r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\']([^"\']+)', h, re.I)
    out.append({"url": url, "check": "canonical", "value": can.group(1) if can else "none", "status": "pass" if can else "warn"})
    types = []
    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', h, re.S | re.I):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            types.append("INVALID_JSON"); continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                t_ = x.get("@type"); types += t_ if isinstance(t_, list) else [t_] if t_ else []
                stack += [v for v in x.values() if isinstance(v, (dict, list))]
            elif isinstance(x, list):
                stack += x
    out.append({"url": url, "check": "jsonld_types", "value": " | ".join(sorted(set(map(str, types)))) or "none",
                "status": "pass" if types and "INVALID_JSON" not in types else "warn"})
    h1 = re.findall(r"<h1[^>]*>(.*?)</h1>", h, re.S | re.I)
    out.append({"url": url, "check": "h1", "value": re.sub("<[^>]+>", "", h1[0]).strip()[:150] if h1 else "none",
                "status": "pass" if len(h1) == 1 else "warn", "notes": f"{len(h1)} h1 tags"})
    words = len(re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", h, flags=re.S | re.I).split())
    out.append({"url": url, "check": "html_word_count", "value": words, "status": "info" if words > 300 else "warn",
                "notes": "low text in raw HTML; content may need JS to render" if words <= 300 else ""})
    return out


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--brand"); ap.add_argument("--week", default=iso_week())
    args = ap.parse_args()
    for b in active_brands(args.brand):
        urls = b.get("site_urls", [])
        if not urls:
            continue
        p = urlparse(urls[0]); origin = f"{p.scheme}://{p.netloc}"
        rows = site_checks(origin) + [x for u in urls for x in page_checks(u)]
        now = utc_now()
        for r in rows:
            r.update(week=args.week, run_date_utc=now, brand=b["id"])
        path = DATA / "site-checks" / args.week / f"{b['id']}.csv"
        write_csv(path, rows, schema_columns("site_checks"))
        print(f"{b['id']}: {len(rows)} checks -> {path}")


if __name__ == "__main__":
    main()
