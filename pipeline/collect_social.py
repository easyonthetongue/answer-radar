"""Collect company YouTube stats with the YouTube Data API (free key). Appends to data/social/.

X and LinkedIn have no free API for reading other people's posts, so those rows come from a weekly
browser pass by Claude (see CLAUDE.md, "Weekly browser pass"). Anything not collected is logged as NOT_COLLECTED.

Usage: YOUTUBE_API_KEY=... python pipeline/collect_social.py [--brand empirical-health] [--max 50]
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA, active_brands, iso_week, read_csv, schema_columns, tag_topics, utc_now, write_csv  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"


def yt(path: str, **params) -> dict:
    r = requests.get(f"{API}/{path}", params={**params, "key": os.environ["YOUTUBE_API_KEY"]}, timeout=30)
    r.raise_for_status()
    return r.json()


def youtube(brand: dict, max_videos: int) -> tuple[dict, list[dict]]:
    handle = brand.get("company_social", {}).get("youtube", "")
    base = {"brand": brand["id"], "platform": "youtube", "account_type": "company", "handle": handle,
            "url": f"https://www.youtube.com/{handle}"}
    ch = yt("channels", part="snippet,statistics,contentDetails", forHandle=handle.lstrip("@")).get("items", [])
    if not ch:
        return {**base, "status": "NOT_COLLECTED", "method": "none", "notes": "Channel not found by handle."}, []
    c = ch[0]
    s = c["statistics"]
    acct = {**base, "followers": s.get("subscriberCount", ""), "total_posts": s.get("videoCount", ""),
            "total_views": s.get("viewCount", ""), "status": "COLLECTED", "method": "youtube-api",
            "notes": f"channel id {c['id']}"}
    uploads = c["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in
           yt("playlistItems", part="contentDetails", playlistId=uploads, maxResults=min(max_videos, 50)).get("items", [])]
    posts = []
    if ids:
        for v in yt("videos", part="snippet,statistics,contentDetails", id=",".join(ids)).get("items", []):
            dur = v["contentDetails"]["duration"]  # ISO 8601, e.g. PT27S
            short = "H" not in dur and ("M" not in dur or dur.startswith("PT0M") or dur in ("PT1M",))
            st = v["statistics"]
            title = v["snippet"]["title"]
            posts.append({"brand": brand["id"], "platform": "youtube", "account_type": "company", "handle": handle,
                          "post_url": f"https://www.youtube.com/{'shorts/' if short else 'watch?v='}{v['id']}",
                          "posted_date": v["snippet"]["publishedAt"][:10], "format": "short" if short else "video",
                          "text": title[:280], "topics": " | ".join(tag_topics(title + " " + v["snippet"].get("description", ""))),
                          "replies": st.get("commentCount", ""), "likes": st.get("likeCount", ""),
                          "views": st.get("viewCount", ""), "method": "youtube-api", "notes": f"duration {dur}"})
    return acct, posts


def append(path: Path, new: list[dict], schema: str) -> None:
    write_csv(path, read_csv(path) + new, schema_columns(schema))


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--brand"); ap.add_argument("--max", type=int, default=50)
    args = ap.parse_args()
    if not os.environ.get("YOUTUBE_API_KEY"):
        sys.exit("YOUTUBE_API_KEY not set; skipping YouTube.")
    now, week = utc_now(), iso_week()
    for b in active_brands(args.brand):
        if not b.get("company_social", {}).get("youtube"):
            continue
        acct, posts = youtube(b, args.max)
        acct.update(week=week, collected_utc=now)
        for p in posts:
            p.update(week=week, collected_utc=now)
        append(DATA / "social" / "accounts.csv", [acct], "social_accounts")
        append(DATA / "social" / "posts.csv", posts, "social_posts")
        print(f"{b['id']}: youtube {acct['status']}, {len(posts)} videos")


if __name__ == "__main__":
    main()
