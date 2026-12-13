"""Look and feel for the static site. Inspired by joinvalley.co (warm paper canvas, ink-teal type, hairline panels,
mono uppercase labels, big tight-tracked numbers). Not a copy of their brand.

Rule from N: no faces, people, animals or any animate beings anywhere in the UI. Use type, lines and data only.
Every helper returns an HTML string; every value from data goes through esc().
"""
from __future__ import annotations

import html
import math
import re

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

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

# Categorical series (validated light-mode palette; contrast relief = direct labels + tables).
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
OTHER = "#B7C2C4"

CSS = f"""
*, *::before, *::after {{ box-sizing: border-box; }}
html, body {{ margin: 0; background: {PAPER}; color: {BODY};
  font-family: 'Inter Tight', 'Helvetica Neue', Arial, sans-serif; font-size: 15px; line-height: 1.45; }}
.ar-shell {{ display: grid; grid-template-columns: 248px 1fr; min-height: 100vh; }}
.ar-side {{ background: {CARD}; border-right: 1px solid {LINE}; padding: 28px 18px; position: sticky; top: 0;
  height: 100vh; overflow-y: auto; }}
.ar-side .grp {{ font-size: 13px; font-weight: 500; color: {SLATE}; margin: 18px 0 4px 4px; }}
.ar-side .grp:first-of-type {{ margin-top: 0; }}
.ar-side a.nav {{ display: block; padding: 6px 10px; border-radius: 2px; color: {SLATE}; text-decoration: none; font-size: 14px; }}
.ar-side a.nav:hover {{ background: {TINT}; color: {INK}; }}
.ar-side a.nav.on {{ background: #E9ECEA; color: {INK}; font-weight: 500; }}
.ar-side hr {{ margin: 22px 0 18px; }}
.ar-side label {{ display: block; font-size: 13px; color: {SLATE}; margin: 12px 0 5px; }}
select {{ width: 100%; font: inherit; font-size: 14px; color: {BODY}; background: {CARD}; border: 1px solid {LINE};
  border-radius: 2px; padding: 7px 8px; }}
.ar-main {{ padding: 38px 44px 60px; max-width: 1240px; width: 100%; }}
h1, h2, h3 {{ font-weight: 500; color: {INK}; margin: 0 0 14px; }}
h1 {{ font-size: 52px; letter-spacing: -0.035em; line-height: 1.04; }}
p, li {{ color: {SLATE}; }}
a {{ color: #2F5F93; }}
hr {{ border: 0; border-top: 1px solid {LINE}; }}
.ar-eyebrow {{ font-family: 'JetBrains Mono', monospace; font-size: 11px; letter-spacing: .08em; text-transform: uppercase;
  color: {LABEL}; margin: 26px 0 10px; }}
.ar-hero .ar-eyebrow {{ margin-top: 0; }}
.ar-tag {{ display:inline-block; font-family: 'JetBrains Mono', monospace; font-size: 10.5px; letter-spacing:.07em; text-transform:uppercase;
  border:1px solid {LINE}; background:{CARD}; color:{LABEL}; padding:3px 8px; margin:0 6px 6px 0; border-radius:2px; }}
.ar-tag.warn {{ background:#FFF6E0; border-color:#E8D3A0; color:#6B4E00; }}
.ar-tags {{ margin-bottom: 14px; }}
.ar-lede {{ font-size: 17px; color: {SLATE}; max-width: 760px; line-height: 1.5; margin: 0 0 26px; }}
.ar-panel {{ background:{CARD}; border:1px solid {LINE}; border-radius:2px; padding:16px 20px; margin-bottom:18px; color:{SLATE}; }}
.ar-panel.tint {{ background:{TINT}; }}
.ar-stats {{ display:grid; border:1px solid {LINE}; background:{CARD}; border-radius:2px; margin-bottom:22px; }}
.ar-stat {{ padding:20px 22px; border-right:1px solid {LINE}; min-width: 0; }}
.ar-stat:last-child {{ border-right:none; }}
.ar-num {{ font-size: 44px; font-weight:500; letter-spacing:-0.04em; color:{INK}; line-height:1; overflow-wrap:anywhere; }}
.ar-num.small {{ font-size: 24px; letter-spacing:-0.02em; line-height:1.15; }}
.ar-cap {{ font-size: 13.5px; color:{SLATE}; margin-top:8px; line-height:1.35; }}
.ar-sub {{ font-family:'JetBrains Mono', monospace; font-size:10.5px; letter-spacing:.06em; text-transform:uppercase; color:{MUTED}; margin-top:6px; }}
.ar-row {{ display:grid; grid-template-columns: minmax(64px, 120px) 1fr; gap:6px 16px; padding:10px 0; border-top:1px solid {LINE}; }}
.ar-row .k {{ font-family:'JetBrains Mono', monospace; font-size:11px; letter-spacing:.06em; text-transform:uppercase; color:{LABEL}; padding-top:2px; }}
.ar-row .v {{ color:{BODY}; font-size:14.5px; white-space: pre-line; overflow-wrap:anywhere; }}
.ar-cols {{ display:grid; gap: 32px; align-items: start; }}
.ar-cols > div {{ min-width: 0; }}
.ar-chart {{ background:{CARD}; border:1px solid {LINE}; border-radius:2px; padding: 6px; margin-bottom: 8px; }}
.ar-caption {{ font-size: 13px; color:{MUTED}; margin: 6px 0 18px; }}
.ar-tablewrap {{ overflow:auto; border:1px solid {LINE}; border-radius:2px; background:{CARD}; margin-bottom: 18px; }}
table.ar-table {{ border-collapse: collapse; width: 100%; font-size: 13.5px; }}
.ar-table th {{ position: sticky; top: 0; background:{CARD}; text-align:left; font-family:'JetBrains Mono', monospace; font-size:10.5px;
  font-weight: 500; letter-spacing:.06em; text-transform:uppercase; color:{LABEL}; padding:9px 12px; border-bottom:1px solid {LINE};
  cursor: pointer; white-space: nowrap; user-select: none; }}
.ar-table th:hover {{ color:{INK}; }}
.ar-table th[data-dir="asc"]::after {{ content: " \\2191"; }}
.ar-table th[data-dir="desc"]::after {{ content: " \\2193"; }}
.ar-table td {{ padding:8px 12px; border-bottom:1px solid #EDF1EF; vertical-align: top; color:{BODY}; }}
.ar-table td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
.ar-table td.wide {{ min-width: 320px; }}
.ar-table tr:last-child td {{ border-bottom: none; }}
details.ar-details {{ background:{CARD}; border:1px solid {LINE}; border-radius:2px; margin-bottom:8px; }}
details.ar-details > summary {{ cursor:pointer; padding:11px 16px; color:{INK}; font-size:14.5px; list-style: none; }}
details.ar-details > summary::before {{ content: "+"; display:inline-block; width: 16px; color:{MUTED}; font-family:'JetBrains Mono', monospace; }}
details.ar-details[open] > summary::before {{ content: "\\2212"; }}
details.ar-details > .body {{ padding: 0 16px 12px; }}
.ar-filter {{ display:flex; flex-wrap:wrap; gap: 6px 18px; margin-bottom: 14px; font-size: 14px; color:{SLATE}; }}
.ar-filter label {{ display:flex; gap:6px; align-items:center; cursor:pointer; }}
.ar-tabs {{ display:flex; gap: 2px; border-bottom:1px solid {LINE}; margin-bottom: 16px; }}
.ar-tabs button {{ font-family:'JetBrains Mono', monospace; font-size:11.5px; letter-spacing:.06em; text-transform:uppercase;
  color:{SLATE}; background:none; border:none; border-bottom: 2px solid transparent; padding: 10px 14px; cursor:pointer; }}
.ar-tabs button.on {{ color:{INK}; border-bottom-color:{INK}; }}
.ar-tabpane {{ display:none; }}
.ar-tabpane.on {{ display:block; }}
.ar-foot {{ margin-top: 48px; padding-top: 14px; border-top: 1px solid {LINE}; font-size: 12.5px; color:{MUTED}; }}
@media (max-width: 860px) {{
  .ar-shell {{ grid-template-columns: 1fr; }}
  .ar-side {{ position: static; height: auto; border-right: none; border-bottom: 1px solid {LINE}; }}
  .ar-main {{ padding: 26px 18px 48px; }}
  h1 {{ font-size: 36px; }}
  .ar-cols, .ar-stats {{ grid-template-columns: 1fr !important; }}
  .ar-stat {{ border-right: none; border-bottom: 1px solid {LINE}; }}
}}
"""

