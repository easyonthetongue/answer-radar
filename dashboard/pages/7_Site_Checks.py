"""Site checks: AI crawler access, llms.txt, schema, titles."""
import streamlit as st

import ui
import metrics as m

ui.setup("Site checks")
brand, entities = ui.brand_picker()
sc = m.load_site_checks()
sc = sc[sc.brand == brand["id"]] if not sc.empty else sc

ui.hero("Site checks", "Can answer engines read the site?",
        "robots.txt rules for AI crawlers, llms.txt, sitemap, structured data and page basics, checked weekly.")
if sc.empty:
    st.info("No site checks yet. They run in the weekly GitHub Action (`python pipeline/check_sites.py`)."); st.stop()
latest = sc[sc.week == sc.week.max()]
ui.stats([((latest.status == s).sum(), label) for s, label in [("pass", "Pass"), ("warn", "Warn"), ("fail", "Fail"), ("info", "Info")]])
st.dataframe(latest[["url", "check", "value", "status", "notes"]].sort_values(["status", "url"]),
             hide_index=True, use_container_width=True, height=560)
