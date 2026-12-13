"""Build the Answer Radar site: static HTML from the CSVs in data/. Run from the repo root:

    python web/build.py            # writes _site/
    python -m http.server -d _site # view it at http://localhost:8000

Layout: _site/<brand>/<week>/<page>.html, one folder per brand and week. _site/index.html and
_site/<brand>/index.html redirect to the latest week. Add a page: write a function below and list it in PAGES.
"""
from __future__ import annotations

import datetime as dt
import html
import shutil
import sys
from pathlib import Path

import pandas as pd
import plotly
import plotly.express as px
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(Path(__file__).parent))

import metrics as m  # noqa: E402
import theme as ui  # noqa: E402
from common import load_brands  # noqa: E402

OUT = ROOT / "_site"
REPO_URL = "https://github.com/easyonthetongue/answer-radar"
PLOTLY_JS = f"https://cdn.plot.ly/plotly-{plotly.offline.get_plotlyjs_version()}.min.js"


# ---------------------------------------------------------------- pages
# Each takes the context dict and returns the page body as HTML.

def overview(c) -> str:
    bid, bname, entities, colors, week = c["bid"], c["bname"], c["entities"], c["colors"], c["week"]
    ans, emails, posts, ads = c["ans"], c["emails"], c["posts"], c["ads"]
    out = [ui.hero("Weekly AEO report", f"How AI answers talk about {bname}.",
                   "Share of voice, citations and position across ChatGPT and Claude, plus the brand's emails, "
                   "founder and company content, and ads. One brand, one week at a time.")]
    if ans.empty:
        return "".join(out) + ui.info("No AI answer data yet. Run <code>python pipeline/run_prompts.py</code>.")

    wk = ans[ans["week"] == week]
    engine_set = wk["engine_set"].iloc[0]
    out.append(ui.tags([week, engine_set, f"{(wk.status == 'OK').sum()} valid runs",
                        f"{(wk.status == 'EXCLUDED').sum()} excluded", f"{(wk.status == 'NOT_RUN').sum()} not run"]))
    if engine_set.startswith("Baseline"):
        out.append(ui.tags(["Baseline week: consumer web UIs, logged out, collected by a browser agent. "
                            "Not directly comparable to API weeks."], "warn"))

    us = wk[wk["geo"].str.startswith("US")]
    sov = m.share_of_voice(us, ["week"])
    sb = m.scoreboard(us, ["week"])
    brand_sov = sov.loc[sov.entity == bid, "share"].sum()
    leader = sov.sort_values("share", ascending=False).iloc[0] if not sov.empty else None
    row = sb.iloc[0]
    out.append(ui.stats([
        (ui.pct(brand_sov), "Share of voice on unbranded prompts", "US answers"),
        (ui.pct(row.unbranded_mention_rate), "Unbranded answers that name the brand",
         f"{int(us[us.unbranded & (us.status == 'OK')].shape[0])} answers"),
        (ui.pct(row.citation_rate), "Answers citing the brand's own site", "all prompts"),
        ("n/a" if row.avg_position != row.avg_position else f"#{row.avg_position:.1f}", "Average position when named",
         "1 = named first"),
    ]))

    s = sov.sort_values("share")
    fig = go.Figure(go.Bar(
        x=s["share"], y=[entities[e]["name"] for e in s.entity], orientation="h",
        marker=dict(color=[colors.get(e, ui.OTHER) for e in s.entity], cornerradius=4),
        text=[f"{v:.0%}  ({n})" for v, n in zip(s.share, s.mentions)], textposition="outside",
        hovertemplate="%{y}: %{x:.0%} of tracked mentions<extra></extra>"))
    fig.update_xaxes(tickformat=".0%", range=[0, max(0.5, s.share.max() * 1.25)])
    left = ui.eyebrow("Share of voice · unbranded prompts") + ui.chart(fig, 300)

    gap = (leader.share - brand_sov) if leader is not None else 0
    right = ui.eyebrow("This week, in one read") + ui.rows([
        ("Leader", f"{entities[leader.entity]['name']} at {leader.share:.0%}" if leader is not None else "n/a"),
        ("Gap to leader", f"{gap * 100:.0f} pts" if leader is not None and leader.entity != bid else "Brand leads"),
        ("Branded prompts", ui.pct(m.scoreboard(us[~us.unbranded], ['week'])['mention_rate'].iloc[0]) + " name the brand"
         if (~us.unbranded).any() else "n/a"),
        ("Emails logged", f"{len(emails)} total, {int((emails.week == week).sum()) if not emails.empty else 0} this week"),
        ("Ads found", f"{int(ads['ads_found'].fillna(0).sum())} across Google, Meta, LinkedIn"
         if not ads.empty else "not checked"),
        ("Social posts seen", f"{len(posts)}"),
    ])
    out.append(ui.cols([3, 2], left, right))

    by_engine = m.scoreboard(us, ["engine"])
    show = by_engine.assign(
        mention_rate=by_engine.mention_rate.map(ui.pct), unbranded_mention_rate=by_engine.unbranded_mention_rate.map(ui.pct),
        citation_rate=by_engine.citation_rate.map(ui.pct), avg_position=by_engine.avg_position.round(1))
    out.append(ui.eyebrow("By engine") + ui.table(show, {
        "engine": "Engine", "runs": "Valid runs", "mention_rate": "Named (all)",
        "unbranded_mention_rate": "Named (unbranded)", "citation_rate": "Site cited", "avg_position": "Avg position"}))
    return "".join(out)


