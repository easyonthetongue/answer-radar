"""Share of voice: tracked-brand mentions, by engine, category and week."""
import plotly.express as px
import streamlit as st

import ui
import metrics as m

ui.setup("Share of voice")
brand, entities = ui.brand_picker()
colors = ui.entity_colors(brand)
ans = m.load_answers()
ans = ans[(ans.brand == brand["id"])] if not ans.empty else ans
if ans.empty:
    st.info("No data yet."); st.stop()
ans = ans[ans.geo.str.startswith("US")]

ui.hero("Share of voice", "Who the answers recommend.",
        "Each answer counts each tracked brand once. Unbranded prompts only, because branded prompts "
        "name the brand by design. US answers only.")

names = {e: entities[e]["name"] for e in colors}
order = list(names.values())

ui.eyebrow("By week")
wk = m.share_of_voice(ans, ["week", "engine_set"])
wk["Brand"] = wk.entity.map(names)
fig = px.bar(wk, x="week", y="share", color="Brand", text=wk.share.map(lambda v: f"{v:.0%}"),
             color_discrete_map={names[k]: v for k, v in colors.items()}, category_orders={"Brand": order},
             hover_data={"mentions": True, "engine_set": True, "share": ":.0%"})
fig.update_traces(marker_cornerradius=4, marker_line_color="#FFFFFF", marker_line_width=2, textfont_color=ui.INK, width=0.5)
fig.update_yaxes(tickformat=".0%", title=None); fig.update_xaxes(title=None)
ui.chart(fig, 340)
st.caption("Bars stack to 100% of tracked mentions in that week. The baseline week used consumer web UIs; later weeks use the APIs.")

c1, c2 = st.columns(2, gap="large")
week = st.sidebar.selectbox("Week", sorted(ans.week.unique())[::-1])
cur = ans[ans.week == week]
with c1:
    ui.eyebrow(f"By engine · {week}")
    e = m.share_of_voice(cur, ["engine"]); e["Brand"] = e.entity.map(names)
    fig = px.bar(e, y="engine", x="share", color="Brand", orientation="h", text=e.share.map(lambda v: f"{v:.0%}"),
                 color_discrete_map={names[k]: v for k, v in colors.items()}, category_orders={"Brand": order})
    fig.update_traces(marker_line_color="#FFFFFF", marker_line_width=2, textfont_color=ui.INK)
    fig.update_xaxes(tickformat=".0%", title=None); fig.update_yaxes(title=None)
    ui.chart(fig, 280)
with c2:
    ui.eyebrow(f"By prompt category · {week}")
    c = m.share_of_voice(cur, ["prompt_category"]); c["Brand"] = c.entity.map(names)
    fig = px.bar(c, y="prompt_category", x="share", color="Brand", orientation="h", text=c.share.map(lambda v: f"{v:.0%}"),
                 color_discrete_map={names[k]: v for k, v in colors.items()}, category_orders={"Brand": order})
    fig.update_traces(marker_line_color="#FFFFFF", marker_line_width=2, textfont_color=ui.INK)
    fig.update_xaxes(tickformat=".0%", title=None); fig.update_yaxes(title=None)
    ui.chart(fig, 280)

with st.expander("Table view"):
    t = m.share_of_voice(cur, ["engine", "prompt_category"]); t["share"] = t.share.map(ui.pct)
    st.dataframe(t, hide_index=True, use_container_width=True)