# Small, dependency-free behaviour: sortable tables, tabs (resizing charts shown late), pickers, filters.
JS = """
document.querySelectorAll('select[data-go]').forEach(s => s.addEventListener('change', () => { location.href = s.value; }));
document.querySelectorAll('table.ar-table').forEach(t => t.querySelectorAll('th').forEach((th, i) => th.addEventListener('click', () => {
  const dir = th.dataset.dir === 'asc' ? 'desc' : 'asc';
  t.querySelectorAll('th').forEach(h => delete h.dataset.dir); th.dataset.dir = dir;
  const body = t.tBodies[0], rows = [...body.rows];
  const key = r => { const c = r.cells[i]; return c.dataset.sort !== undefined ? c.dataset.sort : c.innerText.trim(); };
  const num = rows.every(r => key(r) === '' || !isNaN(parseFloat(key(r))));
  rows.sort((a, b) => { let x = key(a), y = key(b);
    if (num) { x = x === '' ? -Infinity : parseFloat(x); y = y === '' ? -Infinity : parseFloat(y); return dir === 'asc' ? x - y : y - x; }
    return dir === 'asc' ? x.localeCompare(y) : y.localeCompare(x); });
  rows.forEach(r => body.appendChild(r));
})));
document.querySelectorAll('.ar-tabs').forEach(bar => bar.querySelectorAll('button').forEach(b => b.addEventListener('click', () => {
  bar.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b));
  document.querySelectorAll('.ar-tabpane[data-group="' + bar.dataset.group + '"]').forEach(p => {
    p.classList.toggle('on', p.dataset.tab === b.dataset.tab);
    if (p.dataset.tab === b.dataset.tab && window.Plotly) p.querySelectorAll('.js-plotly-plot').forEach(g => Plotly.Plots.resize(g));
  });
})));
const cats = document.querySelectorAll('.ar-filter input[data-cat]');
cats.forEach(c => c.addEventListener('change', () => {
  const on = new Set([...cats].filter(x => x.checked).map(x => x.dataset.cat));
  document.querySelectorAll('tr[data-cat]').forEach(r => { r.style.display = on.has(r.dataset.cat) ? '' : 'none'; });
}));
const pick = document.querySelector('select[data-show]');
if (pick) { const show = () => document.querySelectorAll('[data-pane="' + pick.dataset.show + '"]').forEach(d => {
  d.style.display = d.dataset.key === pick.value ? '' : 'none'; }); pick.addEventListener('change', show); show(); }
"""