def scoreboard(c) -> str:
    ans = c["ans"]
    out = [ui.hero("Scoreboard", "Every prompt, every engine.",
                   "Y means the answer named the brand. The number is its position among tracked brands. "
                   "A dot means the brand's own site was cited.")]
    if ans.empty:
        return "".join(out) + ui.info("No data yet.")
    wk = ans[ans.week == c["week"]]

    def cell(r):
        if r.status != "OK":
            return {"NOT_RUN": "not run", "EXCLUDED": "excluded", "ERROR": "error"}.get(r.status, r.status.lower())
        if r.brand_mentioned == "Y":
            pos = "" if pd.isna(r.brand_position) else f" #{int(r.brand_position)}"
            return f"Y{pos}" + (" ●" if r.brand_cited == "Y" else "")
        return "–" + (" ●" if r.brand_cited == "Y" else "")

    grid = wk.assign(cell=wk.apply(cell, axis=1)).pivot_table(
        index=["prompt_id", "prompt_category", "prompt_text"], columns="engine", values="cell", aggfunc="first").reset_index()
    grid.columns.name = None
    cats = sorted(wk.prompt_category.unique())
    out.append(ui.eyebrow("Prompt categories") + '<div class="ar-filter">' + "".join(
        f'<label><input type="checkbox" checked data-cat="{ui.esc(k)}"> {ui.esc(k)}</label>' for k in cats) + "</div>")
    out.append(ui.table(grid, {"prompt_id": "ID", "prompt_category": "Category", "prompt_text": "Prompt"},
                        wide={"prompt_text"}, height=620,
                        row_attr=lambda r: f' data-cat="{ui.esc(r.prompt_category)}"'))

    out.append(ui.eyebrow("Drill into one answer"))
    opts = "".join(f'<option value="{ui.esc(p)}">{ui.esc(p)} · {ui.esc(t)}</option>'
                   for p, t in zip(grid.prompt_id, grid.prompt_text))
    out.append(f'<select data-show="answer" style="max-width:760px;margin-bottom:12px">{opts}</select>')
    for pid in grid.prompt_id:
        blocks = []
        for _, r in wk[wk.prompt_id == pid].iterrows():
            named = (f" · named #{int(r.brand_position)}"
                     if r.brand_mentioned == "Y" and not pd.isna(r.brand_position) else "")
            blocks.append(ui.details(f"{r.engine} · {r.status}{named}", ui.rows([
                ("Entities named", r.entities_mentioned.replace(" | ", ", ") or "none"),
                ("Other brands", r.other_brands.replace(" | ", ", ") or "–"),
                ("Cited domains", r.cited_domains.replace(" | ", ", ") or "none"),
                ("Sentiment", r.sentiment or "–"), ("Geo", r.geo or "–"),
                ("Excerpt", r.answer_excerpt or r.not_run_reason or "–"), ("Notes", r.notes or "–")])))
        out.append(f'<div data-pane="answer" data-key="{ui.esc(pid)}">{"".join(blocks)}</div>')
    return "".join(out)


