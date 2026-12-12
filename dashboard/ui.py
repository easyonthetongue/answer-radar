"""Look and feel. Inspired by joinvalley.co (warm paper canvas, ink-teal type, hairline panels,
mono uppercase labels, big tight-tracked numbers). Not a copy of their brand.

Rule from N: no faces, people, animals or any animate beings anywhere in the UI. Use type, lines and data only.
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

# ---- design tokens ----
PAPER = "#F8F9F7"        # canvas
CARD = "#FFFFFF"
TINT = "#EEF3F2"         # quiet tinted panel
LINE = "#D4DEDB"         # hairline borders
INK = "#1C292D"          # headings, primary buttons
BODY = "#19252E"
SLATE = "#4A5E68"        # secondary text
MUTED = "#7A8C92"
LABEL = "#29495D"        # mono labels
DEEP = "#17272B"         # dark bands

# Categorical series (validated light-mode palette; contrast relief = direct labels + tables).
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
OTHER = "#B7C2C4"

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');
html, body, [class*="css"], .stApp {{ font-family: 'Inter Tight', 'Helvetica Neue', Arial, sans-serif; color: {BODY}; }}
.stApp {{ background: {PAPER}; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stSidebar"] {{ background: {CARD}; border-right: 1px solid {LINE}; }}
[data-testid="stSidebar"] * {{ font-family: 'Inter Tight', sans-serif; }}
.block-container {{ padding-top: 2.2rem; max-width: 1240px; }}
h1, h2, h3 {{ font-family: 'Inter Tight', sans-serif !important; font-weight: 500 !important; color: {INK} !important; }}
h1 {{ font-size: 52px !important; letter-spacing: -0.035em; line-height: 1.04 !important; }}
h2 {{ font-size: 34px !important; letter-spacing: -0.03em; }}
h3 {{ font-size: 22px !important; letter-spacing: -0.02em; }}
p, li {{ color: {SLATE}; }}
.ar-eyebrow {{ font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: .08em; text-transform: uppercase;
  color: {LABEL}; margin: 0 0 10px 0; }}
.ar-tag {{ display:inline-block; font-family: 'JetBrains Mono', monospace; font-size: 10.5px; letter-spacing:.07em; text-transform:uppercase;
  border:1px solid {LINE}; background:{CARD}; color:{LABEL}; padding:3px 8px; margin:0 6px 6px 0; border-radius:2px; }}
.ar-tag.dark {{ background:{INK}; color:#F8F9F7; border-color:{INK}; }}
.ar-tag.warn {{ background:#FFF6E0; border-color:#E8D3A0; color:#6B4E00; }}
.ar-lede {{ font-size: 17px; color: {SLATE}; max-width: 760px; line-height: 1.5; margin: -6px 0 26px 0; }}
.ar-panel {{ background:{CARD}; border:1px solid {LINE}; border-radius:2px; padding:22px 24px; margin-bottom:18px; }}
.ar-panel.tint {{ background:{TINT}; }}
.ar-panel.dark {{ background:{DEEP}; border-color:{DEEP}; }}
.ar-panel.dark * {{ color:#E9EEEC !important; }}
.ar-stats {{ display:grid; gap:0; border:1px solid {LINE}; background:{CARD}; border-radius:2px; margin-bottom:22px; }}
.ar-stat {{ padding:20px 22px; border-right:1px solid {LINE}; }}
.ar-stat:last-child {{ border-right:none; }}
.ar-num {{ font-size: 44px; font-weight:500; letter-spacing:-0.04em; color:{INK}; line-height:1; }}
.ar-cap {{ font-size: 13.5px; color:{SLATE}; margin-top:8px; line-height:1.35; }}
.ar-sub {{ font-family:'JetBrains Mono', monospace; font-size:10.5px; letter-spacing:.06em; text-transform:uppercase; color:{MUTED}; margin-top:6px; }}
.ar-row {{ display:grid; grid-template-columns: minmax(64px, 120px) 1fr; gap:6px 16px; padding:10px 0; border-top:1px solid {LINE}; }}
.ar-row .k {{ font-family:'JetBrains Mono', monospace; font-size:11px; letter-spacing:.06em; text-transform:uppercase; color:{LABEL}; padding-top:2px; }}
.ar-row .v {{ color:{BODY}; font-size:14.5px; }}
.stButton>button, .stDownloadButton>button {{ background:{INK}; color:#fff; border-radius:2px; border:1px solid {INK}; font-weight:500; }}
.stButton>button:hover {{ background:#2A3B40; color:#fff; border-color:#2A3B40; }}
[data-baseweb="select"] > div, .stMultiSelect [data-baseweb="select"] > div {{ border-radius:2px !important; border-color:{LINE} !important; background:{CARD}; }}
[data-testid="stDataFrame"] {{ border:1px solid {LINE}; border-radius:2px; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 2px; border-bottom:1px solid {LINE}; }}
.stTabs [data-baseweb="tab"] {{ font-family:'JetBrains Mono', monospace; font-size:11.5px; letter-spacing:.06em; text-transform:uppercase; color:{SLATE}; }}
.stTabs [aria-selected="true"] {{ color:{INK}; }}
hr {{ border-color:{LINE}; }}
a {{ color:#2F5F93; }}
</style>
"""

