"""Ad library checks: Google Ads Transparency, Meta Ad Library, LinkedIn Ad Library."""
import streamlit as st

import ui
import metrics as m

ui.setup("Ads")
brand, entities = ui.brand_picker()
ads = m.load_ads()
ads = ads[ads.brand == brand["id"]] if not ads.empty else ads

ui.hero("Paid ads", "Where the brand pays for attention.",
        "Weekly checks of the public ad libraries. A check that finds nothing is logged as zero, "
        "so silence is a result, not a gap.")
if ads.empty:
    st.info("No ad checks yet."); st.stop()

latest = ads[ads.week == ads.week.max()]
cols = st.columns(3, gap="medium")
for col, plat, label in zip(cols, ["google", "meta", "linkedin"], ["Google", "Meta", "LinkedIn"]):
    p = latest[latest.platform == plat]
    with col:
        if p.empty:
            n, cap = "–", "Not checked"
        elif (p.status == "NOT_COLLECTED").all():
            n, cap = "–", "Not collected"
        else:
            n, cap = int(p.ads_found.fillna(0).max() if p.ad_id.eq("").all() else p.ad_id.ne("").sum()), "ads found"
        ui.stats([(n, f"{label} · {cap}", latest.week.iloc[0])])
        for _, r in p.iterrows():
            ui.rows([("Query", r.library_query), ("Notes", r.notes or "–")])
            st.markdown(f"[Open library]({r.library_url})")

found = ads[ads.ad_id != ""]
if not found.empty:
    ui.eyebrow("Ads")
    st.dataframe(found[["week", "platform", "advertiser", "format", "first_seen", "last_seen", "active", "headline", "body", "cta", "landing_url", "offer"]],
                 hide_index=True, use_container_width=True)
ui.eyebrow("Check history")
st.dataframe(ads[["week", "platform", "status", "ads_found", "library_query", "method", "notes"]], hide_index=True, use_container_width=True)