pio.templates["answer_radar"] = go.layout.Template(layout=dict(
    font=dict(family="Inter Tight, Helvetica Neue, Arial, sans-serif", size=13, color=BODY),
    paper_bgcolor=CARD, plot_bgcolor=CARD, colorway=SERIES,
    margin=dict(l=8, r=16, t=36, b=8),
    xaxis=dict(gridcolor="#EDF1EF", linecolor=LINE, zeroline=False, tickfont=dict(color=SLATE), automargin=True),
    yaxis=dict(gridcolor="#EDF1EF", linecolor=LINE, zeroline=False, tickfont=dict(color=SLATE), automargin=True),
    hoverlabel=dict(bgcolor=CARD, bordercolor=LINE, font=dict(color=BODY, family="Inter Tight")),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, font=dict(color=SLATE)),
    title=dict(font=dict(size=15, color=INK)),
    bargap=0.42,
))
pio.templates.default = "answer_radar"

# Emoji are stripped from everything the UI shows: many depict people or animals (N's rule: no animate beings).
_EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍⃣]+")


def clean(text) -> str:
    return "\n".join(" ".join(line.split()) for line in _EMOJI.sub(" ", str(text)).strip().splitlines())


def blank(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x)) or x is pd.NA or x is pd.NaT


def esc(x) -> str:
    return "" if blank(x) else html.escape(clean(x))


def safe_url(u) -> str | None:
    u = "" if blank(u) else str(u).strip()
    return u if u.startswith(("https://", "http://")) else None


def link(u, text: str | None = None) -> str:
    url = safe_url(u)
    if not url:
        return esc(text or u)
    return f'<a href="{html.escape(url)}" target="_blank" rel="noopener noreferrer">{esc(text or url)}</a>'


def pct(x) -> str:
    try:
        return "n/a" if x != x else f"{x * 100:.0f}%"
    except TypeError:
        return "n/a"


def eyebrow(text: str) -> str:
    return f'<div class="ar-eyebrow">{esc(text)}</div>'