def share_of_voice(c) -> str:
    ans, entities, colors, week = c["ans"], c["entities"], c["colors"], c["week"]
    out = [ui.hero("Share of voice", "Who the answers recommend.",
                   "Each answer counts each tracked brand once. Unbranded prompts only, because branded prompts "
                   "name the brand by design. US answers only.")]
    if ans.empty:
        return "".join(out) + ui.info("No data yet.")
    ans = ans[ans.geo.str.startswith("US")]
    names = {e: entities[e]["name"] for e in colors}
    order = list(names.values())
    cmap = {names[k]: v for k, v in colors.items()}

    wk = m.share_of_voice(ans, ["week", "engine_set"])
    wk["Brand"] = wk.entity.map(names)
    fig = px.bar(wk, x="week", y="share", color="Brand", text=wk.share.map(lambda v: f"{v:.0%}"),
                 color_discrete_map=cmap, category_orders={"Brand": order},
                 hover_data={"mentions": True, "engine_set": True, "share": ":.0%"})
    fig.update_traces(marker_cornerradius=4, marker_line_color="#FFFFFF", marker_line_width=2, textfont_color=ui.INK, width=0.5)
    fig.update_yaxes(tickformat=".0%", title=None)
    fig.update_xaxes(title=None, type="category")
    out.append(ui.eyebrow("By week") + ui.chart(fig, 340) + ui.caption(
        "Bars stack to 100% of tracked mentions in that week. The baseline week used consumer web UIs; "
        "later weeks use the APIs."))

    cur = ans[ans.week == week]
    parts = []
    for col, label in [("engine", "By engine"), ("prompt_category", "By prompt category")]:
        e = m.share_of_voice(cur, [col])
        e["Brand"] = e.entity.map(names)
        fig = px.bar(e, y=col, x="share", color="Brand", orientation="h", text=e.share.map(lambda v: f"{v:.0%}"),
                     color_discrete_map=cmap, category_orders={"Brand": order})
        fig.update_traces(marker_line_color="#FFFFFF", marker_line_width=2, textfont_color=ui.INK)
        fig.update_xaxes(tickformat=".0%", title=None)
        fig.update_yaxes(title=None)
        parts.append(ui.eyebrow(f"{label} · {week}") + ui.chart(fig, 280))
    out.append(ui.cols([1, 1], *parts))

    t = m.share_of_voice(cur, ["engine", "prompt_category"])
    t = t.assign(entity=t.entity.map(lambda e: entities.get(e, {}).get("name", e)), share=t.share.map(ui.pct))
    out.append(ui.details("Table view", ui.table(t, {"engine": "Engine", "prompt_category": "Category",
                                                     "entity": "Brand", "mentions": "Mentions", "share": "Share"})))
    return "".join(out)


def citations(c) -> str:
    ans, entities, colors, week, bid = c["ans"], c["entities"], c["colors"], c["week"], c["bid"]
    out = [ui.hero("Citations", "The sources answers lean on.",
                   "Domains cited inside answers. Tracked brands keep their color; everything else is gray. "
                   "These are the sites to earn mentions on.")]
    if ans.empty:
        return "".join(out) + ui.info("No data yet.")
    cur = ans[ans.week == week]
    dom2ent = {entities[e]["domain"]: e for e in colors}
    d = m.citation_domains(cur, ["week"]).sort_values("citations", ascending=False).head(25).iloc[::-1]
    fig = go.Figure(go.Bar(x=d.citations, y=d.domain, orientation="h", text=d.citations, textposition="outside",
                           marker=dict(color=[colors.get(dom2ent.get(x), ui.OTHER) for x in d.domain], cornerradius=4),
                           hovertemplate="%{y}: %{x} citations<extra></extra>"))
    fig.update_layout(title="Top 25 cited domains")
    out.append(ui.chart(fig, 640))

    own = entities[bid]["domain"]
    pages = {}
    for _, r in cur[cur.status == "OK"].iterrows():
        for u in filter(None, r.cited_urls.split(" | ")):
            if own in u:
                pages.setdefault(u, []).append(f"{r.engine}:{r.prompt_id}")
    out.append(ui.eyebrow("Brand's own pages that got cited"))
    if pages:
        df = pd.DataFrame([{"URL": u, "Times cited": len(v), "Where": ", ".join(sorted(set(v)))}
                           for u, v in sorted(pages.items(), key=lambda kv: -len(kv[1]))])
        out.append(ui.table(df, wide={"URL"}))
    else:
        out.append("<p>None this week.</p>")
    return "".join(out)


