"""Founder and company content: X, LinkedIn, YouTube."""
import plotly.express as px
import streamlit as st

import ui
import metrics as m

ui.setup("Social")
brand, entities = ui.brand_picker()
acc, posts = m.load_social_accounts(), m.load_social_posts()
acc = acc[acc.brand == brand["id"]] if not acc.empty else acc
posts = posts[posts.brand == brand["id"]] if not posts.empty else posts
if not posts.empty:
    posts = posts.assign(text=posts.text.map(ui.clean))

ui.hero("Founder and company content", "What they publish, and what lands.",
        "Founders' X and LinkedIn, the company's X, LinkedIn and YouTube. Gaps are marked, never filled in.")
if acc.empty:
    st.info("No social data yet."); st.stop()

latest = acc[acc.week == acc.week.max()]
ui.eyebrow(f"Accounts · {latest.week.iloc[0]}")
show = latest[["platform", "account_type", "person", "handle", "followers", "total_posts", "total_views", "status", "method", "notes"]]
st.dataframe(show, hide_index=True, use_container_width=True, column_config={
    "platform": "Platform", "account_type": "Account", "person": "Person", "handle": "Handle", "followers": "Followers",
    "total_posts": "Posts", "total_views": "Views", "status": "Status", "method": "Method",
    "notes": st.column_config.TextColumn("Notes", width="large")})
missing = latest[latest.status == "NOT_COLLECTED"]
if not missing.empty:
    ui.tags([f"Not collected: {r.platform} {r.handle}" for _, r in missing.iterrows()], "warn")

tabs = st.tabs(["YouTube", "X", "LinkedIn", "Topics"])
for tab, plat in zip(tabs[:3], ["youtube", "x", "linkedin"]):
    with tab:
        p = posts[posts.platform == plat]
        if p.empty:
            st.write("Nothing collected."); continue
        if p.views.notna().any():
            top = p.dropna(subset=["views"]).sort_values("views").tail(15)
            fig = px.bar(top, x="views", y=top.text.str.slice(0, 48), orientation="h", text="views",
                         hover_data={"handle": True, "posted_date": True})
            fig.update_traces(marker_color=ui.SERIES[0], marker_cornerradius=4)
            fig.update_yaxes(title=None); fig.update_xaxes(title="Views")
            ui.chart(fig, 40 + 26 * len(top))
        st.dataframe(p[["posted_date", "handle", "account_type", "format", "text", "replies", "reposts", "likes", "views", "post_url", "notes"]],
                     hide_index=True, use_container_width=True,
                     column_config={"post_url": st.column_config.LinkColumn("Link"), "text": st.column_config.TextColumn("Post", width="large")})
with tabs[3]:
    tp = posts.assign(topic=posts.topics.str.split(" \\| ")).explode("topic")
    tp = tp[tp.topic != ""].groupby(["topic", "platform"]).size().reset_index(name="posts")
    fig = px.bar(tp, x="posts", y="topic", color="platform", orientation="h", text="posts",
                 color_discrete_sequence=ui.SERIES)
    fig.update_traces(marker_line_color="#FFFFFF", marker_line_width=2); fig.update_yaxes(title=None)
    ui.chart(fig, 380)
