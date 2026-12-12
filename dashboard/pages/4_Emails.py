"""Marketing emails the brand sends to the tracking inbox."""
import plotly.express as px
import streamlit as st

import ui
import metrics as m

ui.setup("Emails")
brand, entities = ui.brand_picker()
em = m.load_emails()
em = em[em.brand == brand["id"]] if not em.empty else em

ui.hero("Emails", "What the brand says in the inbox.",
        "Every marketing email from the brand's sending domains, read-only. Offers, prices, topics and the "
        "pages each email pushes.")
if em.empty:
    st.info("No emails logged yet."); st.stop()

em = em.sort_values("received_utc", ascending=False)
ui.stats([(len(em), "Emails logged"), ((em.email_type == "promo").sum(), "Promos with an explicit offer"),
          (", ".join(sorted({p for x in em.prices for p in x.split(' | ') if p})) or "none", "Prices mentioned"),
          (em.esp.mode().iloc[0] if em.esp.any() else "unknown", "Email platform")])

c1, c2 = st.columns([2, 3], gap="large")
with c1:
    ui.eyebrow("Email types")
    t = em.email_type.value_counts().rename_axis("type").reset_index(name="emails")
    fig = px.bar(t, x="emails", y="type", orientation="h", text="emails")
    fig.update_traces(marker_color=ui.SERIES[0], marker_cornerradius=4); fig.update_yaxes(title=None); fig.update_xaxes(title=None, dtick=1)
    ui.chart(fig, 220)
with c2:
    ui.eyebrow("Topics across emails")
    tp = em.topics.str.split(" \\| ").explode().loc[lambda s: s != ""].value_counts().rename_axis("topic").reset_index(name="emails")
    fig = px.bar(tp.iloc[::-1], x="emails", y="topic", orientation="h", text="emails")
    fig.update_traces(marker_color=ui.SERIES[0], marker_cornerradius=4); fig.update_yaxes(title=None); fig.update_xaxes(title=None, dtick=1)
    ui.chart(fig, 320)

ui.eyebrow("Log")
for _, r in em.iterrows():
    with st.expander(f"{r.received_utc[:10]} · {r.subject}"):
        ui.tags([r.email_type, r.esp or "esp unknown", f"{r.word_count} words"])
        ui.rows([("From", f"{r.from_name} <{r.from_address}>"), ("Preheader", r.preheader or "–"),
                 ("Offer", r.offer_summary or "–"), ("Topics", r.topics.replace(" | ", ", ") or "–"),
                 ("CTA links", r.cta_urls.replace(" | ", "\n") or "–"), ("UTM source", r.utm_sources or "–")])
        if r.gmail_url:
            st.markdown(f"[Open in Gmail]({r.gmail_url})")
