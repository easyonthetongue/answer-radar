"""Answer Radar dashboard. Run from the repo root:  streamlit run dashboard/app.py

Pages live in dashboard/pages/. Add a page: create the file, then add an st.Page line below.
"""
from pathlib import Path

import streamlit as st

P = Path(__file__).parent / "pages"
st.set_page_config(page_title="Answer Radar", layout="wide", initial_sidebar_state="expanded")
nav = st.navigation({
    "AI answers": [
        st.Page(P / "0_Overview.py", title="Overview", default=True),
        st.Page(P / "1_Scoreboard.py", title="Scoreboard"),
        st.Page(P / "2_Share_of_Voice.py", title="Share of voice"),
        st.Page(P / "3_Citations.py", title="Citations"),
    ],
    "Brand activity": [
        st.Page(P / "4_Emails.py", title="Emails"),
        st.Page(P / "5_Social.py", title="Founder and company content"),
        st.Page(P / "6_Ads.py", title="Paid ads"),
    ],
    "Site": [st.Page(P / "7_Site_Checks.py", title="Site checks")],
})
nav.run()