def emails_page(c) -> str:
    em = c["emails"]
    out = [ui.hero("Emails", "What the brand says in the inbox.",
                   "Every marketing email from the brand's sending domains, read-only. Offers, prices, topics and the "
                   "pages each email pushes.")]
    if em.empty:
        return "".join(out) + ui.info("No emails logged yet.")
    em = em.sort_values("received_utc", ascending=False)
    out.append(ui.stats([
        (len(em), "Emails logged"), (int((em.email_type == "promo").sum()), "Promos with an explicit offer"),
        (", ".join(sorted({p for x in em.prices for p in x.split(' | ') if p})) or "none", "Prices mentioned"),
        (em.esp.mode().iloc[0] if em.esp.any() else "unknown", "Email platform")]))

    t = em.email_type.value_counts().rename_axis("type").reset_index(name="emails")
    fig = px.bar(t, x="emails", y="type", orientation="h", text="emails")
    fig.update_traces(marker_color=ui.SERIES[0], marker_cornerradius=4)
    fig.update_yaxes(title=None)
    fig.update_xaxes(title=None, dtick=1)
    left = ui.eyebrow("Email types") + ui.chart(fig, 220)
    tp = em.topics.str.split(" \\| ").explode().loc[lambda s: s != ""].value_counts().rename_axis("topic").reset_index(name="emails")
    fig = px.bar(tp.iloc[::-1], x="emails", y="topic", orientation="h", text="emails")
    fig.update_traces(marker_color=ui.SERIES[0], marker_cornerradius=4)
    fig.update_yaxes(title=None)
    fig.update_xaxes(title=None, dtick=1)
    right = ui.eyebrow("Topics across emails") + ui.chart(fig, 320)
    out.append(ui.cols([2, 3], left, right))

    out.append(ui.eyebrow("Log"))
    for _, r in em.iterrows():
        body = ui.tags([r.email_type, r.esp or "esp unknown", f"{r.word_count} words"]) + ui.rows([
            ("From", ui.esc(f"{r.from_name} <{r.from_address}>")), ("Preheader", ui.esc(r.preheader or "–")),
            ("Offer", ui.esc(r.offer_summary or "–")), ("Topics", ui.esc(r.topics.replace(" | ", ", ") or "–")),
            ("CTA links", "<br>".join(ui.link(u) for u in r.cta_urls.split(" | ") if u) or "–"),
            ("UTM source", ui.esc(r.utm_sources or "–"))], raw=True)
        if ui.safe_url(r.gmail_url):
            body += f"<p>{ui.link(r.gmail_url, 'Open in Gmail')}</p>"
        out.append(ui.details(f"{r.received_utc[:10]} · {r.subject}", body))
    return "".join(out)


