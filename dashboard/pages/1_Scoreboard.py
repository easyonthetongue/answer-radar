"""Prompt-by-prompt scoreboard: who got named, where, and whether the brand's site was cited."""
import pandas as pd
import streamlit as st

import ui
import metrics as m

ui.setup("Scoreboard")
brand, entities = ui.brand_picker()
ans = m.load_answers()
ans = ans[ans.brand == brand["id"]] if not ans.empty else ans
if ans.empty:
    st.info("No data yet."); st.stop()
week = st.sidebar.selectbox("Week", sorted(ans.week.unique())[::-1])
wk = ans[ans.week == week]

ui.hero("Scoreboard", "Every prompt, every engine.",
        "Y means the answer named the brand. The number is its position among tracked brands. "
        "A dot means the brand's own site was cited.")

cats = st.multiselect("Prompt categories", sorted(wk.prompt_category.unique()), default=sorted(wk.prompt_category.unique()))
wk = wk[wk.prompt_category.isin(cats)]


def cell(r):
    if r.status != "OK":
        return {"NOT_RUN": "not run", "EXCLUDED": "excluded", "ERROR": "error"}[r.status]
    if r.brand_mentioned == "Y":
        pos = "" if pd.isna(r.brand_position) else f" #{int(r.brand_position)}"
        return f"Y{pos}" + (" ●" if r.brand_cited == "Y" else "")
    return "–" + (" ●" if r.brand_cited == "Y" else "")


grid = wk.assign(cell=wk.apply(cell, axis=1)).pivot_table(
    index=["prompt_id", "prompt_category", "prompt_text"], columns="engine", values="cell", aggfunc="first").reset_index()
grid = grid.rename(columns={"prompt_id": "ID", "prompt_category": "Category", "prompt_text": "Prompt"})
grid.columns.name = None
st.dataframe(grid, hide_index=True, use_container_width=True, height=620)

ui.eyebrow("Drill into one answer")
pick = st.selectbox("Prompt", grid.ID, format_func=lambda p: f"{p} · {grid.set_index('ID').loc[p, 'Prompt']}")
for _, r in wk[wk.prompt_id == pick].iterrows():
    with st.expander(f"{r.engine} · {r.status}" + (f" · named #{int(r.brand_position)}" if r.brand_mentioned == 'Y' and not pd.isna(r.brand_position) else "")):
        ui.rows([("Entities named", r.entities_mentioned.replace(" | ", ", ") or "none"),
                 ("Other brands", r.other_brands.replace(" | ", ", ") or "–"),
                 ("Cited domains", r.cited_domains.replace(" | ", ", ") or "none"),
                 ("Sentiment", r.sentiment or "–"), ("Geo", r.geo or "–"),
                 ("Excerpt", r.answer_excerpt or r.not_run_reason or "–"), ("Notes", r.notes or "–")])
