"""Write reports/<week>/<brand>.md: the week's numbers in plain text, for email or a doc.

Usage: python pipeline/make_report.py [--week 2026-W50] [--brand empirical-health]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import metrics as m  # noqa: E402
from common import ROOT, active_brands, iso_week, load_brands  # noqa: E402


def pct(x) -> str:
    return "n/a" if x != x else f"{x * 100:.0f}%"


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--week", default=iso_week()); ap.add_argument("--brand")
    args = ap.parse_args()
    ents = load_brands()["entities"]
    ans, emails, ads = m.load_answers(), m.load_emails(), m.load_ads()
    for b in active_brands(args.brand):
        a = ans[(ans.brand == b["id"]) & (ans.week == args.week)] if not ans.empty else ans
        if a.empty:
            print(f"{b['id']}: no answers for {args.week}"); continue
        us = a[a.geo.str.startswith("US")]
        sov = m.share_of_voice(us, ["week"]).sort_values("share", ascending=False)
        sb = m.scoreboard(us, ["engine"])
        lines = [f"# {ents[b['id']]['name']} · AEO report · {args.week}", "",
                 f"Engines: {', '.join(sorted(a.engine.unique()))} ({a.engine_set.iloc[0]})",
                 f"Valid runs: {(a.status == 'OK').sum()} · excluded {(a.status == 'EXCLUDED').sum()} · not run {(a.status == 'NOT_RUN').sum()} · errors {(a.status == 'ERROR').sum()}",
                 "", "## Share of voice (unbranded prompts, US)", ""]
        lines += [f"- {ents[r.entity]['name']}: {r.share:.0%} ({r.mentions} answers)" for r in sov.itertuples()]
        lines += ["", "## By engine", "", "| Engine | Runs | Named (all) | Named (unbranded) | Site cited | Avg position |", "|---|---|---|---|---|---|"]
        lines += [f"| {r.engine} | {r.runs} | {pct(r.mention_rate)} | {pct(r.unbranded_mention_rate)} | {pct(r.citation_rate)} | "
                  f"{'n/a' if r.avg_position != r.avg_position else f'{r.avg_position:.1f}'} |" for r in sb.itertuples()]
        top = m.citation_domains(a, ["week"]).sort_values("citations", ascending=False).head(10)
        lines += ["", "## Most cited domains", ""] + [f"- {r.domain}: {r.citations}" for r in top.itertuples()]
        if not emails.empty:
            e = emails[(emails.brand == b["id"]) & (emails.week == args.week)]
            lines += ["", f"## Emails this week ({len(e)})", ""] + [f"- {r.received_utc[:10]} · {r.email_type} · {r.subject}" for r in e.itertuples()]
        if not ads.empty:
            ad = ads[(ads.brand == b["id"]) & (ads.week == args.week)]
            lines += ["", "## Ad libraries", ""] + [f"- {r.platform}: {r.status}, {r.ads_found if r.ads_found == r.ads_found else '?'} ads" for r in ad.itertuples()]
        out = ROOT / "reports" / args.week / f"{b['id']}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(out)


if __name__ == "__main__":
    main()