def social(c) -> str:
    acc, posts = c["accounts"], c["posts"]
    out = [ui.hero("Founder and company content", "What they publish, and what lands.",
                   "Founders' X and LinkedIn, the company's X, LinkedIn and YouTube. Gaps are marked, never filled in.")]
    if acc.empty:
        return "".join(out) + ui.info("No social data yet.")
    if not posts.empty:
        posts = posts.assign(text=posts.text.map(ui.clean))

    latest = acc[acc.week == acc.week.max()]
    out.append(ui.eyebrow(f"Accounts · {latest.week.iloc[0]}"))
    show = latest[["platform", "account_type", "person", "handle", "followers", "total_posts", "total_views", "status",
                   "method", "notes"]]
    out.append(ui.table(show, {"platform": "Platform", "account_type": "Account", "person": "Person", "handle": "Handle",
                               "followers": "Followers", "total_posts": "Posts", "total_views": "Views",
                               "status": "Status", "method": "Method", "notes": "Notes"}, wide={"notes"}))
    missing = latest[latest.status == "NOT_COLLECTED"]
    if not missing.empty:
        out.append(ui.tags([f"Not collected: {r.platform} {r.handle}" for _, r in missing.iterrows()], "warn"))

    panes = []
    for plat, label in [("youtube", "YouTube"), ("x", "X"), ("linkedin", "LinkedIn")]:
        p = posts[posts.platform == plat] if not posts.empty else posts
        if p.empty:
            panes.append((label, "<p>Nothing collected.</p>"))
            continue
        body = ""
        if p.views.notna().any():
            top = p.dropna(subset=["views"]).sort_values("views").tail(15)
            fig = px.bar(top, x="views", y=top.text.str.slice(0, 48), orientation="h", text="views",
                         hover_data={"handle": True, "posted_date": True})
            fig.update_traces(marker_color=ui.SERIES[0], marker_cornerradius=4)
            fig.update_yaxes(title=None)
            fig.update_xaxes(title="Views")
            body += ui.chart(fig, 80 + 26 * len(top))
        body += ui.table(p[["posted_date", "handle", "account_type", "format", "text", "replies", "reposts", "likes",
                            "views", "post_url", "notes"]],
                         {"posted_date": "Date", "handle": "Handle", "account_type": "Account", "format": "Format",
                          "text": "Post", "replies": "Replies", "reposts": "Reposts", "likes": "Likes", "views": "Views",
                          "post_url": "Link", "notes": "Notes"}, links={"post_url"}, wide={"text"})
        panes.append((label, body))

    if not posts.empty:
        tp = posts.assign(topic=posts.topics.str.split(" \\| ")).explode("topic")
        tp = tp[tp.topic != ""].groupby(["topic", "platform"]).size().reset_index(name="posts")
        fig = px.bar(tp, x="posts", y="topic", color="platform", orientation="h", text="posts",
                     color_discrete_sequence=ui.SERIES)
        fig.update_traces(marker_line_color="#FFFFFF", marker_line_width=2)
        fig.update_yaxes(title=None)
        panes.append(("Topics", ui.chart(fig, 380)))
    else:
        panes.append(("Topics", "<p>Nothing collected.</p>"))
    out.append(ui.tabs("social", panes))
    return "".join(out)


def ads_page(c) -> str:
    ads = c["ads"]
    out = [ui.hero("Paid ads", "Where the brand pays for attention.",
                   "Weekly checks of the public ad libraries. A check that finds nothing is logged as zero, "
                   "so silence is a result, not a gap.")]
    if ads.empty:
        return "".join(out) + ui.info("No ad checks yet.")
    latest = ads[ads.week == ads.week.max()]
    parts = []
    for plat, label in [("google", "Google"), ("meta", "Meta"), ("linkedin", "LinkedIn")]:
        p = latest[latest.platform == plat]
        if p.empty:
            n, cap = "–", "Not checked"
        elif (p.status == "NOT_COLLECTED").all():
            n, cap = "–", "Not collected"
        else:
            n, cap = int(p.ads_found.fillna(0).max() if p.ad_id.eq("").all() else p.ad_id.ne("").sum()), "ads found"
        body = ui.stats([(n, f"{label} · {cap}", latest.week.iloc[0])])
        for _, r in p.iterrows():
            body += ui.rows([("Query", r.library_query), ("Notes", r.notes or "–")])
            if ui.safe_url(r.library_url):
                body += f"<p>{ui.link(r.library_url, 'Open library')}</p>"
        parts.append(body)
    out.append(ui.cols([1, 1, 1], *parts))

    found = ads[ads.ad_id != ""]
    if not found.empty:
        out.append(ui.eyebrow("Ads") + ui.table(
            found[["week", "platform", "advertiser", "format", "first_seen", "last_seen", "active", "headline", "body",
                   "cta", "landing_url", "offer"]], links={"landing_url"}, wide={"body"}))
    out.append(ui.eyebrow("Check history") + ui.table(
        ads[["week", "platform", "status", "ads_found", "library_query", "method", "notes"]], wide={"notes"}))
    return "".join(out)


def site_checks(c) -> str:
    sc = c["site_checks"]
    out = [ui.hero("Site checks", "Can answer engines read the site?",
                   "robots.txt rules for AI crawlers, llms.txt, sitemap, structured data and page basics, checked weekly.")]
    if sc.empty:
        return "".join(out) + ui.info("No site checks yet. They run in the weekly GitHub Action "
                                      "(<code>python pipeline/check_sites.py</code>).")
    latest = sc[sc.week == sc.week.max()]
    out.append(ui.stats([(int((latest.status == s).sum()), label)
                         for s, label in [("pass", "Pass"), ("warn", "Warn"), ("fail", "Fail"), ("info", "Info")]]))
    out.append(ui.table(latest[["url", "check", "value", "status", "notes"]].sort_values(["status", "url"]),
                        {"url": "URL", "check": "Check", "value": "Value", "status": "Status", "notes": "Notes"},
                        wide={"value", "notes"}, height=620))
    return "".join(out)