def hero(label: str, title: str, lede: str = "") -> str:
    return (f'<div class="ar-hero">{eyebrow(label)}<h1>{esc(title)}</h1>'
            + (f'<p class="ar-lede">{esc(lede)}</p>' if lede else "") + "</div>")


def info(text: str) -> str:
    return f'<div class="ar-panel tint">{text}</div>'


def caption(text: str) -> str:
    return f'<p class="ar-caption">{esc(text)}</p>'


def tags(items: list, kind: str = "") -> str:
    return '<div class="ar-tags">' + "".join(f'<span class="ar-tag {kind}">{esc(i)}</span>' for i in items) + "</div>"


def stats(items: list[tuple]) -> str:
    """items: (value, caption[, sub])"""
    cells = "".join(
        f'<div class="ar-stat"><div class="ar-num{" small" if len(str(v)) > 8 else ""}">{esc(v)}</div>'
        f'<div class="ar-cap">{esc(c)}</div>' + (f'<div class="ar-sub">{esc(s[0])}</div>' if s else "") + "</div>"
        for v, c, *s in items)
    return f'<div class="ar-stats" style="grid-template-columns:repeat({len(items)},1fr)">{cells}</div>'


def rows(pairs: list[tuple[str, str]], raw: bool = False) -> str:
    """raw=True: values are already HTML (callers escape their own data)."""
    return "".join(f'<div class="ar-row"><div class="k">{esc(k)}</div><div class="v">{v if raw else esc(v)}</div></div>'
                   for k, v in pairs)


def cols(widths: list[int], *parts: str) -> str:
    tpl = " ".join(f"{w}fr" for w in widths)
    return f'<div class="ar-cols" style="grid-template-columns:{tpl}">' + "".join(f"<div>{p}</div>" for p in parts) + "</div>"


def details(summary: str, body: str, attrs: str = "") -> str:
    return f'<details class="ar-details"{attrs}><summary>{esc(summary)}</summary><div class="body">{body}</div></details>'


def tabs(group: str, panes: list[tuple[str, str]]) -> str:
    bar = "".join(f'<button type="button" data-tab="{i}" class="{"on" if i == 0 else ""}">{esc(t)}</button>'
                  for i, (t, _) in enumerate(panes))
    body = "".join(f'<div class="ar-tabpane{" on" if i == 0 else ""}" data-group="{group}" data-tab="{i}">{p}</div>'
                   for i, (_, p) in enumerate(panes))
    return f'<div class="ar-tabs" data-group="{group}">{bar}</div>{body}'


def table(df: pd.DataFrame, labels: dict | None = None, links: set = frozenset(), wide: set = frozenset(),
          height: int | None = None, row_attr=None) -> str:
    """Sortable HTML table. labels renames columns; links are URL columns; wide are long-text columns.
    row_attr(row) -> extra attributes for <tr> (already escaped)."""
    if df is None or df.empty:
        return '<p class="ar-caption">No rows.</p>'
    labels = labels or {}
    head = "".join(f"<th>{esc(labels.get(c, c))}</th>" for c in df.columns)
    body = []
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            if c in links:
                cells.append(f"<td>{link(v, 'Link') if safe_url(v) else ''}</td>")
            elif isinstance(v, (int, float)) and not isinstance(v, bool) and not blank(v):
                shown = f"{int(v):,}" if float(v).is_integer() else f"{v:,.1f}"
                cells.append(f'<td class="num" data-sort="{v}">{shown}</td>')
            else:
                cells.append(f'<td class="{"wide" if c in wide else ""}">{esc(v)}</td>')
        body.append(f"<tr{row_attr(r) if row_attr else ''}>{''.join(cells)}</tr>")
    style = f' style="max-height:{height}px"' if height else ""
    return (f'<div class="ar-tablewrap"{style}><table class="ar-table"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def chart(fig, height: int = 360) -> str:
    fig.update_layout(height=height, autosize=True)
    inner = pio.to_html(fig, full_html=False, include_plotlyjs=False, default_width="100%", default_height=f"{height}px",
                        config={"displayModeBar": False, "responsive": True})
    return f'<div class="ar-chart">{inner}</div>'


def entity_colors(brand: dict) -> dict:
    """Color follows the entity, never its rank: brand = slot 1, competitors in config order."""
    ids = [brand["id"], *brand["competitors"]]
    return {eid: SERIES[i % len(SERIES)] for i, eid in enumerate(ids)}
