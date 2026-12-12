"""Which sources the engines cite, and how often the brand's own pages make the cut."""
import plotly.graph_objects as go
import streamlit as st

import ui
import metrics as m

ui.setup("Citations")
brand, entities = ui.brand_picker()
colors = ui.entity_colors(brand)
ans = m.load_answers()
ans = ans[ans.brand == brand["id"]] if not ans.empty else ans
if ans.empty:
    st.info("No data yet."); st.stop()
week = st.sidebar.selectbox("Week", sorted(ans.week.unique())[::-1])
cur = ans[ans.week == week]

ui.hero("Citations", "The sources answers lean on.",
        "Domains cited inside answers. Tracked brands keep their color; everything else is gray. "
        "These are the sites to earn mentions on.")

dom2ent = {entities[e]["domain"]: e for e in colors}
d = m.citation_domains(cur, ["week"]).sort_values("citations", ascending=False).head(25).iloc[::-1]
fig = go.Figure(go.Bar(x=d.citations, y=d.domain, orientation="h", text=d.citations, textposition="outside",
                       marker=dict(color=[colors.get(dom2ent.get(x), ui.OTHER) for x in d.domain], cornerradius=4),
                       hovertemplate="%{y}: %{x} citations<extra></extra>"))
fig.update_layout(title="Top 25 cited domains")
ui.chart(fig, 640)

ui.eyebrow("Brand's own pages that got cited")
own = entities[brand["id"]]["domain"]
pages = {}
for _, r in cur[cur.status == "OK"].iterrows():
    for u in filter(None, r.cited_urls.split(" | ")):
        if own in u:
            pages.setdefault(u, []).append(f"{r.engine}:{r.prompt_id}")
if pages:
    st.dataframe([{"URL": u, "Times cited": len(v), "Where": ", ".join(sorted(set(v)))}
                  for u, v in sorted(pages.items(), key=lambda kv: -len(kv[1]))], hide_index=True, use_container_width=True)
else:
    st.write("None this week.")