pio.templates["answer_radar"] = go.layout.Template(layout=dict(
    font=dict(family="Inter Tight, Helvetica Neue, Arial, sans-serif", size=13, color=BODY),
    paper_bgcolor=CARD, plot_bgcolor=CARD, colorway=SERIES,
    margin=dict(l=8, r=16, t=36, b=8),
    xaxis=dict(gridcolor="#EDF1EF", linecolor=LINE, zeroline=False, tickfont=dict(color=SLATE)),
    yaxis=dict(gridcolor="#EDF1EF", linecolor=LINE, zeroline=False, tickfont=dict(color=SLATE)),
    hoverlabel=dict(bgcolor=CARD, bordercolor=LINE, font=dict(color=BODY, family="Inter Tight")),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(color=SLATE)),
    title=dict(font=dict(size=15, color=INK)),
    bargap=0.42,
))
pio.templates.default = "answer_radar"


def setup(title: str) -> None:
    st.set_page_config(page_title=f"{title} · Answer Radar", layout="wide", initial_sidebar_state="expanded")
    st.markdown(CSS, unsafe_allow_html=True)


# Emoji are stripped from everything the UI shows: many depict people or animals (N's rule: no animate beings).
_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D\u20E3]+")


def clean(text) -> str:
    return " ".join(_EMOJI.sub(" ", str(text)).split())


def esc(x) -> str:
    return html.escape(str(x))


def eyebrow(text: str) -> None:
    st.markdown(f'<div class="ar-eyebrow">{esc(text)}</div>', unsafe_allow_html=True)


def hero(label: str, title: str, lede: str = "") -> None:
    eyebrow(label)
    st.markdown(f"# {title}")
    if lede:
        st.markdown(f'<div class="ar-lede">{esc(lede)}</div>', unsafe_allow_html=True)


def tags(items: list[str], kind: str = "") -> None:
    st.markdown("".join(f'<span class="ar-tag {kind}">{esc(i)}</span>' for i in items), unsafe_allow_html=True)


def stats(items: list[tuple]) -> None:
    """items: (value, caption[, sub])"""
    cells = "".join(
        f'<div class="ar-stat"><div class="ar-num">{esc(v)}</div><div class="ar-cap">{esc(c)}</div>'
        + (f'<div class="ar-sub">{esc(s[0])}</div>' if s else "") + "</div>"
        for v, c, *s in items)
    st.markdown(f'<div class="ar-stats" style="grid-template-columns:repeat({len(items)},1fr)">{cells}</div>',
                unsafe_allow_html=True)


def rows(pairs: list[tuple[str, str]]) -> None:
    st.markdown("".join(f'<div class="ar-row"><div class="k">{esc(k)}</div><div class="v">{esc(v)}</div></div>'
                        for k, v in pairs), unsafe_allow_html=True)


def pct(x) -> str:
    try:
        return "n/a" if x != x else f"{x * 100:.0f}%"
    except TypeError:
        return "n/a"


def entity_colors(brand: dict) -> dict:
    """Color follows the entity, never its rank: brand = slot 1, competitors in config order."""
    ids = [brand["id"], *brand["competitors"]]
    return {eid: SERIES[i % len(SERIES)] for i, eid in enumerate(ids)}


@st.cache_data(ttl=60)
def config():
    from common import load_brands
    return load_brands()


def brand_picker() -> tuple[dict, dict]:
    cfg = config()
    brands = [b for b in cfg["brands"] if b.get("active", True)]
    names = {b["id"]: cfg["entities"][b["id"]]["name"] for b in brands}
    with st.sidebar:
        st.markdown('<div class="ar-eyebrow">Answer Radar</div>', unsafe_allow_html=True)
        bid = st.selectbox("Brand", list(names), format_func=names.get, key="brand")
    return next(b for b in brands if b["id"] == bid), cfg["entities"]


def chart(fig, height: int = 360) -> None:
    fig.update_layout(height=height)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
