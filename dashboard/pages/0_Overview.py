"""Overview page."""
import plotly.graph_objects as go
import streamlit as st

import ui
import metrics as m

ui.setup("Overview")
brand, entities = ui.brand_picker()
bid, bname = brand["id"], entities[brand["id"]]["name"]
colors = ui.entity_colors(brand)

ans = m.load_answers()
ans = ans[ans["brand"] == bid] if not ans.empty else ans
emails = m.load_emails()
emails = emails[emails["brand"] == bid] if not emails.empty else emails
posts, ads = m.load_social_posts(), m.load_ads()

weeks = sorted(ans["week"].unique()) if not ans.empty else []
week = st.sidebar.selectbox("Week", weeks[::-1]) if weeks else None

ui.hero("Weekly AEO report", f"How AI answers talk about {bname}.",
        "Share of voice, citations and position across ChatGPT and Claude, plus the brand's emails, "
        "founder and company content, and ads. One brand, one week at a time.")

if ans.empty:
    st.info("No AI answer data yet. Run `python pipeline/run_prompts.py`.")
    st.stop()

wk = ans[ans["week"] == week]
engine_set = wk["engine_set"].iloc[0]
ui.tags([week, engine_set, f"{(wk.status == 'OK').sum()} valid runs",
         f"{(wk.status == 'EXCLUDED').sum()} excluded", f"{(wk.status == 'NOT_RUN').sum()} not run"])
if engine_set.startswith("Baseline"):
    ui.tags(["Baseline week: consumer web UIs, logged out, collected by a browser agent. "
             "Not directly comparable to API weeks."], "warn")

us = wk[wk["geo"].str.startswith("US")]
sov = m.share_of_voice(us, ["week"])
sb = m.scoreboard(us, ["week"])
brand_sov = sov.loc[sov.entity == bid, "share"].sum()
leader = sov.sort_values("share", ascending=False).iloc[0] if not sov.empty else None
row = sb.iloc[0]
ui.stats([
    (ui.pct(brand_sov), "Share of voice on unbranded prompts", "US answers"),
    (ui.pct(row.unbranded_mention_rate), "Unbranded answers that name the brand", f"{int(us[us.unbranded & (us.status == 'OK')].shape[0])} answers"),
    (ui.pct(row.citation_rate), "Answers citing the brand's own site", "all prompts"),
    ("n/a" if row.avg_position != row.avg_position else f"#{row.avg_position:.1f}", "Average position when named", "1 = named first"),
])

left, right = st.columns([3, 2], gap="large")
with left:
    ui.eyebrow("Share of voice · unbranded prompts")
    s = sov.sort_values("share")
    fig = go.Figure(go.Bar(
        x=s["share"], y=[entities[e]["name"] for e in s.entity], orientation="h",
        marker=dict(color=[colors.get(e, ui.OTHER) for e in s.entity], cornerradius=4),
        text=[f"{v:.0%}  ({n})" for v, n in zip(s.share, s.mentions)], textposition="outside",
        hovertemplate="%{y}: %{x:.0%} of tracked mentions<extra></extra>"))
    fig.update_xaxes(tickformat=".0%", range=[0, max(0.5, s.share.max() * 1.25)])
    ui.chart(fig, 300)
with right:
    ui.eyebrow("This week, in one read")
    gap = (leader.share - brand_sov) if leader is not None else 0
    ui.rows([
        ("Leader", f"{entities[leader.entity]['name']} at {leader.share:.0%}" if leader is not None else "n/a"),
        ("Gap to leader", f"{gap * 100:.0f} pts" if leader is not None and leader.entity != bid else "Brand leads"),
        ("Branded prompts", ui.pct(m.scoreboard(us[~us.unbranded], ['week'])['mention_rate'].iloc[0]) + " name the brand"
         if (~us.unbranded).any() else "n/a"),
        ("Emails logged", f"{len(emails)} total, {int((emails.week == week).sum()) if not emails.empty else 0} this week"),
        ("Ads found", f"{int(ads[ads.brand == bid]['ads_found'].fillna(0).sum())} across Google, Meta, LinkedIn"
         if not ads.empty else "not checked"),
        ("Social posts seen", f"{int((posts.brand == bid).sum())}" if not posts.empty else "0"),
    ])

ui.eyebrow("By engine")
by_engine = m.scoreboard(us, ["engine"])
show = by_engine.assign(
    mention_rate=by_engine.mention_rate.map(ui.pct), unbranded_mention_rate=by_engine.unbranded_mention_rate.map(ui.pct),
    citation_rate=by_engine.citation_rate.map(ui.pct), avg_position=by_engine.avg_position.round(1))
st.dataframe(show.rename(columns={"engine": "Engine", "runs": "Valid runs", "mention_rate": "Named (all)",
                                  "unbranded_mention_rate": "Named (unbranded)", "citation_rate": "Site cited",
                                  "avg_position": "Avg position"}), hide_index=True, use_container_width=True)