PAGES = {  # group -> [(slug, title, function)]
    "AI answers": [("overview", "Overview", overview), ("scoreboard", "Scoreboard", scoreboard),
                   ("share-of-voice", "Share of voice", share_of_voice), ("citations", "Citations", citations)],
    "Brand activity": [("emails", "Emails", emails_page), ("social", "Founder and company content", social),
                       ("ads", "Paid ads", ads_page)],
    "Site": [("site-checks", "Site checks", site_checks)],
}


# ---------------------------------------------------------------- shell

def shell(c, slug: str, title: str, body: str) -> str:
    nav = []
    for group, pages in PAGES.items():
        nav.append(f'<div class="grp">{ui.esc(group)}</div>')
        nav += [f'<a class="nav{" on" if s == slug else ""}" href="{s}.html">{ui.esc(t)}</a>' for s, t, _ in pages]
    brand_opts = "".join(f'<option value="../../{b}/index.html"{" selected" if b == c["bid"] else ""}>{ui.esc(n)}</option>'
                         for b, n in c["brand_names"].items())
    week_opts = "".join(f'<option value="../{w}/{slug}.html"{" selected" if w == c["week"] else ""}>{ui.esc(w)}</option>'
                        for w in c["weeks"])
    built = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{ui.esc(title)} · {ui.esc(c["bname"])} · Answer Radar</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<script src="{PLOTLY_JS}" charset="utf-8"></script>
<style>{ui.CSS}</style></head>
<body><div class="ar-shell">
<aside class="ar-side">{"".join(nav)}<hr>
<div class="ar-eyebrow" style="margin:0">Answer Radar</div>
<label for="brand">Brand</label><select id="brand" data-go>{brand_opts}</select>
<label for="week">Week</label><select id="week" data-go>{week_opts}</select>
</aside>
<main class="ar-main">{body}
<div class="ar-foot">Built {built} from the CSVs in <a href="{REPO_URL}">the repo</a>.</div>
</main></div>
<script>{ui.JS}</script></body></html>"""


def redirect(target: str) -> str:
    t = html.escape(target)
    return (f'<!DOCTYPE html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={t}">'
            f'<title>Answer Radar</title><a href="{t}">Answer Radar</a>')


def build() -> int:
    cfg = load_brands()
    entities = cfg["entities"]
    brands = [b for b in cfg["brands"] if b.get("active", True)]
    brand_names = {b["id"]: entities[b["id"]]["name"] for b in brands}
    data = {"ans": m.load_answers(), "emails": m.load_emails(), "posts": m.load_social_posts(),
            "ads": m.load_ads(), "accounts": m.load_social_accounts(), "site_checks": m.load_site_checks()}

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / ".nojekyll").write_text("")
    n = 0
    for b in brands:
        bid = b["id"]
        mine = {k: (v[v.brand == bid] if not v.empty else v) for k, v in data.items()}
        weeks = sorted(mine["ans"].week.unique(), reverse=True) if not mine["ans"].empty else ["no-data"]
        for week in weeks:
            c = {**mine, "bid": bid, "bname": brand_names[bid], "brand_names": brand_names, "entities": entities,
                 "colors": ui.entity_colors(b), "week": week, "weeks": weeks}
            d = OUT / bid / week
            d.mkdir(parents=True)
            for pages in PAGES.values():
                for slug, title, fn in pages:
                    (d / f"{slug}.html").write_text(shell(c, slug, title, fn(c)), encoding="utf-8")
                    n += 1
            (d / "index.html").write_text(redirect("overview.html"), encoding="utf-8")
        (OUT / bid / "index.html").write_text(redirect(f"{weeks[0]}/overview.html"), encoding="utf-8")
    if brands:
        (OUT / "index.html").write_text(redirect(f"{brands[0]['id']}/index.html"), encoding="utf-8")
    print(f"{n} pages for {len(brands)} brand(s) written to {OUT.relative_to(ROOT)}/")
    return n


if __name__ == "__main__":
    build()
