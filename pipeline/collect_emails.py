"""Log marketing emails each tracked brand sends to the tracking inbox. READ-ONLY: never sends, labels or deletes.

Two sources:
  1. Gmail API (weekly workflow). Needs a Google OAuth client with ONLY the gmail.readonly scope:
       env GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN
       python pipeline/collect_emails.py --days 10
  2. A JSON export (e.g. pulled by Claude's Gmail connector): a list of
       {id, date, sender, from_name, subject, snippet, plaintextBody, viewUrl}
       python pipeline/collect_emails.py --from-json path.json

Output: data/emails/<brand>.csv, append-only, deduped on message_id.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA, SEP, active_brands, iso_week, read_csv, schema_columns, tag_topics, write_csv  # noqa: E402

PRICE = re.compile(r"\$\s?\d[\d,]*(?:\.\d{2})?(?:\s?/\s?(?:mo|month|yr|year))?", re.I)
CODE = re.compile(r"\b(?:code|coupon|promo)[:\s]+([A-Z0-9]{4,20})\b")
URL = re.compile(r"https?://[^\s)>\]\"']+")
PERCENT_OFF = re.compile(r"\b\d{1,2}%\s?off\b", re.I)
ESP_MARKERS = {"Mailchimp": ["list-manage.com", "campaign-archive.com", "mcusercontent"],
               "Klaviyo": ["klaviyo"], "Customer.io": ["customer.io", "cio"], "HubSpot": ["hubspot", "hs-sites"],
               "Braze": ["braze"], "Loops": ["loops.so"], "Beehiiv": ["beehiiv"], "Substack": ["substack"],
               "SendGrid": ["sendgrid"], "Iterable": ["iterable"]}
SKIP_URL = re.compile(r"unsubscribe|list-manage\.com/(profile|unsubscribe)|campaign-archive|mailto:|/privacy|/terms", re.I)


def classify(subject: str, body: str, prices: list, codes: list, own_ctas: list) -> str:
    text = f"{subject}\n{body}".lower()
    if re.search(r"receipt|order #|your order|shipped|appointment|results are ready|password", text):
        return "transactional"
    if re.search(r"\bwelcome\b|thanks for signing up|getting started", text):
        return "onboarding"
    if prices or codes or PERCENT_OFF.search(text) or re.search(r"\bsale\b|limited time|ends (today|tonight|soon)", text):
        return "promo"
    if own_ctas:
        return "nurture"   # sells the brand's product without an explicit offer
    return "newsletter"


def parse_email(msg: dict, brand: dict) -> dict:
    brand_id = brand["id"]
    body = msg.get("plaintextBody") or msg.get("snippet") or ""
    subject = msg.get("subject", "")
    urls = list(dict.fromkeys(u.rstrip(".,") for u in URL.findall(body)))
    ctas = [u for u in urls if not SKIP_URL.search(u)]
    prices = list(dict.fromkeys(p.replace(" ", "") for p in PRICE.findall(f"{subject} {body}")))
    codes = list(dict.fromkeys(CODE.findall(body)))
    utm = list(dict.fromkeys(v for u in ctas for v in parse_qs(urlparse(u).query).get("utm_source", [])))
    esp = next((name for name, marks in ESP_MARKERS.items() if any(m in body.lower() for m in marks)), "")
    lower = f"{subject}\n{body}".lower()
    topics = tag_topics(lower)
    preheader = " ".join((msg.get("snippet") or "").replace("͏", "").split())[:160]
    offer = ""
    if prices or codes:
        sent = next((s.strip() for s in re.split(r"(?<=[.!?\n])", f"{subject}.\n{body}") if PRICE.search(s) or CODE.search(s)), "")
        offer = " ".join(sent.split())[:160]
    received = msg["date"]
    when = dt.datetime.fromisoformat(received.replace("Z", "+00:00"))
    words = len(re.sub(URL, "", body).split())
    sender = msg.get("sender", "")
    return {"brand": brand_id, "message_id": msg["id"], "received_utc": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "week": iso_week(when), "from_address": sender, "from_name": msg.get("from_name", ""),
            "subject": subject, "preheader": preheader,
            "email_type": classify(subject, body, prices, codes,
                                   [u for u in ctas if any(s in urlparse(u).netloc for s in brand.get("email_senders", []))]), "offer_summary": offer,
            "prices": SEP.join(prices), "discount_codes": SEP.join(codes), "cta_urls": SEP.join(ctas[:10]),
            "utm_sources": SEP.join(utm), "topics": SEP.join(topics), "word_count": words, "esp": esp,
            "gmail_url": msg.get("viewUrl", "")}


def brand_for(sender: str, brands: list[dict]) -> dict | None:
    domain = sender.split("@")[-1].lower().strip(">")
    for b in brands:
        if any(domain == s or domain.endswith("." + s) for s in b.get("email_senders", [])):
            return b
    return None


# ---------- Gmail API (read-only) ----------

def gmail_token() -> str:
    import requests
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["GMAIL_CLIENT_ID"], "client_secret": os.environ["GMAIL_CLIENT_SECRET"],
        "refresh_token": os.environ["GMAIL_REFRESH_TOKEN"], "grant_type": "refresh_token"}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def _plain_text(payload: dict) -> str:
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", "replace")
    for part in payload.get("parts", []) or []:
        t = _plain_text(part)
        if t:
            return t
    if payload.get("mimeType") == "text/html" and payload.get("body", {}).get("data"):
        html = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", "replace")
        html = re.sub(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', r"\2 (\1)", html, flags=re.S | re.I)
        return re.sub(r"<[^>]+>", " ", html)
    return ""


def fetch_gmail(brands: list[dict], days: int) -> list[dict]:
    import requests
    api = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
    headers = {"Authorization": f"Bearer {gmail_token()}"}
    senders = " OR ".join(f"from:{s}" for b in brands for s in b.get("email_senders", []))
    ids, page = [], None
    while True:
        r = requests.get(api, headers=headers, timeout=30,
                         params={"q": f"({senders}) newer_than:{days}d", "maxResults": 100, "pageToken": page})
        r.raise_for_status()
        ids += [m["id"] for m in r.json().get("messages", [])]
        page = r.json().get("nextPageToken")
        if not page:
            break
    out = []
    for mid in ids:
        m = requests.get(f"{api}/{mid}", headers=headers, params={"format": "full"}, timeout=30).json()
        h = {x["name"].lower(): x["value"] for x in m["payload"].get("headers", [])}
        name, addr = re.match(r'\s*"?([^"<]*)"?\s*<?([^>]*)>?', h.get("from", "")).groups()
        out.append({"id": mid, "date": dt.datetime.fromtimestamp(int(m["internalDate"]) / 1000, dt.timezone.utc).isoformat(),
                    "sender": (addr or name).strip(), "from_name": name.strip() if addr else "",
                    "subject": h.get("subject", ""), "snippet": m.get("snippet", ""),
                    "plaintextBody": _plain_text(m["payload"]),
                    "viewUrl": f"https://mail.google.com/mail/#all/{m['threadId']}"})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-json")
    ap.add_argument("--days", type=int, default=10)
    args = ap.parse_args()
    brands = active_brands()
    msgs = json.load(open(args.from_json, encoding="utf-8")) if args.from_json else fetch_gmail(brands, args.days)
    cols = schema_columns("emails")
    by_brand: dict[str, list] = {}
    for m in msgs:
        b = brand_for(m.get("sender", ""), brands)
        if b:
            by_brand.setdefault(b["id"], []).append(parse_email(m, b))
    for bid, new in by_brand.items():
        path = DATA / "emails" / f"{bid}.csv"
        existing = read_csv(path)
        seen = {r["message_id"] for r in existing}
        added = [r for r in new if r["message_id"] not in seen]
        write_csv(path, sorted(existing + added, key=lambda r: r["received_utc"]), cols)
        print(f"{bid}: +{len(added)} emails ({len(existing) + len(added)} total) -> {path}")
    if not by_brand:
        print("No emails from tracked senders.")


if __name__ == "__main__":
    main()
