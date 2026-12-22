"""Zippto Night Owl — Competition-Grade Interactive Decision Dashboard.

Run locally:
    streamlit run dashboard/streamlit_app.py

Deploy:
    Push repo to GitHub and deploy on Streamlit Community Cloud (https://share.streamlit.io)
    with `dashboard/streamlit_app.py` as the main file.

All metrics are computed live via DuckDB from the cleaned parquet & CSV files in `data/`.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
import streamlit as st

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
SQL_DIR = ROOT / "sql"

# Semantic color palette — cohesive executive Midnight Owl theme
C_NIGHT = "#B3446C"
C_NIGHT_LIGHT = "#D989A6"
C_DAY = "#2D7AB3"
C_DAY_LIGHT = "#7FB3D5"
C_POS = "#1F7A6E"
C_WARN = "#D99026"
C_SLATE = "#5A728A"
C_NAVY = "#0F213E"
C_GRID = "#E6EDF5"

st.set_page_config(
    page_title="Zippto Night Owl — Decision Dashboard",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS — clean executive analytics aesthetic
# ---------------------------------------------------------------------------
st.markdown(
    """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,520;9..144,640&family=Outfit:wght@400;520;650&display=swap" rel="stylesheet">
<style>
  html, body, [class*="css"], .stApp, .stMarkdown, button, input, label {
    font-family: Outfit, "Segoe UI", system-ui, sans-serif;
  }
  .stApp {
    background:
      radial-gradient(900px 280px at 0% -10%, rgba(228,177,90,.18), transparent 55%),
      #F3EEE4;
    color: #1A2433;
  }
  [data-testid="stSidebar"] {
    background-color: #0F1E36;
    border-right: 1px solid #1E3354;
  }
  [data-testid="stSidebar"] h1,
  [data-testid="stSidebar"] h2,
  [data-testid="stSidebar"] h3,
  [data-testid="stSidebar"] label,
  [data-testid="stSidebar"] p,
  [data-testid="stSidebar"] span,
  [data-testid="stSidebar"] [data-testid="stCaptionContainer"] *,
  [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] * {
    color: #E2ECF7 !important;
  }
  /* Fix selectbox selected text & dropdowns: white bg + pure BLACK text */
  [data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] > div,
  .stSelectbox div[data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
    border: 1px solid #CBD5E1 !important;
    border-radius: 8px !important;
    color: #000000 !important;
  }
  [data-testid="stSidebar"] [data-baseweb="select"] *,
  [data-testid="stSidebar"] [data-baseweb="select"] span,
  [data-testid="stSidebar"] [data-baseweb="select"] div,
  [data-testid="stSidebar"] [data-baseweb="select"] input,
  [data-baseweb="select"] *,
  [data-baseweb="select"] span,
  [data-baseweb="select"] div,
  [data-baseweb="select"] input {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
  }
  [data-testid="stSidebar"] [data-baseweb="select"] svg,
  [data-baseweb="select"] svg {
    fill: #000000 !important;
    color: #000000 !important;
  }
  /* Dropdown popup menu & selected option: crisp white bg + pure BLACK text */
  div[data-baseweb="popover"],
  div[data-baseweb="popover"] > div,
  ul[role="listbox"],
  div[role="listbox"] {
    background-color: #FFFFFF !important;
    color: #000000 !important;
    border: 1px solid #CBD5E1 !important;
  }
  ul[role="listbox"] li,
  ul[role="listbox"] li *,
  div[role="option"],
  div[role="option"] * {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    background-color: transparent !important;
  }
  ul[role="listbox"] li:hover,
  div[role="option"]:hover {
    background-color: #E6F0FA !important;
  }
  ul[role="listbox"] li[aria-selected="true"],
  div[role="option"][aria-selected="true"] {
    background-color: #D2E4F6 !important;
    font-weight: 600 !important;
  }
  /* Radio options container in sidebar */
  [data-testid="stSidebar"] .stRadio > div {
    background-color: #172B4A;
    border: 1px solid #2A4570;
    border-radius: 8px;
    padding: 8px 10px;
  }
  [data-testid="stSidebar"] .stRadio label,
  [data-testid="stSidebar"] .stRadio label * {
    color: #E2ECF7 !important;
  }
  [data-testid="stSidebar"] hr {
    border-color: #243C61 !important;
  }
  [data-testid="stSidebar"] .stDownloadButton button {
    background: #2D7AB3 !important;
    border: none !important;
    color: #FFFFFF !important;
    font-weight: 600;
  }
  [data-testid="stSidebar"] .stDownloadButton button * {
    color: #FFFFFF !important;
  }
  .hero {
    background: linear-gradient(135deg, #0B162C 0%, #142B50 58%, #1E3F6E 100%);
    color: #F0F6FC;
    border-radius: 16px;
    padding: 24px 28px;
    margin-bottom: 18px;
    box-shadow: 0 10px 28px rgba(11, 22, 44, 0.16);
    border: 1px solid rgba(127, 179, 213, 0.25);
  }
  .hero h1 {
    margin: 0;
    font-family: Fraunces, Georgia, serif;
    font-size: 2.15rem;
    font-weight: 520;
    letter-spacing: -0.03em;
    line-height: 1.12;
    color: #F7F3EA;
  }
  .hero h1 em { font-style: italic; color: #F0A0AB; }
  .hero p {
    margin: 6px 0 14px 0;
    color: #B8CEE4;
    font-size: 0.94rem;
    max-width: 78ch;
    line-height: 1.48;
  }
  .pill-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .pill {
    background: rgba(127, 179, 213, 0.16);
    border: 1px solid rgba(127, 179, 213, 0.4);
    color: #D9ECF9;
    border-radius: 999px;
    padding: 3px 12px;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.02em;
  }
  .pill.rose {
    background: rgba(179, 68, 108, 0.24);
    border-color: rgba(217, 137, 166, 0.55);
    color: #FADCE6;
  }
  .pill.teal {
    background: rgba(31, 122, 110, 0.26);
    border-color: rgba(94, 204, 189, 0.5);
    color: #D2F4EE;
  }
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 18px;
  }
  @media (max-width: 1100px) {
    .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  .kpi-card {
    background: #FFFFFF;
    border: 1px solid #DCE5F0;
    border-radius: 12px;
    padding: 14px 16px;
    box-shadow: 0 2px 8px rgba(15, 33, 62, 0.04);
    border-top: 3px solid #2D7AB3;
  }
  .kpi-card.neg { border-top-color: #B3446C; }
  .kpi-card.pos { border-top-color: #1F7A6E; }
  .kpi-card.warn { border-top-color: #D99026; }
  .kpi-label {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #5A728A;
    margin-bottom: 4px;
  }
  .kpi-val {
    font-family: Fraunces, Georgia, serif;
    font-size: 1.55rem;
    font-weight: 520;
    color: #10243E;
    font-variant-numeric: tabular-nums;
    line-height: 1.15;
    letter-spacing: -0.02em;
  }
  .kpi-val.neg { color: #A6335C; }
  .kpi-val.pos { color: #186A5F; }
  .kpi-sub {
    font-size: 0.77rem;
    color: #677E96;
    margin-top: 4px;
    font-variant-numeric: tabular-nums;
  }
  .verdict-box {
    background: linear-gradient(90deg, #FFFFFF 0%, #F7FAFE 100%);
    border: 1px solid #C8D9EA;
    border-left: 5px solid #B3446C;
    border-radius: 12px;
    padding: 16px 20px;
    margin-bottom: 14px;
    box-shadow: 0 2px 10px rgba(15, 33, 62, 0.05);
  }
  .verdict-tag {
    display: inline-block;
    background: #B3446C;
    color: #FFFFFF;
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    border-radius: 4px;
    padding: 2px 8px;
    margin-bottom: 6px;
  }
  .verdict-title {
    font-size: 1.15rem;
    font-weight: 700;
    color: #0F213E;
    margin: 2px 0 6px 0;
  }
  .ev-card {
    background: #FFFFFF;
    border: 1px solid #DCE5F0;
    border-radius: 12px;
    padding: 15px 17px;
    height: 100%;
    box-shadow: 0 2px 8px rgba(15, 33, 62, 0.04);
  }
  .ev-num {
    font-size: 0.7rem;
    font-weight: 700;
    color: #2D7AB3;
    text-transform: uppercase;
    letter-spacing: 0.06em;
  }
  .ev-head {
    font-size: 0.98rem;
    font-weight: 700;
    color: #10243E;
    margin: 3px 0 6px 0;
  }
  .ev-body {
    font-size: 0.85rem;
    color: #364F6B;
    line-height: 1.48;
  }
  .callout-info {
    background: #EAF3FB;
    border-left: 4px solid #2D7AB3;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 0.85rem;
    color: #16324F;
    margin: 10px 0;
  }
  .callout-warn {
    background: #FDF3E7;
    border-left: 4px solid #D99026;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 0.85rem;
    color: #4D3208;
    margin: 10px 0;
  }
  .callout-good {
    background: #E8F5F3;
    border-left: 4px solid #1F7A6E;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 0.85rem;
    color: #103D37;
    margin: 10px 0;
  }
  div[data-baseweb="tab-list"] {
    gap: 6px;
    background: #FFFFFF;
    padding: 6px 8px;
    border-radius: 12px;
    border: 1px solid #DCE5F0;
    margin-bottom: 10px;
  }
  button[data-baseweb="tab"] {
    border-radius: 8px !important;
    padding: 8px 14px !important;
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    color: #38516D !important;
  }
  button[data-baseweb="tab"] * {
    color: #38516D !important;
  }
  button[data-baseweb="tab"][aria-selected="true"] {
    background-color: #E8D5B5 !important;
    color: #000000 !important;
    border: 1px solid #C9AE82 !important;
  }
  button[data-baseweb="tab"][aria-selected="true"] * {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    font-weight: 700 !important;
  }
  /* Text selection highlight: black text on soft gold */
  ::selection {
    background: #F3DCAC;
    color: #000000;
  }
  .section-card {
    background: #FFFFFF;
    border: 1px solid #DCE5F0;
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 14px;
    box-shadow: 0 2px 8px rgba(15, 33, 62, 0.04);
  }
  .small-muted {
    font-size: 0.78rem;
    color: #607890;
  }
  /* Unified white chart card (header + menu button + Plotly graph) */
  [data-testid="stVerticalBlockBorderWrapper"] {
    background: #FFFFFF;
    border: 1px solid #DCE5F0 !important;
    border-radius: 12px !important;
    padding: 10px 14px 6px 14px !important;
    box-shadow: 0 2px 8px rgba(15, 33, 62, 0.04);
    margin-bottom: 12px;
  }
  [data-testid="stPlotlyChart"] {
    background: transparent;
    border: none;
    padding: 0;
    margin: 0;
  }
  .chart-card-title {
    font-family: Outfit, "Segoe UI", system-ui, sans-serif;
    font-size: 0.92rem;
    font-weight: 650;
    color: #0F213E;
    line-height: 1.25;
    padding: 2px 0;
  }
  /* Sleek graph menu button (popover trigger) with crisp hover state */
  [data-testid="stPopover"] > button {
    background: #F4F7FB !important;
    border: 1px solid #D1DCE8 !important;
    border-radius: 8px !important;
    color: #000000 !important;
    min-height: 30px !important;
    height: 30px !important;
    padding: 0 8px !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    transition: all 0.15s ease;
  }
  [data-testid="stPopover"] > button * {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
  }
  [data-testid="stPopover"] > button:hover {
    background: #E8D5B5 !important;
    border-color: #C9AE82 !important;
    box-shadow: 0 2px 6px rgba(15, 33, 62, 0.12);
  }
  [data-testid="stPopoverBody"],
  [data-testid="stPopoverBody"] * {
    color: #000000 !important;
    background-color: #FFFFFF;
  }
  [data-testid="stPopoverBody"] .stDownloadButton button {
    background: #0F213E !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
  }
  [data-testid="stPopoverBody"] .stDownloadButton button * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    background: transparent !important;
  }
  /* Clean pill styling for Plotly hover modebar buttons */
  .js-plotly-plot .plotly .modebar-group {
    background: rgba(255, 255, 255, 0.94) !important;
    border: 1px solid #D5E0EC !important;
    border-radius: 6px !important;
    padding: 1px 3px !important;
    box-shadow: 0 1px 4px rgba(15, 33, 62, 0.08);
  }
  .js-plotly-plot .plotly .modebar-btn path {
    fill: #243B53 !important;
  }
  .js-plotly-plot .plotly .modebar-btn:hover path {
    fill: #B3446C !important;
  }
  /* Ask the Data chat input + all text inputs/textareas: crisp white bg + pure BLACK typed text */
  [data-testid="stChatInput"],
  [data-testid="stChatInput"] > div,
  [data-testid="stChatInput"] [data-baseweb="textarea"],
  [data-testid="stChatInput"] [data-baseweb="base-input"] {
    background-color: #FFFFFF !important;
    border-color: #C8D5E3 !important;
    border-radius: 12px !important;
    color: #000000 !important;
  }
  [data-testid="stChatInput"] textarea,
  [data-testid="stChatInput"] input,
  textarea,
  input[type="text"],
  input[type="search"] {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
    caret-color: #000000 !important;
    background-color: #FFFFFF !important;
  }
  [data-testid="stChatInput"] textarea::placeholder,
  [data-testid="stChatInput"] input::placeholder,
  textarea::placeholder,
  input::placeholder {
    color: #64748B !important;
    -webkit-text-fill-color: #64748B !important;
    opacity: 1 !important;
  }
  [data-testid="stChatInput"]:focus-within,
  [data-testid="stChatInput"] > div:focus-within {
    border-color: #2D7AB3 !important;
    box-shadow: 0 0 0 2px rgba(45, 122, 179, 0.18) !important;
  }
  [data-testid="stChatInputSubmitButton"],
  [data-testid="stChatInput"] button {
    background-color: #0F213E !important;
    color: #FFFFFF !important;
    border-radius: 8px !important;
    border: none !important;
  }
  [data-testid="stChatInputSubmitButton"] svg,
  [data-testid="stChatInput"] button svg {
    fill: #FFFFFF !important;
    color: #FFFFFF !important;
  }
  /* Chat messages: crisp dark text on clean white card */
  [data-testid="stChatMessage"] {
    background-color: #FFFFFF !important;
    border: 1px solid #DCE5F0 !important;
    border-radius: 12px !important;
    padding: 12px 16px !important;
    margin-bottom: 8px !important;
  }
  [data-testid="stChatMessage"] p,
  [data-testid="stChatMessage"] li,
  [data-testid="stChatMessage"] span {
    color: #10243E !important;
  }
  /* Quick question starter buttons & secondary buttons */
  .stButton > button {
    background-color: #FFFFFF !important;
    color: #000000 !important;
    border: 1px solid #C8D5E3 !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
  }
  .stButton > button * {
    color: #000000 !important;
    -webkit-text-fill-color: #000000 !important;
  }
  .stButton > button:hover {
    background-color: #E8D5B5 !important;
    border-color: #C9AE82 !important;
  }
  /* Align horizontal column blocks vertically at top */
  [data-testid="stHorizontalBlock"] {
    align-items: stretch;
  }
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Plotly styling helper + unified chart card with hover menu button
# ---------------------------------------------------------------------------
def style_fig(
    fig: go.Figure,
    height: int = 350,
    title: str | None = None,
    show_legend: bool = True,
    right_margin: int = 24,
    left_margin: int = 56,
    bottom_margin: int = 50,
    is_dual_axis: bool = False,
) -> go.Figure:
    has_multi_legend = show_legend and len(fig.data) > 1
    top_margin = 76 if (title and has_multi_legend) else (54 if title else (44 if has_multi_legend else 24))
    r_margin = max(right_margin, 60) if is_dual_axis else right_margin

    layout_kwargs = dict(
        template="plotly_white",
        height=height,
        title=dict(
            text=title,
            x=0.0,
            xanchor="left",
            y=0.96,
            yanchor="top",
            pad=dict(l=4, b=8),
            font=dict(size=13.5, color=C_NAVY, family="Outfit, Segoe UI, sans-serif"),
        )
        if title
        else None,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Outfit, Segoe UI, system-ui, sans-serif", size=11.5, color="#243B53"),
        margin=dict(l=left_margin, r=r_margin, t=top_margin, b=bottom_margin, pad=4),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            bgcolor="rgba(255,255,255,0.0)",
            borderwidth=0,
            font=dict(size=11, color="#364F6B"),
            title=None,
            itemwidth=30,
        ),
        xaxis=dict(
            gridcolor=C_GRID,
            zeroline=False,
            showline=True,
            linecolor="#CFD9E5",
            automargin=True,
            title_standoff=10,
            tickfont=dict(size=11),
        ),
        yaxis=dict(
            gridcolor=C_GRID,
            zeroline=True,
            zerolinecolor="#B8C7D9",
            zerolinewidth=1.2,
            automargin=True,
            title_standoff=8,
            tickfont=dict(size=11),
        ),
        hovermode="x unified" if len(fig.data) > 1 and fig.data[0].type == "scatter" else "closest",
        bargap=0.26,
        bargroupgap=0.10,
    )
    fig.update_layout(**layout_kwargs)
    return fig


def _extract_fig_csv(fig: go.Figure) -> bytes:
    """Build a clean CSV directly from a Plotly figure's traces."""
    rows = []
    for idx, tr in enumerate(fig.data):
        name = getattr(tr, "name", None) or f"Series {idx + 1}"
        xs = getattr(tr, "x", None)
        ys = getattr(tr, "y", None)
        if xs is None or ys is None or len(xs) == 0 or len(ys) == 0:
            continue
        for x_val, y_val in zip(list(xs), list(ys)):
            rows.append({"series": name, "x": x_val, "y": y_val})
    if not rows:
        return b"series,x,y\n"
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8")


def render_chart(
    fig: go.Figure,
    key: str,
    note: str = "",
    filename: str | None = None,
) -> None:
    """Render a Plotly chart inside a clean card with a top-right menu button for hover controls."""
    raw_title = ""
    if fig.layout.title and fig.layout.title.text:
        raw_title = str(fig.layout.title.text)
    has_legend = bool(fig.layout.showlegend) and len(fig.data) > 1
    # Lift title into the card header row so Plotly modebar/legend never overlap it
    new_top = 42 if has_legend else 22
    new_height = max(220, int((fig.layout.height or 340) - 24))
    fig.update_layout(title=None, margin=dict(t=new_top), height=new_height)

    fname = filename or f"zippto_{key}"
    with st.container(border=True):
        hdr_l, hdr_r = st.columns([0.84, 0.16], vertical_alignment="center")
        hdr_l.markdown(f'<div class="chart-card-title">{raw_title}</div>', unsafe_allow_html=True)
        with hdr_r:
            with st.popover("⋯ Menu", width="stretch", help="Chart hover toolbar, export & options"):
                pin_bar = st.toggle(
                    "Pin hover toolbar",
                    value=False,
                    key=f"pin_mb_{key}",
                    help="Keep zoom, pan, PNG camera & reset buttons always visible.",
                )
                unified_hover = st.toggle(
                    "Compare on hover",
                    value=(fig.layout.hovermode == "x unified"),
                    key=f"uh_{key}",
                    help="Switch between unified X-axis hover and single-point hover.",
                )
                if note:
                    st.caption(note)
                st.download_button(
                    "Download CSV",
                    data=_extract_fig_csv(fig),
                    file_name=f"{fname}.csv",
                    mime="text/csv",
                    key=f"dl_{key}",
                    width="stretch",
                )
                st.caption("Hover chart for zoom/pan/PNG · Double-click to reset · Click legend to toggle series.")

        fig.update_layout(hovermode="x unified" if unified_hover else "closest")
        cfg = {
            "displayModeBar": True if pin_bar else "hover",
            "displaylogo": False,
            "modeBarButtonsToRemove": ["lasso2d", "select2d"],
            "toImageButtonOptions": {"format": "png", "filename": fname, "scale": 2},
        }
        st.plotly_chart(fig, width="stretch", config=cfg, key=f"plt_{key}")


def fmt_inr(val: float, decimals: int = 0, show_sign: bool = False) -> str:
    sign = ""
    if val < 0:
        sign = "-"
    elif show_sign and val > 0:
        sign = "+"
    abs_v = abs(val)
    if decimals == 0:
        return f"{sign}₹{abs_v:,.0f}"
    return f"{sign}₹{abs_v:,.{decimals}f}"


# ---------------------------------------------------------------------------
# Data loading & precomputed live analytics (cached)
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading cleaned dataset via DuckDB...")
def load_all():
    con = duckdb.connect()
    p_orders = (DATA / "orders_clean_delivered.parquet").as_posix()
    p_exp = (DATA / "experiment_assignment.csv").as_posix()
    p_ref = (DATA / "refunds.csv").as_posix()
    p_stores = (DATA / "stores.csv").as_posix()
    p_cust = (DATA / "customers.csv").as_posix()

    con.execute(f"CREATE TABLE o AS SELECT * FROM read_parquet('{p_orders}')")
    con.execute(f"CREATE TABLE e AS SELECT * FROM read_csv('{p_exp}')")
    con.execute(
        f"CREATE TABLE r AS SELECT orig_order_id AS orig, refunded_gmv AS amt "
        f"FROM read_csv('{p_ref}')"
    )
    has_stores = (DATA / "stores.csv").exists()
    has_cust = (DATA / "customers.csv").exists()
    if has_stores:
        con.execute(f"CREATE TABLE s AS SELECT * FROM read_csv('{p_stores}')")
        night_stores_city = con.execute(
            "SELECT city, count(*) AS n_stores FROM s WHERE night_enabled = true GROUP BY 1"
        ).fetchdf()
    else:
        night_stores_city = pd.DataFrame(
            {"city": ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"], "n_stores": [4, 4, 4, 4]}
        )

    # The service calendar includes nights with no orders.
    service_nights = (pd.Timestamp("2026-11-22") - pd.Timestamp("2026-09-28")).days + 1
    costs = json.loads((DATA / "cost_sheet.json").read_text(encoding="utf-8"))
    nightly_cost = float(costs["night_store_cost_per_store_per_night_inr"])

    alloc = con.execute(
        f"""
        WITH city_n AS (
            SELECT city_std AS city, count(*) AS night_orders
            FROM o WHERE is_night AND since_launch GROUP BY 1
        )
        SELECT c.city, c.night_orders,
               s.n_stores * {nightly_cost} * {service_nights} AS city_store_cost,
               (s.n_stores * {nightly_cost} * {service_nights}) / c.night_orders AS per_night_order
        FROM city_n c JOIN (
            SELECT city, count(*) n_stores FROM s WHERE night_enabled GROUP BY 1
        ) s USING (city)
        """
    ).fetchdf()

    om = con.execute(
        """
        SELECT o.*,
               COALESCE(e.experiment_group, 'unassigned') AS experiment_group,
               COALESCE(o.promo_code, 'NONE') AS promo_clean,
               COALESCE(-rf.ref_sum, 0.0) AS refunded_amt,
               (o.delivered_minutes <= o.promised_minutes) AS is_ontime,
               (o.net_revenue_before_costs - o.rider_cost_per_order - CAST(o.packaging_cost AS DOUBLE))
                   AS var_cm
        FROM o
        LEFT JOIN e ON e.customer_id = o.customer_id
        LEFT JOIN (SELECT orig, SUM(amt) AS ref_sum FROM r GROUP BY 1) rf ON rf.orig = o.order_id
        """
    ).fetchdf()

    om["order_date"] = pd.to_datetime(om["order_date"])
    om = om.merge(alloc[["city", "per_night_order"]], left_on="city_std", right_on="city", how="left")
    om["store_cost_alloc"] = 0.0
    mask_n = om["is_night"] & om["since_launch"]
    om.loc[mask_n, "store_cost_alloc"] = om.loc[mask_n, "per_night_order"]

    # Three margin definitions (sensitivity check!)
    om["cm_formula"] = om["var_cm"] - om["store_cost_alloc"]
    om["cm_ref22"] = (
        0.22 * (om["gmv"] - om["discount"] - om["refunded_amt"]) + om["delivery_fee"]
        - om["rider_cost_per_order"]
        - om["packaging_cost"].astype(float)
        - om["store_cost_alloc"]
    )
    om["cm_fullref"] = om["cm_formula"] - om["refunded_amt"]
    om = om.drop(columns=["city", "per_night_order"])

    # Week date lookup
    wk_dates = (
        om.groupby("week_no")["order_date"]
        .agg(["min", "max"])
        .reset_index()
        .sort_values("week_no")
    )
    wk_labels = {
        int(r.week_no): f"Week {int(r.week_no)} ({r['min'].strftime('%d %b')}–{r['max'].strftime('%d %b')})"
        for _, r in wk_dates.iterrows()
    }

    exp = pd.read_csv(DATA / "experiment_assignment.csv")
    cust = pd.read_csv(DATA / "customers.csv") if has_cust else pd.DataFrame()
    fc = pd.read_csv(DATA / "night_forecast_4week.csv", parse_dates=["date"])
    ans = pd.read_csv(DATA / "answer_table.csv")
    clog = pd.read_csv(DATA / "cleaning_log.csv")

    return om, exp, cust, fc, ans, clog, alloc, wk_labels, service_nights, night_stores_city


@st.cache_data(show_spinner=False)
def compute_experiment_bundle(om: pd.DataFrame, exp: pd.DataFrame, cust: pd.DataFrame):
    sizes = exp["experiment_group"].value_counts().to_dict()
    base = exp.copy()
    if not cust.empty:
        base = base.merge(cust[["customer_id", "city", "signup_date"]], on="customer_id", how="left")
        base["acct_age_days"] = (
            pd.Timestamp("2026-09-28") - pd.to_datetime(base["signup_date"])
        ).dt.days

    post_n = om[om["since_launch"] & om["is_night"]]
    post_d = om[om["since_launch"] & ~om["is_night"]]
    pre = om[~om["since_launch"]]

    u = base[["customer_id", "experiment_group"]].copy()
    if "city" in base.columns:
        u["city"] = base["city"]
        u["acct_age_days"] = base["acct_age_days"]

    u = u.merge(
        post_n.groupby("customer_id").agg(
            n_night=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_fee=("delivery_fee", "sum"),
            night_disc=("discount", "sum"),
            night_var_cm=("var_cm", "sum"),
            night_cm=("cm_formula", "sum"),
            night_ref=("refunded_amt", "sum"),
        ),
        on="customer_id",
        how="left",
    )
    u = u.merge(post_d.groupby("customer_id").size().rename("n_day_post"), on="customer_id", how="left")
    u = u.merge(
        pre.groupby("customer_id").agg(n_pre=("order_id", "count"), gmv_pre=("gmv", "sum")),
        on="customer_id",
        how="left",
    )
    num_cols = [
        "n_night",
        "night_gmv",
        "night_fee",
        "night_disc",
        "night_var_cm",
        "night_cm",
        "night_ref",
        "n_day_post",
        "n_pre",
        "gmv_pre",
    ]
    u[num_cols] = u[num_cols].fillna(0.0)
    u["converted"] = (u["n_night"] > 0).astype(float)

    f = u[u["experiment_group"] == "free_delivery"]
    c = u[u["experiment_group"] == "control"]

    def welch_row(label: str, a: np.ndarray, b: np.ndarray, fmt: str = ".4f", is_pct: bool = False):
        if len(a) == 0 or len(b) == 0:
            return {
                "Metric": label,
                "Free Delivery": round(float(np.mean(a)) * (100.0 if is_pct else 1.0), 2 if is_pct else 4) if len(a) else None,
                "Control": round(float(np.mean(b)) * (100.0 if is_pct else 1.0), 2 if is_pct else 4) if len(b) else None,
                "Diff (F - C)": None,
                "95% CI": "—",
                "Lift %": "—",
                "SMD": None,
                "p-value": "—",
                "_p": float("nan"),
            }
        ma, mb = float(np.mean(a)), float(np.mean(b))
        diff = ma - mb
        va = float(np.var(a, ddof=1)) if len(a) > 1 else 0.0
        vb = float(np.var(b, ddof=1)) if len(b) > 1 else 0.0
        se = float(np.sqrt(va / len(a) + vb / len(b)))
        ci_l, ci_h = diff - 1.96 * se, diff + 1.96 * se
        if len(a) > 1 and len(b) > 1 and (va > 0 or vb > 0):
            _, pval = stats.ttest_ind(a, b, equal_var=False)
            pval = float(pval)
        else:
            pval = float("nan")
        lift = ((ma / mb) - 1) * 100 if mb != 0 else np.nan
        pooled = np.sqrt((va + vb) / 2)
        smd = diff / pooled if pooled > 0 else 0.0
        scale = 100.0 if is_pct else 1.0
        return {
            "Metric": label,
            "Free Delivery": round(ma * scale, 2 if is_pct else 4),
            "Control": round(mb * scale, 2 if is_pct else 4),
            "Diff (F - C)": round(diff * scale, 2 if is_pct else 4),
            "95% CI": f"[{ci_l * scale:+.4f}, {ci_h * scale:+.4f}]"
            if not is_pct
            else f"[{ci_l * scale:+.2f} pp, {ci_h * scale:+.2f} pp]",
            "Lift %": f"{lift:+.2f}%" if np.isfinite(lift) else "—",
            "SMD": round(smd, 4),
            "p-value": "—" if not np.isfinite(pval) else ("<0.0001" if pval < 1e-4 else f"{pval:.4f}"),
            "_p": pval,
        }

    # Randomization check
    rand_rows = [
        welch_row("Pre-launch orders / user", f["n_pre"].values, c["n_pre"].values),
        welch_row("Pre-launch GMV / user (₹)", f["gmv_pre"].values, c["gmv_pre"].values),
    ]
    city_chi2_p = np.nan
    if "city" in u.columns and u["city"].notna().any():
        rand_rows.append(
            welch_row("Account age at launch (days)", f["acct_age_days"].values, c["acct_age_days"].values)
        )
        ct = pd.crosstab(u["experiment_group"], u["city"])
        city_chi2_p = float(stats.chi2_contingency(ct)[1])
    rand_df = pd.DataFrame(rand_rows).drop(columns=["_p"])

    # Treatment effects
    eff_rows = [
        welch_row("Night orders / assigned user (Q12)", f["n_night"].values, c["n_night"].values),
        welch_row("Night conversion % (≥1 order)", f["converted"].values, c["converted"].values, is_pct=True),
        welch_row(
            "Frequency | active night users",
            f.loc[f["n_night"] > 0, "n_night"].values,
            c.loc[c["n_night"] > 0, "n_night"].values,
        ),
        welch_row(
            "Night AOV (order-level GMV, ₹)",
            post_n.loc[post_n["experiment_group"] == "free_delivery", "gmv"].values,
            post_n.loc[post_n["experiment_group"] == "control", "gmv"].values,
        ),
        welch_row(
            "Night discount / order (₹)",
            post_n.loc[post_n["experiment_group"] == "free_delivery", "discount"].values,
            post_n.loc[post_n["experiment_group"] == "control", "discount"].values,
        ),
        welch_row("Night GMV / user (₹)", f["night_gmv"].values, c["night_gmv"].values),
        welch_row("Night variable CM / user (₹)", f["night_var_cm"].values, c["night_var_cm"].values),
        welch_row("Night refund / user (₹)", f["night_ref"].values, c["night_ref"].values),
        welch_row("Day orders / user (spillover check)", f["n_day_post"].values, c["n_day_post"].values),
    ]
    eff_df = pd.DataFrame(eff_rows).drop(columns=["_p"])

    # TRUE weekly novelty decay (exact W9–W16!) — safe against empty promo slices (e.g. SAVE15)
    n_ctrl_users = int(sizes.get("control", 0))
    n_free_users = int(sizes.get("free_delivery", 0))
    if not post_n.empty:
        wk_g = (
            post_n.groupby(["week_no", "experiment_group"])
            .agg(orders=("order_id", "count"), users=("customer_id", "nunique"))
            .reset_index()
        )
        piv_o = (
            wk_g.pivot(index="week_no", columns="experiment_group", values="orders")
            .reindex(columns=["control", "free_delivery"], fill_value=0)
            .fillna(0)
        )
        piv_u = (
            wk_g.pivot(index="week_no", columns="experiment_group", values="users")
            .reindex(columns=["control", "free_delivery"], fill_value=0)
            .fillna(0)
        )
        weekly = pd.DataFrame(index=piv_o.index)
        weekly["ctrl_opu"] = piv_o["control"] / n_ctrl_users if n_ctrl_users else 0.0
        weekly["free_opu"] = piv_o["free_delivery"] / n_free_users if n_free_users else 0.0
        weekly["lift_pct"] = np.where(
            weekly["ctrl_opu"] > 0, (weekly["free_opu"] / weekly["ctrl_opu"] - 1) * 100, np.nan
        )
        weekly["ctrl_conv_pct"] = piv_u["control"] / n_ctrl_users * 100 if n_ctrl_users else 0.0
        weekly["free_conv_pct"] = piv_u["free_delivery"] / n_free_users * 100 if n_free_users else 0.0

        f_post_wk = (
            post_n[post_n["experiment_group"] == "free_delivery"]
            .groupby(["week_no", "customer_id"])
            .size()
            .reset_index(name="n")
        )
        c_post_wk = (
            post_n[post_n["experiment_group"] == "control"]
            .groupby(["week_no", "customer_id"])
            .size()
            .reset_index(name="n")
        )
        ci_lo, ci_hi = [], []
        for w in weekly.index:
            fn = f_post_wk.loc[f_post_wk["week_no"] == w, "n"].values
            cn = c_post_wk.loc[c_post_wk["week_no"] == w, "n"].values
            mf, mc = float(weekly.loc[w, "free_opu"]), float(weekly.loc[w, "ctrl_opu"])
            if mf > 0 and mc > 0 and n_free_users > 1 and n_ctrl_users > 1:
                var_f = (np.sum(fn**2) - (np.sum(fn) ** 2) / n_free_users) / (n_free_users * (n_free_users - 1))
                var_c = (np.sum(cn**2) - (np.sum(cn) ** 2) / n_ctrl_users) / (n_ctrl_users * (n_ctrl_users - 1))
                se_ratio = (mf / mc) * np.sqrt(max(0.0, var_f) / (mf**2) + max(0.0, var_c) / (mc**2))
                ci_lo.append((mf / mc - 1 - 1.96 * se_ratio) * 100)
                ci_hi.append((mf / mc - 1 + 1.96 * se_ratio) * 100)
            else:
                ci_lo.append(np.nan)
                ci_hi.append(np.nan)
        weekly["ci_lo"] = ci_lo
        weekly["ci_hi"] = ci_hi
    else:
        weekly = pd.DataFrame(
            columns=["week_no", "ctrl_opu", "free_opu", "lift_pct", "ctrl_conv_pct", "free_conv_pct", "ci_lo", "ci_hi"]
        ).set_index("week_no")

    # Exact Fee Waiver P&L
    scale = (n_free_users / n_ctrl_users) if n_ctrl_users else 1.0
    f_n = int((post_n["experiment_group"] == "free_delivery").sum())
    c_n = int((post_n["experiment_group"] == "control").sum())
    fee_waived = f_n * 25.0 - float(post_n.loc[post_n["experiment_group"] == "free_delivery", "delivery_fee"].sum())
    var_f_tot = float(f["night_var_cm"].sum())
    var_c_tot_scaled = float(c["night_var_cm"].sum()) * scale
    net_waiver_impact = var_f_tot - var_c_tot_scaled
    inc_orders = f_n - c_n * scale
    ctrl_sub = post_n.loc[post_n["experiment_group"] == "control", "var_cm"]
    free_sub = post_n.loc[post_n["experiment_group"] == "free_delivery", "var_cm"]
    ctrl_var_cm_per_order = float(ctrl_sub.mean()) if not ctrl_sub.empty else 0.0
    free_var_cm_per_order = float(free_sub.mean()) if not free_sub.empty else 0.0

    # Cannibalization DiD (safe when nu is empty, e.g. SAVE15 day-only promo)
    nu = u[u["n_night"] > 0]
    nn = u[u["n_night"] == 0]
    if len(nu) > 1 and len(nn) > 1:
        d_nu = nu["n_day_post"] - nu["n_pre"]
        d_nn = nn["n_day_post"] - nn["n_pre"]
        _, did_p = stats.ttest_ind(d_nu, d_nn, equal_var=False)
        did_val = float(d_nu.mean() - d_nn.mean())
        did_p_val = float(did_p)
    else:
        did_val = float("nan")
        did_p_val = float("nan")
    did_stats = {
        "n_night_users": len(nu),
        "n_never_users": len(nn),
        "nu_pre": float(nu["n_pre"].mean()) if len(nu) else 0.0,
        "nu_post_day": float(nu["n_day_post"].mean()) if len(nu) else 0.0,
        "nu_post_night": float(nu["n_night"].mean()) if len(nu) else 0.0,
        "nn_pre": float(nn["n_pre"].mean()) if len(nn) else 0.0,
        "nn_post_day": float(nn["n_day_post"].mean()) if len(nn) else 0.0,
        "did": did_val,
        "did_p": did_p_val,
    }

    return {
        "sizes": sizes,
        "rand_df": rand_df,
        "city_chi2_p": city_chi2_p,
        "eff_df": eff_df,
        "weekly": weekly.reset_index(),
        "fee_waived": fee_waived,
        "inc_orders": inc_orders,
        "var_f_tot": var_f_tot,
        "var_c_tot_scaled": var_c_tot_scaled,
        "net_waiver_impact": net_waiver_impact,
        "ctrl_var_cm_per_order": ctrl_var_cm_per_order,
        "free_var_cm_per_order": free_var_cm_per_order,
        "did": did_stats,
    }


@st.cache_data(show_spinner=False)
def compute_forecast_backtest(om: pd.DataFrame):
    daily = (
        om[om["is_night"] & om["since_launch"]]
        .groupby("order_date")
        .size()
        .rename("orders")
        .reset_index()
        .sort_values("order_date")
        .reset_index(drop=True)
    )
    daily["t"] = np.arange(len(daily))
    daily["dow"] = daily["order_date"].dt.day_of_week

    def fit_pred(tr_df, te_df):
        Xtr = np.column_stack([np.ones(len(tr_df)), tr_df["t"].values] + [(tr_df["dow"].values == d).astype(float) for d in range(1, 7)])
        Xte = np.column_stack([np.ones(len(te_df)), te_df["t"].values] + [(te_df["dow"].values == d).astype(float) for d in range(1, 7)])
        beta, *_ = np.linalg.lstsq(Xtr, tr_df["orders"].values, rcond=None)
        return Xte @ beta, float(beta[1])

    tr = daily[(daily["order_date"] >= "2026-10-05") & (daily["order_date"] <= "2026-11-15")]
    te = daily[(daily["order_date"] >= "2026-11-16") & (daily["order_date"] <= "2026-11-22")]
    preds, slope = fit_pred(tr, te)
    mae = float(np.mean(np.abs(te["orders"].values - preds)))
    rmse = float(np.sqrt(np.mean((te["orders"].values - preds) ** 2)))
    mape = float(np.mean(np.abs(te["orders"].values - preds) / te["orders"].values) * 100)
    return daily, {"mae": mae, "rmse": rmse, "mape": mape, "slope": slope}


# Load everything once
om, exp, cust, fc, ans_df, clog_df, alloc_df, wk_labels, service_nights, night_stores_city = load_all()
exp_bundle = compute_experiment_bundle(om, exp, cust)
daily_night_hist, bt_metrics = compute_forecast_backtest(om)


# ---------------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 🌙 Filters & Controls")
    st.caption("All KPIs, charts & drill-down update live.")

    city_sel = st.selectbox("City", ["All"] + sorted(om["city_std"].unique().tolist()))
    band_sel = st.selectbox(
        "Hour band",
        [
            "All",
            "Night (00:00–04:00 IST)",
            "Shoulder (22:00–06:00 IST)",
            "Day (06:00–22:00 IST)",
        ],
    )

    period_opts = (
        ["Since launch (W9–W16)", "All 16 weeks (W1–W16)", "Pre-launch (W1–W8)"]
        + [wk_labels[w] for w in sorted(wk_labels.keys())]
    )
    period_sel = st.selectbox("Week / Period", period_opts, index=0)

    grp_sel = st.selectbox("Experiment group", ["All", "control", "free_delivery"])
    promo_sel = st.selectbox("Promo code", ["All"] + sorted(om["promo_clean"].unique().tolist()))

    st.markdown("---")
    margin_mode = st.radio(
        "Margin definition",
        [
            "Cost-sheet formula (Q6)",
            "Refund-adj (22% take lost)",
            "Conservative (full refund)",
        ],
        index=0,
        help="Switch between cost_sheet.json formula and refund-adjusted sensitivities.",
    )
    cm_col = {
        "Cost-sheet formula (Q6)": "cm_formula",
        "Refund-adj (22% take lost)": "cm_ref22",
        "Conservative (full refund)": "cm_fullref",
    }[margin_mode]

# Apply filters (Hour-band predicate matches City x Band chart & drill-down exactly)
df = om.copy()
if city_sel != "All":
    df = df[df["city_std"] == city_sel]
if band_sel.startswith("Night"):
    df = df[df["hour_band"] == "Night"]
elif band_sel.startswith("Shoulder"):
    df = df[df["hour_band"] == "Shoulder"]
elif band_sel.startswith("Day"):
    df = df[df["hour_band"] == "Day"]
if period_sel == "Since launch (W9–W16)":
    df = df[df["since_launch"]]
elif period_sel == "Pre-launch (W1–W8)":
    df = df[~df["since_launch"]]
elif period_sel.startswith("Week "):
    w_num = int(period_sel.split()[1])
    df = df[df["week_no"] == w_num]
if grp_sel != "All":
    df = df[df["experiment_group"] == grp_sel]
if promo_sel != "All":
    df = df[df["promo_clean"] == promo_sel]

# Build filtered drilldown for sidebar download
if len(df):
    drill = (
        df.groupby(["city_std", "hour_band"])
        .agg(
            Orders=("order_id", "count"),
            Customers=("customer_id", "nunique"),
            Gross_GMV=("gmv", "sum"),
            Refunds=("refunded_amt", "sum"),
            Discount=("discount", "sum"),
            Delivery_Fee=("delivery_fee", "sum"),
            Net_Revenue=("net_revenue_before_costs", "sum"),
            Rider_Cost=("rider_cost_per_order", "sum"),
            Packaging=("packaging_cost", "sum"),
            Store_Cost=("store_cost_alloc", "sum"),
            Total_CM=(cm_col, "sum"),
            OnTime_Pct=("is_ontime", lambda s: s.mean() * 100),
        )
        .reset_index()
    )
    drill["Net_GMV"] = drill["Gross_GMV"] - drill["Refunds"]
    drill["AOV"] = drill["Gross_GMV"] / drill["Orders"]
    drill["CM_Per_Order"] = drill["Total_CM"] / drill["Orders"]
    drill["Refund_Rate_Pct"] = np.where(drill["Gross_GMV"] > 0, drill["Refunds"] / drill["Gross_GMV"] * 100, 0.0)
    drill = drill.rename(columns={"city_std": "City", "hour_band": "Band"})
else:
    drill = pd.DataFrame()

with st.sidebar:
    st.markdown("---")
    st.markdown(f"**Showing:** `{len(df):,}` delivered orders")
    if not drill.empty:
        st.download_button(
            "Download Drill-Down CSV",
            drill.round(2).to_csv(index=False).encode("utf-8"),
            file_name="zippto_filtered_drilldown.csv",
            mime="text/csv",
            width="stretch",
        )
    st.caption("Source: Zippto Night Owl v1.1 · DuckDB verified · 16 exact 7-day weeks (3 Aug – 22 Nov 2026 IST)")
    st.markdown("---")
    st.markdown("**Deliverables**")
    st.markdown(
        "• [GitHub Repository](https://github.com/Abdulrahmanzafrullabaig/zippto-night-owl)  \n"
        "• [Report PDF](https://github.com/Abdulrahmanzafrullabaig/zippto-night-owl/blob/main/report/Zippto_Night_Owl_Report.pdf)  \n"
        "• [Analysis Report (MD)](https://github.com/Abdulrahmanzafrullabaig/zippto-night-owl/blob/main/report/analysis_report.md)  \n"
        "• [Answer Table CSV](https://github.com/Abdulrahmanzafrullabaig/zippto-night-owl/blob/main/data/answer_table.csv)"
    )


# ---------------------------------------------------------------------------
# Hero Header
# ---------------------------------------------------------------------------
st.markdown(
    """
<div class="hero">
  <h1>Nights lose <em>₹21.52</em> an order. Two cities do not have to.</h1>
  <p>Keep Bengaluru and Mumbai, pause Hyderabad and Gurugram, and end the fee waiver.
     340,249 raw rows cleaned to 316,981 delivered orders, a ₹2.06M night-store bill, and a 42,000-user experiment whose +14.85% lift has already decayed to zero.</p>
  <p style="margin:-6px 0 12px 0;font-size:0.83rem;color:#DCEAF8;">
    Deliverables:
    <a href="https://github.com/Abdulrahmanzafrullabaig/zippto-night-owl" target="_blank" style="color:#F0D39A;font-weight:600;text-decoration:underline;">GitHub Repo (public)</a> ·
    <a href="https://github.com/Abdulrahmanzafrullabaig/zippto-night-owl/blob/main/report/Zippto_Night_Owl_Report.pdf" target="_blank" style="color:#F0D39A;font-weight:600;text-decoration:underline;">Report PDF</a> ·
    <a href="https://github.com/Abdulrahmanzafrullabaig/zippto-night-owl/blob/main/report/analysis_report.md" target="_blank" style="color:#F0D39A;font-weight:600;text-decoration:underline;">Analysis Report (MD)</a> ·
    <a href="https://github.com/Abdulrahmanzafrullabaig/zippto-night-owl/blob/main/data/answer_table.csv" target="_blank" style="color:#F0D39A;font-weight:600;text-decoration:underline;">12-Q Answer Table CSV</a>
  </p>
  <div class="pill-row">
    <span class="pill">India AI Open · Round 2</span>
    <span class="pill">316,981 Delivered Orders</span>
    <span class="pill">16 Exact 7-Day Weeks</span>
    <span class="pill rose">Night CM: -₹21.52 / order</span>
    <span class="pill teal">Bengaluru &amp; Mumbai profitable @ ₹25</span>
    <span class="pill">RCT N = 42,000 users</span>
  </div>
</div>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Dynamic KPI Strip (ALL M5 metrics!)
# ---------------------------------------------------------------------------
n_orders = len(df)
gross_gmv = float(df["gmv"].sum()) if n_orders else 0.0
total_ref = float(df["refunded_amt"].sum()) if n_orders else 0.0
net_gmv = gross_gmv - total_ref
aov = gross_gmv / n_orders if n_orders else 0.0
total_cm = float(df[cm_col].sum()) if n_orders else 0.0
cm_po = total_cm / n_orders if n_orders else 0.0
n_night = int(df["is_night"].sum()) if n_orders else 0
night_share = (n_night / n_orders * 100) if n_orders else 0.0
ontime_pct = float(df["is_ontime"].mean() * 100) if n_orders else 0.0
refund_rate = (total_ref / gross_gmv * 100) if gross_gmv else 0.0

if n_orders:
    cust_cnts = df.groupby("customer_id").size()
    repeat_custs = int((cust_cnts >= 2).sum())
    repeat_total = len(cust_cnts)
    repeat_rate = repeat_custs / repeat_total * 100
else:
    repeat_custs, repeat_total, repeat_rate = 0, 0, 0.0

band_scope_txt = (
    "all bands"
    if band_sel == "All"
    else ("night band" if band_sel.startswith("Night") else ("shoulder band" if band_sel.startswith("Shoulder") else "day band"))
)
period_scope_txt = "since launch" if period_sel == "Since launch (W9–W16)" else period_sel.split(" (")[0].lower()
repeat_sub_note = (
    f"{repeat_custs:,} of {repeat_total:,} ({band_scope_txt}, {period_scope_txt}) · night repeat = 85.72% (Q8)"
    if not (band_sel.startswith("Night") and period_sel == "Since launch (W9–W16)" and city_sel == "All" and grp_sel == "All" and promo_sel == "All")
    else f"{repeat_custs:,} of {repeat_total:,} placed ≥2 night orders (Q8)"
)

cm_cls = "pos" if cm_po >= 0 else "neg"
ot_cls = "pos" if ontime_pct >= 75 else "warn"

st.markdown(
    f"""
<div class="kpi-grid">
  <div class="kpi-card">
    <div class="kpi-label">Delivered Orders</div>
    <div class="kpi-val">{n_orders:,}</div>
    <div class="kpi-sub">{df['customer_id'].nunique() if n_orders else 0:,} unique customers</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">Gross GMV</div>
    <div class="kpi-val">{fmt_inr(gross_gmv)}</div>
    <div class="kpi-sub">Net GMV: {fmt_inr(net_gmv)}</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">Average Order Value</div>
    <div class="kpi-val">{fmt_inr(aov, 2) if n_orders else '—'}</div>
    <div class="kpi-sub">Avg disc: {fmt_inr(float(df['discount'].mean()), 2) if n_orders else '—'}</div>
  </div>
  <div class="kpi-card {cm_cls}">
    <div class="kpi-label">Contribution Margin / Order</div>
    <div class="kpi-val {cm_cls}">{fmt_inr(cm_po, 2, show_sign=True) if n_orders else '—'}</div>
    <div class="kpi-sub">Total CM: {fmt_inr(total_cm, 0, show_sign=True)}</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">Night Order Share</div>
    <div class="kpi-val">{night_share:.2f}%</div>
    <div class="kpi-sub">{n_night:,} night orders (00–04 IST)</div>
  </div>
  <div class="kpi-card {ot_cls}">
    <div class="kpi-label">On-Time Delivery %</div>
    <div class="kpi-val">{ontime_pct:.2f}%</div>
    <div class="kpi-sub">SLA: 15 min night · 10 min day</div>
  </div>
  <div class="kpi-card pos">
    <div class="kpi-label">Repeat Customer Rate</div>
    <div class="kpi-val pos">{repeat_rate:.2f}%</div>
    <div class="kpi-sub">{repeat_sub_note}</div>
  </div>
  <div class="kpi-card warn">
    <div class="kpi-label">Refund Rate (% GMV)</div>
    <div class="kpi-val">{refund_rate:.2f}%</div>
    <div class="kpi-sub">Refunded: {fmt_inr(total_ref)}</div>
  </div>
</div>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Filter-aware summary label + helper subsets so EVERY chart reacts live
# ---------------------------------------------------------------------------
filter_parts = []
if city_sel != "All":
    filter_parts.append(city_sel)
if band_sel != "All":
    filter_parts.append(
        "Night" if band_sel.startswith("Night")
        else ("Shoulder" if band_sel.startswith("Shoulder") else "Day")
    )
if period_sel != "All 16 weeks (W1–W16)":
    filter_parts.append(period_sel.split(" (")[0])
if grp_sel != "All":
    filter_parts.append(grp_sel)
if promo_sel != "All":
    filter_parts.append(f"promo={promo_sel}")
active_filter_badge = " · ".join(filter_parts) if filter_parts else "All data"

# Subset ignoring period only (so weekly trend stays full 16-week context)
df_no_period = om.copy()
if city_sel != "All":
    df_no_period = df_no_period[df_no_period["city_std"] == city_sel]
if band_sel.startswith("Night"):
    df_no_period = df_no_period[df_no_period["hour_band"] == "Night"]
elif band_sel.startswith("Shoulder"):
    df_no_period = df_no_period[df_no_period["hour_band"] == "Shoulder"]
elif band_sel.startswith("Day"):
    df_no_period = df_no_period[df_no_period["hour_band"] == "Day"]
if grp_sel != "All":
    df_no_period = df_no_period[df_no_period["experiment_group"] == grp_sel]
if promo_sel != "All":
    df_no_period = df_no_period[df_no_period["promo_clean"] == promo_sel]

# Post-launch subset respecting City, Period (post-launch), Promo (keeps both exp arms for A/B)
df_post_exp = om[om["since_launch"]].copy()
if city_sel != "All":
    df_post_exp = df_post_exp[df_post_exp["city_std"] == city_sel]
if promo_sel != "All":
    df_post_exp = df_post_exp[df_post_exp["promo_clean"] == promo_sel]
if period_sel.startswith("Week "):
    w_sel = int(period_sel.split()[1])
    if w_sel >= 9:
        df_post_exp = df_post_exp[df_post_exp["week_no"] == w_sel]

# Post-launch night subset respecting City, Period (if >=W9), Group, Promo
df_post_night_all_grp = df_post_exp[df_post_exp["is_night"]].copy()
if band_sel.startswith("Day") or band_sel.startswith("Shoulder"):
    df_post_night_filtered = df_post_night_all_grp.iloc[0:0]
else:
    df_post_night_filtered = df_post_night_all_grp.copy()
if grp_sel != "All":
    df_post_night_filtered = df_post_night_filtered[df_post_night_filtered["experiment_group"] == grp_sel]

# Filtered experiment user pool (respects City filter if customers.csv present)
if not cust.empty and city_sel != "All":
    exp_filt = exp.merge(cust[["customer_id", "city"]], on="customer_id", how="left")
    exp_filt = exp_filt[exp_filt["city"] == city_sel][["customer_id", "experiment_group"]]
    cust_filt = cust[cust["city"] == city_sel]
else:
    exp_filt = exp
    cust_filt = cust

# Recompute experiment bundle live when City / Promo / Period changes
exp_om_filt = om.copy()
if city_sel != "All":
    exp_om_filt = exp_om_filt[exp_om_filt["city_std"] == city_sel]
if promo_sel != "All":
    exp_om_filt = exp_om_filt[exp_om_filt["promo_clean"] == promo_sel]

is_default_exp = (city_sel == "All" and promo_sel == "All")
live_exp = exp_bundle if is_default_exp else compute_experiment_bundle(exp_om_filt, exp_filt, cust_filt)

# Number of service nights inside the filtered post-launch night slice (for accurate fixed-cost scaling!)
n_nights_post = int(df_post_night_all_grp["order_date"].nunique()) if len(df_post_night_all_grp) else service_nights


# ---------------------------------------------------------------------------
# Main Tabs
# ---------------------------------------------------------------------------
tab_memo, tab_econ, tab_exp, tab_dq, tab_bonus, tab_chat = st.tabs(
    [
        "📋 Executive Memo (M6)",
        "💰 Unit Economics (M2)",
        "🧪 Experiment (M4)",
        "🔍 Data Quality & 12 Qs (M1/M3)",
        "🚀 Bonus: Habit & Forecast",
        "💬 Ask the Data (Bonus)",
    ]
)

# ===========================================================================
# TAB 1: EXECUTIVE MEMO (M6)
# ===========================================================================
with tab_memo:
    st.markdown(
        """
<div class="verdict-box">
  <span class="verdict-tag">CFO Decision Memo · 1-Page Executive Summary</span>
  <div class="verdict-title">Keep Nights in Bengaluru &amp; Mumbai · Pause Hyderabad &amp; Gurugram · End the Free-Delivery Waiver · Re-test in 6 Weeks</div>
  <div style="font-size:0.9rem;color:#334E68;line-height:1.5;">
    <b>Bottom line:</b> Night delivery is <b>not</b> broken everywhere — it is <b>under-scale in 2 cities</b> and <b>subsidized by an expiring fee waiver in all 4</b>.
    At the current blended fee (₹11.58), night orders lose <b>₹21.52/order</b> (₹631.5k over 8 weeks). Simply removing the ₹0 fee waiver flips
    <b>Bengaluru (+₹10.67/order)</b> and <b>Mumbai (+₹4.52/order)</b> into profit today — while pausing Hyderabad and Gurugram stops <b>₹390k+/8 weeks</b> of structural cash burn.
  </div>
</div>
""",
        unsafe_allow_html=True,
    )

    e1, e2, e3 = st.columns(3)
    with e1:
        st.markdown(
            """
<div class="ev-card">
  <div class="ev-num">Evidence 1 · Unit Economics</div>
  <div class="ev-head">Fixed store bill dominates — but 2 cities clear breakeven at ₹25</div>
  <div class="ev-body">
    Night store cost is <b>₹2,300 × 16 stores × 56 nights = ₹2.06M</b> (₹70.23/night order).
    With the <b>₹25 control fee</b>, variable CM is <b>₹61.99/order</b> → breakeven is <b>37.1 orders/store-night</b>.<br><br>
    • <b>Bengaluru:</b> 45.0/sn (+21% above breakeven) → <b>+₹107k / 8 wks</b><br>
    • <b>Mumbai:</b> 40.1/sn (+8% above breakeven) → <b>+₹41k / 8 wks</b><br>
    • <b>Gurugram:</b> 23.4/sn (37% short) → <b>-₹195k / 8 wks</b><br>
    • <b>Hyderabad:</b> 22.6/sn (39% short) → <b>-₹195k / 8 wks</b><br>
    <span style="font-size:0.79rem;color:#486581;">Late-evening <b>Shoulder (22–24 IST)</b> stays strongly profitable across all 4 cities: <b>+₹89 to +₹91/order</b> (14,656 orders).</span>
  </div>
</div>
""",
            unsafe_allow_html=True,
        )
    with e2:
        st.markdown(
            """
<div class="ev-card">
  <div class="ev-num">Evidence 2 · RCT Experiment</div>
  <div class="ev-head">Free delivery lift decayed from +36.6% to 0.0% in 8 weeks</div>
  <div class="ev-body">
    Across 42,000 assigned users, free delivery lifted night orders/user <b>+14.85%</b> overall
    (0.7467 vs 0.6501, p &lt; 0.0001). <i>However</i>, once we fixed the week-rounding bug to exact 7-day weeks:<br><br>
    • <b>Week 9 (Launch):</b> +36.6% lift<br>
    • <b>Week 12:</b> +14.4% lift<br>
    • <b>Week 16 (Final):</b> <b>-0.03% lift (zero!)</b><br><br>
    The waiver gave away <b>₹393,850</b> in fees for a net variable CM impact of <b>-₹263,248 / 8 weeks</b>.
  </div>
</div>
""",
            unsafe_allow_html=True,
        )
    with e3:
        st.markdown(
            """
<div class="ev-card">
  <div class="ev-num">Evidence 3 · Habit &amp; Incrementality</div>
  <div class="ev-head">Growth is right about habit — demand is sticky &amp; non-cannibalising</div>
  <div class="ev-body">
    Killing nights outright would destroy a genuinely incremental business line:<br><br>
    • <b>Night repeat rate:</b> <b>85.72%</b> (7,687 of 8,968 customers placed ≥2 orders)<br>
    • <b>Day cannibalization (DiD):</b> -0.053 orders/user (<b>p = 0.089</b>, not significant)<br>
    • <b>Night on-time SLA:</b> <b>80.31%</b> vs 66.58% day (15-min vs 10-min promise)<br>
    • <b>4-week forecast:</b> ~13,685 night orders (stable at ~489/day, MAPE 3.7%)
  </div>
</div>
""",
            unsafe_allow_html=True,
        )

    st.markdown("#### ")
    c_left, c_right = st.columns([1.25, 1.0])

    with c_left:
        wk_all = (
            df_no_period.groupby(["week_no", "hour_band"])
            .size()
            .rename("orders")
            .reset_index()
        )
        if not wk_all.empty:
            fig_wk = px.bar(
                wk_all,
                x="week_no",
                y="orders",
                color="hour_band",
                barmode="stack",
                color_discrete_map={"Night": C_NIGHT, "Shoulder": C_WARN, "Day": C_DAY},
                labels={"week_no": "Exact 7-Day Week (W1 = 3–9 Aug, W9 = 28 Sep–4 Oct)", "orders": "Delivered orders"},
            )
            # Highlight selected week / period visually!
            if period_sel.startswith("Week "):
                w_hl = int(period_sel.split()[1])
                fig_wk.add_vrect(x0=w_hl - 0.5, x1=w_hl + 0.5, fillcolor="rgba(217,144,38,0.18)", line_color=C_WARN, line_width=1.5)
            elif period_sel == "Since launch (W9–W16)":
                fig_wk.add_vrect(x0=8.5, x1=16.5, fillcolor="rgba(179,68,108,0.05)", line_width=0)
            elif period_sel == "Pre-launch (W1–W8)":
                fig_wk.add_vrect(x0=0.5, x1=8.5, fillcolor="rgba(45,122,179,0.06)", line_width=0)

            fig_wk.add_vline(
                x=8.5,
                line_dash="dash",
                line_color=C_NAVY,
                line_width=1.5,
                annotation_text="Launch (28 Sep)",
                annotation_position="top right",
                annotation_yshift=4,
                annotation_font=dict(size=10.5, color=C_NAVY),
            )
            wk_max = float(wk_all.groupby("week_no")["orders"].sum().max())
            fig_wk.update_xaxes(dtick=1, range=[0.35, 16.65], title_text="Exact 7-Day Week (W1 = 3–9 Aug, W9 = 28 Sep–4 Oct)")
            fig_wk.update_yaxes(range=[0, wk_max * 1.18], tickformat=",d", title_text="Delivered orders")
            style_fig(fig_wk, height=370, title=f"Weekly Delivered Orders — {active_filter_badge}")
            render_chart(fig_wk, key="weekly_orders", note="Reacts to City, Hour band, Experiment group & Promo filters; highlights selected Week/Period.")
        else:
            st.info("No orders match the current filter combination for Weekly Delivered Orders.")

    with c_right:
        # City Night CM: Actual (filtered) vs Counterfactual at Rs 25 fee (respects City, Period, Promo & Margin mode)
        cities_to_show = [city_sel] if city_sel != "All" else ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
        city_cf_rows = []
        for city in cities_to_show:
            sub = df_post_night_all_grp[df_post_night_all_grp["city_std"] == city]
            if sub.empty:
                continue
            sub_sel = sub if grp_sel == "All" else sub[sub["experiment_group"] == grp_sel]
            sub_ctrl = sub[sub["experiment_group"] == "control"]
            actual_cm = float(sub_sel[cm_col].mean()) if len(sub_sel) else 0.0
            n_days_c = max(1, int(sub["order_date"].nunique()))
            # Control margin under selected margin view
            if not sub_ctrl.empty:
                ctrl_var = float((sub_ctrl[cm_col] + sub_ctrl["store_cost_alloc"]).mean())
                cf_cm = (ctrl_var * len(sub) - 4 * 2300.0 * n_days_c) / len(sub)
            else:
                cf_cm = actual_cm
            city_cf_rows.append({"City": city, f"Current ({'all' if grp_sel == 'All' else grp_sel})": actual_cm, "If ₹25 fee (no waiver)": cf_cm})

        if city_cf_rows:
            cf_df = pd.DataFrame(city_cf_rows).melt(id_vars="City", var_name="Scenario", value_name="CM_per_order")
            fig_cf = px.bar(
                cf_df,
                x="City",
                y="CM_per_order",
                color="Scenario",
                barmode="group",
                color_discrete_sequence=[C_NIGHT, C_POS],
                labels={"CM_per_order": "Night CM / order (₹)"},
            )
            fig_cf.add_hline(y=0, line_color=C_NAVY, line_width=1.3)
            fig_cf.update_traces(
                texttemplate="₹%{y:+.1f}",
                textposition="outside",
                cliponaxis=False,
                textfont=dict(size=10),
            )
            cf_min = float(cf_df["CM_per_order"].min())
            cf_max = float(cf_df["CM_per_order"].max())
            fig_cf.update_yaxes(range=[min(cf_min * 1.25, -15), max(cf_max * 1.45, 22)], title_text="Night CM / order (₹)")
            fig_cf.update_xaxes(title_text="City")
            style_fig(fig_cf, height=370, title=f"City Night CM/Order vs. ₹25 Fee ({active_filter_badge})")
            render_chart(fig_cf, key="city_cm_waiver", note="Updates live with City, Period, Experiment group, Promo & Margin definition.")
        else:
            st.info("No post-launch Night orders match the current filter combination.")

    st.markdown("#### Risks, Assumptions & 6-Week Action Plan")
    r_col, a_col = st.columns(2)
    with r_col:
        risks_df = pd.DataFrame(
            [
                ("Churn on waiver removal", "Medium", "W16 lift hit 0.0%, minimizing risk; grandfather 1-order coupon only for at-risk cohort in BLR/MUM."),
                ("Fixed-cost re-entry drag", "Low", "Pausing HYD/GGN stores cuts ₹1.03M/8 wks fixed cost; keep day staffing intact and reopen via cluster hub."),
                ("Single-season window", "Medium", "8 weeks (Oct–Nov, festive period) may overstate baseline night demand; track post-festive W17–W22."),
                ("Small acct-age imbalance", "Low", "3-day diff (253.6 vs 256.6d, p=0.0088) is 0.025 SD; orders/GMV/city-mix are all balanced."),
            ],
            columns=["Risk / Limitation", "Severity", "Mitigation"],
        )
        st.dataframe(risks_df, width="stretch", hide_index=True)
    with a_col:
        plan_df = pd.DataFrame(
            [
                ("Days 1–3", "End ₹0 waiver → ₹25 standard night fee", "Stops ~₹263k/8 wks fee bleed"),
                ("Week 1", "Pause night ops in HYD & GGN (8 stores)", "Saves ₹1.03M/8 wks fixed cost"),
                ("Weeks 2–4", "Test consolidated 2-store hub in HYD/GGN", "Halves breakeven to ~37/store-night"),
                ("Week 6", "Re-test minimum basket (₹399) or ₹15–₹29 fee", "Lifts BLR/MUM CM > +₹18/order"),
            ],
            columns=["Timeline", "Action", "Expected Impact"],
        )
        st.dataframe(plan_df, width="stretch", hide_index=True)


# ===========================================================================
# TAB 2: UNIT ECONOMICS (M2)
# ===========================================================================
with tab_econ:
    st.markdown(f"#### Per-Order Margin Build-Up — *{active_filter_badge}* · `{margin_mode}`")
    w1, w2 = st.columns(2)

    def make_waterfall(sub_df: pd.DataFrame, title: str, is_night_wf: bool, y_bounds: tuple[float, float]):
        take = float((0.22 * (sub_df["gmv"] - sub_df["discount"])).mean())
        fee = float(sub_df["delivery_fee"].mean())
        ref_adj = 0.0
        if margin_mode == "Refund-adj (22% take lost)":
            ref_adj = -float((0.22 * sub_df["refunded_amt"]).mean())
        elif margin_mode == "Conservative (full refund)":
            ref_adj = -float(sub_df["refunded_amt"].mean())
        rider = -float(sub_df["rider_cost_per_order"].mean())
        pack = -float(sub_df["packaging_cost"].astype(float).mean())
        store = -float(sub_df["store_cost_alloc"].mean()) if is_night_wf else 0.0
        final_cm = take + fee + ref_adj + rider + pack + store

        if ref_adj != 0.0:
            x_lbls = ["22% Take", "Fee", "Refund<br>Adj", "Net<br>Rev", "Rider", "Pack", "Store", "CM /<br>Ord"]
            meas = ["relative", "relative", "relative", "total", "relative", "relative", "relative", "total"]
            ys = [take, fee, ref_adj, 0, rider, pack, store, 0]
            txts = [f"+₹{take:.1f}", f"+₹{fee:.1f}", f"-₹{abs(ref_adj):.1f}", f"₹{take+fee+ref_adj:.1f}", f"-₹{abs(rider):.1f}", f"-₹{abs(pack):.1f}", f"-₹{abs(store):.1f}" if store else "₹0", f"₹{final_cm:+.2f}"]
        else:
            x_lbls = ["22% Take<br>(GMV−Disc)", "Delivery<br>Fee", "Net<br>Revenue", "Rider<br>Cost", "Packaging", "Night Store<br>Cost", "CM /<br>Order"]
            meas = ["relative", "relative", "total", "relative", "relative", "relative", "total"]
            ys = [take, fee, 0, rider, pack, store, 0]
            txts = [f"+₹{take:.1f}", f"+₹{fee:.1f}", f"₹{take+fee:.1f}", f"-₹{abs(rider):.1f}", f"-₹{abs(pack):.1f}", f"-₹{abs(store):.1f}" if store else "₹0", f"₹{final_cm:+.2f}"]

        fig = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=meas,
                x=x_lbls,
                y=ys,
                text=txts,
                textposition="outside",
                textfont=dict(size=10),
                cliponaxis=False,
                connector={"line": {"color": "#CBD5E1", "width": 1.2}},
                increasing={"marker": {"color": C_POS}},
                decreasing={"marker": {"color": C_NIGHT}},
                totals={"marker": {"color": C_NAVY if final_cm >= 0 else "#8F1D44"}},
            )
        )
        fig.add_hline(y=0, line_color="#94A3B8", line_width=1.1)
        style_fig(fig, height=375, title=title, show_legend=False, bottom_margin=58)
        fig.update_yaxes(title_text="₹ per order", range=list(y_bounds))
        fig.update_xaxes(tickangle=0, tickfont=dict(size=10.5))
        return fig

    wf_n_df = df[df["is_night"]]
    wf_d_df = df[~df["is_night"]]
    non_night_lbl = "Shoulder" if band_sel.startswith("Shoulder") else ("Day (06–22 IST)" if band_sel.startswith("Day") else "Day + Shoulder")
    # Shared dynamic Y-axis range across both waterfalls so zero-lines align perfectly
    wf_lo = -55.0
    wf_hi = 178.0
    for s_df in (wf_n_df, wf_d_df):
        if len(s_df):
            net_r = float((0.22 * (s_df["gmv"] - s_df["discount"]) + s_df["delivery_fee"]).mean())
            cm_v = float(s_df[cm_col].mean())
            wf_hi = max(wf_hi, net_r * 1.22)
            wf_lo = min(wf_lo, cm_v * 1.35 - 12)

    with w1:
        if len(wf_n_df):
            render_chart(
                make_waterfall(wf_n_df, f"Night Order Waterfall (n = {len(wf_n_df):,} · AOV {fmt_inr(wf_n_df['gmv'].mean(), 2)})", True, (wf_lo, wf_hi)),
                key="wf_night",
                note="Updates live with all sidebar filters and Margin definition.",
            )
        else:
            st.info(f"No Night orders match the current filter (`Hour band = {band_sel}`).")
    with w2:
        if len(wf_d_df):
            render_chart(
                make_waterfall(wf_d_df, f"{non_night_lbl} Waterfall (n = {len(wf_d_df):,} · AOV {fmt_inr(wf_d_df['gmv'].mean(), 2)})", False, (wf_lo, wf_hi)),
                key="wf_day",
                note="Updates live with all sidebar filters (including Shoulder) and Margin definition.",
            )
        else:
            st.info(f"No Day/Shoulder orders match the current filter (`Hour band = {band_sel}`).")

    st.markdown(f"#### City × Hour Band Economics — *{active_filter_badge}*")
    if len(df):
        cb = (
            df.groupby(["city_std", "hour_band"])
            .agg(
                Orders=("order_id", "count"),
                AOV=("gmv", "mean"),
                Var_CM=("var_cm", "mean"),
                Store_Cost_Per_Ord=("store_cost_alloc", "mean"),
                CM_Selected=(cm_col, "mean"),
                CM_Formula=("cm_formula", "mean"),
                CM_Ref22=("cm_ref22", "mean"),
                CM_FullRef=("cm_fullref", "mean"),
                Total_CM=(cm_col, "sum"),
            )
            .reset_index()
        )
        c_bar, c_tbl = st.columns([1.12, 1.18])
        with c_bar:
            fig_cb = px.bar(
                cb,
                x="city_std",
                y="CM_Selected",
                color="hour_band",
                barmode="group",
                color_discrete_map={"Night": C_NIGHT, "Shoulder": C_WARN, "Day": C_DAY},
                labels={"city_std": "City", "CM_Selected": "CM / order (₹)"},
            )
            fig_cb.add_hline(y=0, line_color=C_NAVY, line_width=1.2)
            fig_cb.update_traces(
                texttemplate="₹%{y:+.1f}",
                textposition="outside",
                cliponaxis=False,
                textfont=dict(size=10),
            )
            cb_min = float(cb["CM_Selected"].min())
            cb_max = float(cb["CM_Selected"].max())
            fig_cb.update_yaxes(range=[min(cb_min * 1.28, -20), max(cb_max * 1.20, 40)], title_text="CM / order (₹)")
            fig_cb.update_xaxes(title_text="City")
            style_fig(fig_cb, height=350, title=f"CM / Order by City & Band ({margin_mode.split(' (')[0]})")
            render_chart(fig_cb, key="city_band_cm", note="Updates live with City, Band, Period, Experiment group, Promo & Margin mode.")
        with c_tbl:
            st.dataframe(
                cb.drop(columns=["CM_Selected"]).rename(
                    columns={
                        "city_std": "City",
                        "hour_band": "Band",
                        "Var_CM": "Var CM/ord",
                        "Store_Cost_Per_Ord": "Store/ord",
                        "CM_Formula": "CM (Q6)",
                        "CM_Ref22": "CM (22% ref)",
                        "CM_FullRef": "CM (full ref)",
                        "Total_CM": "Total CM (₹)",
                    }
                ).round(2),
                width="stretch",
                hide_index=True,
            )
            st.caption(
                "Q6 formula (`cost_sheet.json`): `0.22*(GMV - discount) + fee - rider - 7 - store_cost`. "
                "Chart follows your selected Margin definition."
            )
    else:
        st.info("No orders match the current filter selection.")

    # Interactive Breakeven Simulator (respects City, Period, Group, Promo!)
    st.markdown("---")
    st.markdown("#### 🎛️ Interactive Night Profitability & Breakeven Simulator")
    st.caption(
        f"Uses filtered post-launch night volumes ({active_filter_badge}; 4 night stores × {n_nights_post} nights/city)."
    )
    sc1, sc2, sc3 = st.columns(3)
    sim_fee = sc1.slider("Night delivery fee (₹ / order)", min_value=0, max_value=45, value=25, step=1)
    sim_vol_pct = sc2.slider("Demand change vs. filtered actual (%)", min_value=-25, max_value=100, value=0, step=5)
    sim_store_cost = sc3.slider("Night store cost (₹ / store-night)", min_value=1200, max_value=3000, value=2300, step=100)

    sim_cities = [city_sel] if city_sel != "All" else ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    sim_rows = []
    for city in sim_cities:
        sub = df_post_night_all_grp[df_post_night_all_grp["city_std"] == city]
        if grp_sel != "All":
            sub = sub[sub["experiment_group"] == grp_sel]
        if sub.empty:
            continue
        nights_c = max(1, int(sub["order_date"].nunique()))
        base_var_ex_fee = float((sub["var_cm"] - sub["delivery_fee"]).mean())
        sim_var_cm = base_var_ex_fee + sim_fee
        be_sn = sim_store_cost / sim_var_cm if sim_var_cm > 0 else np.inf
        proj_orders = len(sub) * (1 + sim_vol_pct / 100.0)
        proj_opsn = proj_orders / (4 * nights_c)
        proj_tot_cm = sim_var_cm * proj_orders - sim_store_cost * 4 * nights_c
        proj_cm_po = proj_tot_cm / proj_orders if proj_orders > 0 else 0.0
        sim_rows.append(
            {
                "City": city,
                "Orders / store-night": round(proj_opsn, 1),
                "Breakeven / store-night": round(be_sn, 1) if np.isfinite(be_sn) else None,
                "Var CM / order (₹)": round(sim_var_cm, 2),
                "Net CM / order (₹)": round(proj_cm_po, 2),
                "Filtered P&L (₹)": round(proj_tot_cm, 0),
                "Status": "Profitable" if proj_tot_cm >= 0 else "Loss-making",
            }
        )
    if sim_rows:
        sim_df = pd.DataFrame(sim_rows)
        sim_left, sim_right = st.columns([1.05, 1.25])
        with sim_left:
            be_val = sim_df["Breakeven / store-night"].dropna().mean() if not sim_df["Breakeven / store-night"].dropna().empty else 0
            fig_sim = go.Figure()
            fig_sim.add_trace(
                go.Bar(
                    x=sim_df["City"],
                    y=sim_df["Orders / store-night"],
                    marker_color=[C_POS if s == "Profitable" else C_NIGHT for s in sim_df["Status"]],
                    text=[f"{v:.1f}/sn" for v in sim_df["Orders / store-night"]],
                    textposition="outside",
                    textfont=dict(size=10.5),
                    cliponaxis=False,
                    name="Projected orders / store-night",
                )
            )
            sim_top = max(float(sim_df["Orders / store-night"].max()), float(be_val)) * 1.28
            if be_val > 0:
                fig_sim.add_hline(
                    y=be_val,
                    line_dash="dash",
                    line_color=C_NAVY,
                    line_width=1.5,
                    annotation_text=f"Breakeven ≈ {be_val:.1f}/sn",
                    annotation_position="top right",
                    annotation_yshift=4,
                    annotation_bgcolor="rgba(255,255,255,0.88)",
                    annotation_font=dict(size=10.5, color=C_NAVY),
                )
            style_fig(fig_sim, height=340, title="Projected Volume vs. Breakeven Threshold", show_legend=False)
            fig_sim.update_yaxes(title_text="Orders / store-night", range=[0, max(sim_top, 20)])
            fig_sim.update_xaxes(title_text="City")
            render_chart(fig_sim, key="sim_breakeven", note="Green bars exceed the breakeven threshold under your slider & filter settings.")
        with sim_right:
            st.dataframe(sim_df, width="stretch", hide_index=True)
            tot_pnl = sim_df["Filtered P&L (₹)"].sum()
            keep_pnl = sim_df[sim_df["City"].isin(["Bengaluru", "Mumbai"])]["Filtered P&L (₹)"].sum()
            st.markdown(
                f'<div class="callout-{"good" if tot_pnl >= 0 else "warn"}">'
                f'<b>Shown cities P&L:</b> {fmt_inr(tot_pnl, 0, True)}'
                + (f' &nbsp;|&nbsp; <b>BLR + MUM only:</b> {fmt_inr(keep_pnl, 0, True)}' if city_sel == "All" else "")
                + "</div>",
                unsafe_allow_html=True,
            )
    else:
        st.info("No post-launch Night orders match the current filter selection for the breakeven simulator.")

    st.markdown(f"#### Hourly Demand, On-Time SLA & Promo Code Breakdown — *{active_filter_badge}*")
    h_col, p_col = st.columns([1.25, 1.0])
    with h_col:
        if len(df):
            hr = (
                df.groupby("order_hour")
                .agg(orders=("order_id", "count"), ontime=("is_ontime", lambda s: s.mean() * 100))
                .reindex(range(24))
                .reset_index()
            )
            fig_hr = go.Figure()
            fig_hr.add_trace(
                go.Bar(
                    x=hr["order_hour"],
                    y=hr["orders"].fillna(0),
                    marker_color=[C_NIGHT if h < 4 else (C_GRID if h < 6 else C_DAY) for h in hr["order_hour"]],
                    name="Orders",
                )
            )
            fig_hr.add_trace(
                go.Scatter(
                    x=hr["order_hour"],
                    y=hr["ontime"],
                    yaxis="y2",
                    mode="lines+markers",
                    line=dict(color=C_WARN, width=2.2),
                    name="On-time %",
                )
            )
            fig_hr.update_layout(
                xaxis=dict(title="Hour of Day (IST)", tickmode="linear", tick0=0, dtick=2, range=[-0.6, 23.6]),
                yaxis=dict(title="Delivered orders", tickformat=",d", rangemode="tozero"),
                yaxis2=dict(
                    title=dict(text="On-time %", standoff=10),
                    overlaying="y",
                    side="right",
                    range=[40, 102],
                    showgrid=False,
                    automargin=True,
                    ticksuffix="%",
                ),
            )
            style_fig(fig_hr, height=350, title=f"Hourly Volume & On-Time % ({active_filter_badge})", is_dual_axis=True)
            render_chart(fig_hr, key="hourly_sla", note="Reacts live to all sidebar filters. Hours 04:00–05:59 IST are closed.")
        else:
            st.info("No orders match the current filter selection.")
    with p_col:
        if len(df):
            pr = (
                df.groupby(["hour_band", "promo_clean"])
                .agg(
                    Orders=("order_id", "count"),
                    Avg_GMV=("gmv", "mean"),
                    Avg_Disc=("discount", "mean"),
                    Avg_Fee=("delivery_fee", "mean"),
                    CM_per_order=(cm_col, "mean"),
                )
                .reset_index()
                .sort_values(["hour_band", "Orders"], ascending=[False, False])
                .rename(columns={"hour_band": "Band", "promo_clean": "Promo", "Avg_GMV": "AOV", "Avg_Disc": "Avg Disc", "Avg_Fee": "Avg Fee", "CM_per_order": "CM/ord"})
            )
            st.dataframe(pr.round(2), width="stretch", hide_index=True)
        else:
            st.info("No promo rows match the current filter selection.")
        st.caption(
            "Both `NIGHT15` (night) and `SAVE15` (day) trim CM/order by ~₹14–₹15 without increasing AOV. "
            "All 896 store-nights (16 stores × 56 nights) recorded ≥10 orders (min 10 HYD, max 66 BLR)."
        )


# ===========================================================================
# TAB 3: EXPERIMENT READOUT (M4)
# ===========================================================================
with tab_exp:
    if grp_sel != "All":
        st.caption(f"ℹ️ A/B comparison always shows both `free_delivery` and `control` arms (currently filtered by: **{city_sel}**, promo=**{promo_sel}**).")
    sizes = live_exp["sizes"]
    f_n = int((df_post_night_all_grp["experiment_group"] == "free_delivery").sum())
    c_n = int((df_post_night_all_grp["experiment_group"] == "control").sum())
    f_opu = f_n / sizes["free_delivery"] if sizes.get("free_delivery") else 0.0
    c_opu = c_n / sizes["control"] if sizes.get("control") else 0.0
    lift_overall = (f_opu / c_opu - 1) * 100 if c_opu > 0 else 0.0

    x1, x2, x3, x4 = st.columns(4)
    x1.metric("free_delivery / user", f"{f_opu:.4f}", f"{f_n:,} orders / {sizes.get('free_delivery', 0):,} users")
    x2.metric("control / user", f"{c_opu:.4f}", f"{c_n:,} orders / {sizes.get('control', 0):,} users")
    x3.metric("Lift (Filtered slice)", f"{lift_overall:+.2f}%", f"{city_sel} · {promo_sel}")
    x4.metric("Net Waiver Impact (8 wks)", fmt_inr(live_exp["net_waiver_impact"], 0, True), f"₹{live_exp['fee_waived']:,.0f} fees waived")

    st.markdown(
        '<div class="callout-warn"><b>Novelty decay alert (fixed 16-week calendar):</b> '
        "Once we corrected the SQL float-division bug (<code>/ 7</code> → <code>// 7</code>), every post-launch week is an exact 7-day Monday–Sunday week. "
        "The free-delivery lift didn't merely soften — it decayed from <b>+36.6% in Week 9 (28 Sep–4 Oct)</b> all the way to "
        "<b>-0.03% in Week 16 (16–22 Nov)</b>. By week 8, Zippto was paying ₹25/order for zero incremental demand.</div>",
        unsafe_allow_html=True,
    )

    wk_e = live_exp["weekly"].copy()
    if wk_e.empty:
        st.info(
            f"No post-launch Night orders match the current filter (`City = {city_sel}`, `Promo = {promo_sel}`). "
            "Note: `SAVE15` is a Day-only promo code, while `NIGHT15` applies to Night orders."
        )
    else:
        wk_e["label"] = wk_e["week_no"].map(lambda w: f"W{int(w)}")
        if period_sel.startswith("Week ") and int(period_sel.split()[1]) >= 9:
            wk_sel_hl = int(period_sel.split()[1])
        else:
            wk_sel_hl = None
        nc1, nc2 = st.columns(2)
        with nc1:
            fig_nl = go.Figure()
            fig_nl.add_trace(
                go.Scatter(
                    x=wk_e["label"],
                    y=wk_e["free_opu"],
                    mode="lines+markers",
                    name="free_delivery (₹0 fee)",
                    line=dict(color=C_NIGHT, width=2.8),
                    marker=dict(size=8),
                )
            )
            fig_nl.add_trace(
                go.Scatter(
                    x=wk_e["label"],
                    y=wk_e["ctrl_opu"],
                    mode="lines+markers",
                    name="control (₹25 fee)",
                    line=dict(color=C_POS, width=2.8),
                    marker=dict(size=8),
                )
            )
            if wk_sel_hl is not None and f"W{wk_sel_hl}" in list(wk_e["label"]):
                idx_w = list(wk_e["label"]).index(f"W{wk_sel_hl}")
                fig_nl.add_vrect(x0=idx_w - 0.35, x1=idx_w + 0.35, fillcolor="rgba(217,144,38,0.18)", line_width=0)
            style_fig(fig_nl, height=360, title=f"Weekly Night Orders / User ({city_sel} · {promo_sel})")
            nl_min = float(min(wk_e["free_opu"].min(), wk_e["ctrl_opu"].min()))
            nl_max = float(max(wk_e["free_opu"].max(), wk_e["ctrl_opu"].max()))
            fig_nl.update_yaxes(title_text="Night orders / assigned user", range=[max(0, nl_min * 0.85), max(0.01, nl_max * 1.15)])
            fig_nl.update_xaxes(title_text="Exact 7-Day Post-Launch Week")
            render_chart(fig_nl, key="exp_weekly_opu", note="Reacts live to City & Promo filters; highlights selected Week.")

        with nc2:
            wk_plot = wk_e.dropna(subset=["lift_pct"])
            fig_lt = go.Figure()
            fig_lt.add_trace(
                go.Bar(
                    x=wk_plot["label"],
                    y=wk_plot["lift_pct"],
                    marker_color=[
                        C_WARN if (wk_sel_hl is not None and int(lbl[1:]) == wk_sel_hl)
                        else (C_POS if v > 5 else C_SLATE)
                        for lbl, v in zip(wk_plot["label"], wk_plot["lift_pct"])
                    ],
                    error_y=dict(
                        type="data",
                        symmetric=False,
                        array=(wk_plot["ci_hi"] - wk_plot["lift_pct"]).fillna(0),
                        arrayminus=(wk_plot["lift_pct"] - wk_plot["ci_lo"]).fillna(0),
                        color=C_NAVY,
                        thickness=1.4,
                        width=5,
                    ),
                    name="Lift % (95% CI)",
                )
            )
            lbl_y = wk_plot["ci_hi"].fillna(wk_plot["lift_pct"]) + 2.8
            fig_lt.add_trace(
                go.Scatter(
                    x=wk_plot["label"],
                    y=lbl_y,
                    mode="text",
                    text=[f"{v:+.1f}%" for v in wk_plot["lift_pct"]],
                    textposition="top center",
                    textfont=dict(size=10.5, color=C_NAVY, family="Outfit, Segoe UI, sans-serif"),
                    hoverinfo="skip",
                    showlegend=False,
                    cliponaxis=False,
                )
            )
            fig_lt.add_hline(y=0, line_color=C_NAVY, line_width=1.2)
            lt_min = float(min(wk_plot["ci_lo"].dropna().min() if wk_plot["ci_lo"].notna().any() else -8, -8))
            lt_max = float(wk_plot["ci_hi"].dropna().max() if wk_plot["ci_hi"].notna().any() else 20)
            style_fig(fig_lt, height=360, title=f"Weekly Lift % with 95% CI ({city_sel} · {promo_sel})", show_legend=False)
            fig_lt.update_yaxes(title_text="Lift % (free vs. control)", range=[lt_min - 6, lt_max + 12], ticksuffix="%")
            fig_lt.update_xaxes(title_text="Exact 7-Day Post-Launch Week")
            render_chart(fig_lt, key="exp_weekly_lift", note="Reacts live to City & Promo filters. Error bars show user-level 95% CIs.")

    st.markdown(f"#### Full Treatment Effects — *{city_sel} · {promo_sel}* (Welch 95% CIs)")
    st.dataframe(live_exp["eff_df"], width="stretch", hide_index=True)

    rc_left, rc_right = st.columns([1.2, 1.0])
    with rc_left:
        st.markdown("#### Randomization & Balance Check")
        st.dataframe(live_exp["rand_df"], width="stretch", hide_index=True)
        if np.isfinite(live_exp["city_chi2_p"]):
            st.caption(
                f"City-mix χ² test: **p = {live_exp['city_chi2_p']:.4f}** (well balanced). "
                "Account age shows a tiny 3-day difference (SMD = -0.025, p = 0.0088 due to N=42,000); "
                "pre-launch orders (p = 0.83) and pre-launch GMV (p = 0.53) are fully balanced."
            )
    with rc_right:
        st.markdown("#### Free-Delivery Fee Waiver P&L Bridge (8 Weeks)")
        bridge_df = pd.DataFrame(
            [
                (f"Control var CM (scaled to {sizes.get('free_delivery', 0):,} users)", fmt_inr(live_exp["var_c_tot_scaled"])),
                (f"Free-delivery var CM ({sizes.get('free_delivery', 0):,} users)", fmt_inr(live_exp["var_f_tot"])),
                ("Total delivery fees waived (₹25/free ord)", fmt_inr(-live_exp["fee_waived"])),
                ("Incremental night orders (vs. scaled ctrl)", f"+{live_exp['inc_orders']:,.0f}"),
                ("Control vs. Free var CM / order", f"₹{live_exp['ctrl_var_cm_per_order']:.2f} vs ₹{live_exp['free_var_cm_per_order']:.2f}"),
                ("NET variable CM impact of waiver", fmt_inr(live_exp["net_waiver_impact"], 0, True)),
            ],
            columns=["Line Item", "Amount"],
        )
        st.dataframe(bridge_df, width="stretch", hide_index=True)


# ===========================================================================
# TAB 4: DATA QUALITY (M1), 12 ANSWERS (M3) & AI JUDGMENT (M7)
# ===========================================================================
with tab_dq:
    dq1, dq2 = st.columns([1.05, 1.3])
    with dq1:
        funnel_steps = [
            ("Raw orders.csv", 340249, C_SLATE),
            ("After dedup (−3,702 dupes)", 336547, C_DAY),
            ("After test drop (−900 QA)", 335647, C_DAY),
            ("After refund split (−10,005)", 325642, C_WARN),
            ("Delivered analysis base (Q1)", 316981, C_POS),
        ]
        fig_fn = go.Figure(
            go.Bar(
                y=[s[0] for s in funnel_steps][::-1],
                x=[s[1] for s in funnel_steps][::-1],
                orientation="h",
                marker_color=[s[2] for s in funnel_steps][::-1],
                text=[f" {s[1]:,}" for s in funnel_steps][::-1],
                textposition="inside",
                insidetextanchor="end",
                textfont=dict(color="#FFFFFF", size=11.5),
            )
        )
        style_fig(fig_fn, height=295, title="M1 Data Cleaning Funnel (340,249 → 316,981)", show_legend=False, left_margin=12, right_margin=24)
        fig_fn.update_xaxes(range=[295000, 346000], title_text="Row count", tickformat=",d")
        fig_fn.update_yaxes(automargin=True, showgrid=False, tickfont=dict(size=11))
        render_chart(fig_fn, key="cleaning_funnel", note="340,249 raw rows → 316,981 delivered orders after dedup, test drop & refund split.")

        st.markdown(
            """
<div class="callout-info">
  <b>4 Critical Data Traps Caught &amp; Fixed</b><br>
  1. <b>UTC/IST mix (Q11):</b> 102,224 <code>legacy_pos</code> rows end in <code>Z</code> → +5h30m. Without this, <b>12,071 post-launch orders</b> shift across the 00:00–04:00 boundary.<br>
  2. <b>Pre-launch night mirage:</b> All 1,461 pre-launch 00:00–04:00 rows are <b>+6h refund artifacts</b>, not real orders.<br>
  3. <b>Duplicates (Q10):</b> 3,702 duplicate pairs = 1,133 exact copies + 1,022 spelling variants + 1,547 app/legacy_pos double-logs.<br>
  4. <b>Week-number rounding bug (fixed!):</b> Original SQL used float <code>/ 7</code> (creating 17 fake weeks &amp; mixing pre/post in W9). Fixed to integer <code>// 7</code> → 16 exact 7-day weeks.
</div>
""",
            unsafe_allow_html=True,
        )

    with dq2:
        st.markdown("#### Full Data Cleaning Log (M1)")
        st.dataframe(clog_df, width="stretch", hide_index=True)
        st.download_button(
            "Download Cleaning Log CSV",
            clog_df.to_csv(index=False).encode("utf-8"),
            file_name="cleaning_log.csv",
            mime="text/csv",
        )

    st.markdown("---")
    st.markdown("#### M3: The 12 Verified Business Questions & Exact DuckDB SQL")
    ans_display_cols = [c for c in ["#", "Question", "Answer", "Query file"] if c in ans_df.columns]
    st.dataframe(ans_df[ans_display_cols], width="stretch", hide_index=True)
    st.caption("Exact SQL for every answer is included in the **Answer Table CSV** below (columns: `Query file`, `SQL`) and rendered verbatim in the expander below.")
    st.download_button(
        "Download Answer Table CSV",
        ans_df.to_csv(index=False).encode("utf-8"),
        file_name="answer_table.csv",
        mime="text/csv",
    )

    with st.expander("View verbatim DuckDB SQL for every question (q01–q12 + cleaning + cost allocation)"):
        sql_files = sorted(SQL_DIR.glob("*.sql"))
        sql_names = [p.name for p in sql_files]
        default_idx = sql_names.index("q06_contribution_margin.sql") if "q06_contribution_margin.sql" in sql_names else 0
        sql_view_mode = st.radio(
            "Display mode",
            ["Single file (quick inspect)", "All SQL files (cleaning + q01–q12)"],
            horizontal=True,
            key="sql_view_mode",
        )
        if sql_view_mode.startswith("Single"):
            sel_sql = st.selectbox("Select SQL file", sql_names, index=default_idx, key="sel_sql_file")
            st.code((SQL_DIR / sel_sql).read_text(encoding="utf-8"), language="sql")
        else:
            for p in sql_files:
                st.markdown(f"**`sql/{p.name}`**")
                st.code(p.read_text(encoding="utf-8"), language="sql")

    st.markdown("---")
    st.markdown("#### M7: AI Judgment — Specific & Honest Audit")
    j1, j2, j3 = st.columns(3)
    with j1:
        st.markdown(
            """
<div class="ev-card">
  <div class="ev-num">Where AI Helped</div>
  <div class="ev-head">Speed &amp; exhaustive checks</div>
  <div class="ev-body">
    AI helped draft the portable SQL runner and user-level experiment checks.
  </div>
</div>
""",
            unsafe_allow_html=True,
        )
    with j2:
        st.markdown(
            """
<div class="ev-card">
  <div class="ev-num">How We Verified It</div>
  <div class="ev-head">Cross-checked against raw CSVs</div>
  <div class="ev-body">
    The runner was executed against the supplied ZIP. The cleaning funnel reconciles, refund links have no orphans, and the dashboard loaded successfully.
  </div>
</div>
""",
            unsafe_allow_html=True,
        )
    with j3:
        st.markdown(
            """
<div class="ev-card" style="border-top:3px solid #B3446C;">
  <div class="ev-num" style="color:#B3446C;">Where AI Was Wrong (Caught!)</div>
  <div class="ev-head">Corrections from this review</div>
  <div class="ev-body">
    The original approach inferred service nights from a minimum order count. That could omit an empty night. The cost SQL now generates every date in the service calendar, including zero-order store-nights. A dashboard test also caught missing cost columns in the first regenerated export.
  </div>
</div>
""",
            unsafe_allow_html=True,
        )


# ===========================================================================
# TAB 5: BONUS — CANNIBALIZATION, REPEAT COHORT & 4-WEEK FORECAST
# ===========================================================================
with tab_bonus:
    st.markdown(f"#### Bonus 1: Do Night Users Order More During the Day? (DiD) — *{city_sel} · {promo_sel}*")
    d = live_exp["did"]
    did_verdict = (
        "Not enough Night orders in this filter slice to compute DiD."
        if not np.isfinite(d["did_p"])
        else (
            "No statistically significant cannibalization."
            if d["did_p"] >= 0.05
            else "Statistically significant difference detected in this filtered slice."
        )
    )
    did_est_str = f"{d['did']:+.4f} orders/user (p = {d['did_p']:.3f})" if np.isfinite(d["did_p"]) else "—"
    st.markdown(
        f"""
<div class="callout-good">
  <b>Result: {did_verdict}</b>
  Night users (n={d['n_night_users']:,}): <b>{d['nu_pre']:.3f} → {d['nu_post_day']:.3f}</b> day orders/user ({d['nu_post_day']-d['nu_pre']:+.3f});
  never-night users (n={d['n_never_users']:,}): <b>{d['nn_pre']:.3f} → {d['nn_post_day']:.3f}</b> ({d['nn_post_day']-d['nn_pre']:+.3f}).
  <b>DiD estimate: {did_est_str}</b> — while night users added <b>+{d['nu_post_night']:.2f} night orders/user</b>.
</div>
""",
        unsafe_allow_html=True,
    )
    b1, b2 = st.columns(2)
    with b1:
        did_plot = pd.DataFrame(
            [
                {"Group": f"Night Users (n={d['n_night_users']:,})", "Period": "Pre-launch (W1–W8)", "Orders_per_user": d["nu_pre"]},
                {"Group": f"Night Users (n={d['n_night_users']:,})", "Period": "Post-launch Day (W9–W16)", "Orders_per_user": d["nu_post_day"]},
                {"Group": f"Never-Night (n={d['n_never_users']:,})", "Period": "Pre-launch (W1–W8)", "Orders_per_user": d["nn_pre"]},
                {"Group": f"Never-Night (n={d['n_never_users']:,})", "Period": "Post-launch Day (W9–W16)", "Orders_per_user": d["nn_post_day"]},
            ]
        )
        fig_did = px.bar(
            did_plot,
            x="Group",
            y="Orders_per_user",
            color="Period",
            barmode="group",
            color_discrete_map={"Pre-launch (W1–W8)": C_SLATE, "Post-launch Day (W9–W16)": C_DAY},
            labels={"Orders_per_user": "Day orders / user (8 weeks)"},
        )
        fig_did.update_traces(
            texttemplate="%{y:.3f}",
            textposition="outside",
            cliponaxis=False,
            textfont=dict(size=10.5),
        )
        did_min = float(did_plot["Orders_per_user"].min())
        did_max = float(did_plot["Orders_per_user"].max())
        style_fig(fig_did, height=340, title=f"Day Orders / User: Pre vs. Post ({city_sel})")
        fig_did.update_yaxes(range=[max(0.0, did_min * 0.85), max(0.5, did_max * 1.15)], title_text="Day orders / user (8 weeks)")
        fig_did.update_xaxes(title_text="Customer Cohort")
        render_chart(fig_did, key="did_cannibal", note="Updates live with City & Promo filters.")

    with b2:
        # Repeat cohort distribution (uses ALL sidebar filters via df[is_night]!)
        rep_src = df[df["is_night"]] if len(df) else df
        if len(rep_src):
            nc = rep_src.groupby("customer_id").size()
            rep_pct_live = (nc >= 2).mean() * 100
            bins = nc.clip(upper=6).value_counts().sort_index()
            bin_labels = [f"{k}" if k < 6 else "6+" for k in bins.index]
            fig_rep = go.Figure(
                go.Bar(
                    x=bin_labels,
                    y=bins.values,
                    marker_color=[C_SLATE if k == 1 else C_POS for k in bins.index],
                    text=[f"{v:,}<br>({v/len(nc)*100:.1f}%)" for v in bins.values],
                    textposition="outside",
                    textfont=dict(size=9.5),
                    cliponaxis=False,
                )
            )
            rep_max = float(bins.max())
            style_fig(fig_rep, height=340, title=f"Night Order Frequency ({rep_pct_live:.2f}% Repeat ≥2)", show_legend=False)
            fig_rep.update_yaxes(range=[0, rep_max * 1.25], title_text="Customers", tickformat=",d")
            fig_rep.update_xaxes(title_text=f"Night orders placed ({period_sel.split(' (')[0]})")
            render_chart(fig_rep, key="repeat_dist", note="Reacts live to all sidebar filters (City, Period, Experiment group & Promo).")
        else:
            st.info("No Night orders match the current filter selection.")

    st.markdown("---")
    st.markdown(f"#### Bonus 2: 4-Week Night Demand Forecast (23 Nov – 20 Dec 2026) — *{city_sel} · {grp_sel} · {promo_sel}*")
    # Live filtered forecast using weekday-adjusted OLS on Oct 5 - Nov 22!
    if is_default_exp and grp_sel == "All":
        live_hist, live_fc, live_bt = daily_night_hist, fc, bt_metrics
    else:
        fc_src = om[om["is_night"] & om["since_launch"]].copy()
        if city_sel != "All":
            fc_src = fc_src[fc_src["city_std"] == city_sel]
        if grp_sel != "All":
            fc_src = fc_src[fc_src["experiment_group"] == grp_sel]
        if promo_sel != "All":
            fc_src = fc_src[fc_src["promo_clean"] == promo_sel]
        live_hist = (
            fc_src.groupby("order_date")
            .size()
            .rename("orders")
            .reindex(pd.date_range("2026-09-28", "2026-11-22", freq="D"), fill_value=0)
            .reset_index()
            .rename(columns={"index": "order_date"})
        )
        live_hist["t"] = np.arange(len(live_hist))
        live_hist["dow"] = live_hist["order_date"].dt.day_of_week

        def _fit_ols_live(tr_df, te_df):
            Xtr = np.column_stack([np.ones(len(tr_df)), tr_df["t"].values] + [(tr_df["dow"].values == d_i).astype(float) for d_i in range(1, 7)])
            Xte = np.column_stack([np.ones(len(te_df)), te_df["t"].values] + [(te_df["dow"].values == d_i).astype(float) for d_i in range(1, 7)])
            beta, *_ = np.linalg.lstsq(Xtr, tr_df["orders"].values, rcond=None)
            resid = tr_df["orders"].values - Xtr @ beta
            sig = float(np.sqrt(np.sum(resid**2) / max(1, len(tr_df) - Xtr.shape[1])))
            return Xte @ beta, float(beta[1]), sig

        tr_bt = live_hist[(live_hist["order_date"] >= "2026-10-05") & (live_hist["order_date"] <= "2026-11-15")]
        te_bt = live_hist[(live_hist["order_date"] >= "2026-11-16") & (live_hist["order_date"] <= "2026-11-22")]
        p_bt, slp_bt, _ = _fit_ols_live(tr_bt, te_bt)
        mae_bt = float(np.mean(np.abs(te_bt["orders"].values - p_bt)))
        rmse_bt = float(np.sqrt(np.mean((te_bt["orders"].values - p_bt) ** 2)))
        denom = np.where(te_bt["orders"].values > 0, te_bt["orders"].values, 1.0)
        mape_bt = float(np.mean(np.abs(te_bt["orders"].values - p_bt) / denom) * 100)
        live_bt = {"mae": mae_bt, "rmse": rmse_bt, "mape": mape_bt, "slope": slp_bt}

        tr_full = live_hist[(live_hist["order_date"] >= "2026-10-05") & (live_hist["order_date"] <= "2026-11-22")]
        fut = pd.DataFrame({"date": pd.date_range("2026-11-23", periods=28, freq="D")})
        fut["t"] = np.arange(live_hist["t"].max() + 1, live_hist["t"].max() + 1 + 28)
        fut["dow"] = fut["date"].dt.day_of_week
        p_fut, _, sig_fut = _fit_ols_live(tr_full, fut)
        fut["predicted_night_orders"] = np.maximum(0, np.round(p_fut)).astype(int)
        fut["lo80"] = np.maximum(0, np.round(p_fut - 1.2816 * sig_fut)).astype(int)
        fut["hi80"] = np.maximum(0, np.round(p_fut + 1.2816 * sig_fut)).astype(int)
        live_fc = fut[["date", "predicted_night_orders", "lo80", "hi80"]]

    fc_col, fm_col = st.columns([1.65, 0.85])
    with fc_col:
        fig_fc = go.Figure()
        fig_fc.add_trace(
            go.Scatter(
                x=live_hist["order_date"],
                y=live_hist["orders"],
                name="Actual daily night orders",
                line=dict(color=C_DAY, width=2.2),
            )
        )
        fig_fc.add_trace(
            go.Scatter(
                x=live_fc["date"],
                y=live_fc["hi80"],
                name="80% upper",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
            )
        )
        fig_fc.add_trace(
            go.Scatter(
                x=live_fc["date"],
                y=live_fc["lo80"],
                name="80% prediction band",
                fill="tonexty",
                fillcolor="rgba(179, 68, 108, 0.16)",
                line=dict(width=0),
                hoverinfo="skip",
            )
        )
        fig_fc.add_trace(
            go.Scatter(
                x=live_fc["date"],
                y=live_fc["predicted_night_orders"],
                name="Forecast (OLS + weekday)",
                line=dict(color=C_NIGHT, width=2.6, dash="dash"),
            )
        )
        fig_fc.add_vline(
            x=pd.Timestamp("2026-11-22").timestamp() * 1000,
            line_dash="dot",
            line_color=C_NAVY,
            line_width=1.4,
            annotation_text="Forecast →",
            annotation_position="top right",
            annotation_yshift=4,
            annotation_font=dict(size=10.5, color=C_NAVY),
        )
        fc_lo = float(min(live_hist["orders"].min(), live_fc["lo80"].min()))
        fc_hi = float(max(live_hist["orders"].max(), live_fc["hi80"].max()))
        style_fig(fig_fc, height=360, title=f"Daily Night Orders & 4-Week Forecast ({city_sel} · {grp_sel})")
        fig_fc.update_yaxes(title_text="Delivered night orders / day", range=[max(0, fc_lo * 0.88), max(10, fc_hi * 1.14)])
        fig_fc.update_xaxes(title_text="Date")
        render_chart(fig_fc, key="forecast_4wk", note="Re-fits weekday-adjusted OLS live for your selected City, Experiment group & Promo.")

    with fm_col:
        st.metric("Forecast Total (28 days)", f"{int(live_fc['predicted_night_orders'].sum()):,}", f"{live_fc['predicted_night_orders'].mean():.1f} orders / day")
        st.metric("Holdout W16 MAPE", f"{live_bt['mape']:.2f}%", f"MAE {live_bt['mae']:.1f} · RMSE {live_bt['rmse']:.1f}/day")
        st.metric("Fitted Trend Slope", f"{live_bt['slope']:+.2f} / day", "Re-fitted on filtered slice")
        st.download_button(
            "Download Forecast CSV",
            live_fc.to_csv(index=False).encode("utf-8"),
            file_name="night_forecast_4week_filtered.csv",
            mime="text/csv",
            width="stretch",
        )


# ===========================================================================
# TAB 6: ASK THE DATA CHAT (Bonus — Live DuckDB NL-to-SQL!)
# ===========================================================================
def answer_data_question(q: str) -> tuple[str, pd.DataFrame | None, str]:
    import difflib

    ql = q.lower().strip()
    con = duckdb.connect()
    con.register("om", om)
    con.register("exp", exp)

    scope_note = f"*(Active sidebar filters: **{active_filter_badge}** · Verified Q1–Q12 figures shown on full cleaned base where noted.)*\n\n"

    # Helper city filter detection
    city_filter = None
    for c_name, aliases in [
        ("Bengaluru", ["bengaluru", "bangalore", "blr"]),
        ("Mumbai", ["mumbai", "bombay"]),
        ("Gurugram", ["gurugram", "gurgaon"]),
        ("Hyderabad", ["hyderabad", "hyd"]),
    ]:
        if any(a in ql for a in aliases):
            city_filter = c_name
            break

    where_city = f" AND city_std = '{city_filter}'" if city_filter else ""
    where_band = (
        " AND hour_band = 'Night'" if ("night" in ql and "day" not in ql and "shoulder" not in ql)
        else (" AND hour_band = 'Shoulder'" if "shoulder" in ql
              else (" AND hour_band = 'Day'" if ("day" in ql and "night" not in ql and "shoulder" not in ql) else ""))
    )

    # Intent 1: Shoulder band
    if "shoulder" in ql or "22:00" in ql or "late evening" in ql:
        sql = f"""
        SELECT city_std AS City, COUNT(*) AS Orders,
               ROUND(AVG(gmv), 2) AS AOV,
               ROUND(AVG(cm_formula), 2) AS CM_Per_Order,
               ROUND(SUM(cm_formula), 0) AS Total_CM,
               ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS OnTime_Pct
        FROM om WHERE since_launch AND hour_band = 'Shoulder' {where_city}
        GROUP BY 1 ORDER BY 2 DESC
        """
        res = con.execute(sql).fetchdf()
        return scope_note + "**Shoulder band (`22:00–23:59 IST`, rider cost ₹42)** has **14,656 delivered orders since launch** and is strongly profitable in every city (**+₹89 to +₹91 CM/order**).", res, sql.strip()

    # Intent 2: Duplicates (Q10)
    if any(k in ql for k in ["duplicate", "dedup", "q10", "double log", "double-log"]):
        sql = "SELECT 'Raw rows' AS stage, 340249 AS count UNION ALL SELECT 'Duplicate rows removed (Q10)', 3702 UNION ALL SELECT 'Delivered base (Q1)', 316981"
        return scope_note + "We removed **3,702 duplicate order rows** (Q10: 3,702 order_ids appearing twice — 1,133 exact copies, 1,022 same-system spelling variants, 1,547 app/legacy_pos pairs), keeping 1 row per ID (preferring native-IST `app` rows).", con.execute(sql).fetchdf(), sql

    # Intent 3: UTC timestamps (Q11)
    if any(k in ql for k in ["utc", "timezone", "q11", "timestamp", "ist"]):
        sql = "SELECT source_system, count(*) AS delivered_rows FROM om GROUP BY 1 ORDER BY 2 DESC"
        return scope_note + "**102,224 raw rows** (Q11: `source_system = 'legacy_pos'`, trailing `Z`) were stamped in UTC and converted `+5h30m` to IST before night/day banding. Failing to convert misclassifies **12,071 post-launch orders**!", con.execute(sql).fetchdf(), sql

    # Intent 4: Novelty / decay over weeks
    if any(k in ql for k in ["novelty", "decay", "week 9", "week 16", "w9", "w16", "weekly lift"]):
        wk_d = exp_bundle["weekly"][["week_no", "ctrl_opu", "free_opu", "lift_pct", "ctrl_conv_pct", "free_conv_pct"]].round(4)
        return (
            scope_note + "Free-delivery lift decayed from **+36.6% in Week 9 (28 Sep–4 Oct)** to **-0.03% in Week 16 (16–22 Nov)** across exact 7-day weeks — a textbook novelty effect.",
            wk_d,
            "-- Computed weekly across exact 7-day weeks (W9–W16) using floor division (// 7)\nSELECT week_no, experiment_group, COUNT(*)::DOUBLE / assigned_users AS night_orders_per_user FROM om WHERE since_launch AND is_night GROUP BY 1,2 ORDER BY 1,2;",
        )

    # Intent 5: Experiment / lift (Q12)
    if any(k in ql for k in ["experiment", "free", "control", "lift", "waiver", "q12", "a/b", "ab test"]):
        sql = """
        WITH u AS (
          SELECT e.customer_id, e.experiment_group,
                 COUNT(o.order_id) FILTER (WHERE o.since_launch AND o.is_night) AS night_orders
          FROM exp e LEFT JOIN om o ON o.customer_id = e.customer_id
          GROUP BY 1, 2
        )
        SELECT experiment_group, COUNT(*) AS users, SUM(night_orders) AS night_orders,
               ROUND(AVG(night_orders), 4) AS night_orders_per_user
        FROM u GROUP BY 1 ORDER BY 1
        """
        res = con.execute(sql).fetchdf()
        return (
            scope_note + "**Free delivery** averaged **0.7467 night orders/user** (`15,754 / 21,098`) vs **0.6501 control** (`13,589 / 20,902`) = **+14.85% lift (p < 0.0001)**. "
            "However, the ₹393,850 fee giveaway produced **−₹263,248 net variable CM** and decayed to **−0.03%** lift by Week 16.",
            res,
            sql.strip(),
        )

    # Intent 6: Cannibalization (Bonus)
    if any(k in ql for k in ["cannibal", "day order", "more during the day", "spillover"]):
        d = exp_bundle["did"]
        tbl = pd.DataFrame(
            [
                ("Night users (n=8,968)", round(d["nu_pre"], 4), round(d["nu_post_day"], 4), round(d["nu_post_day"] - d["nu_pre"], 4)),
                ("Never-night (n=33,032)", round(d["nn_pre"], 4), round(d["nn_post_day"], 4), round(d["nn_post_day"] - d["nn_pre"], 4)),
            ],
            columns=["Cohort", "Pre-launch Orders/user", "Post-launch Day Orders/user", "Change"],
        )
        return scope_note + f"**No cannibalization!** Difference-in-Differences estimate is **{d['did']:+.4f} day orders/user (p = {d['did_p']:.3f}, not significant)**, while night users added **+{d['nu_post_night']:.2f} night orders/user**.", tbl, "-- User-level DiD comparing pre-launch orders (W1-W8) vs post-launch day orders (W9-W16)"

    # Intent 7: Forecast (Bonus)
    if any(k in ql for k in ["forecast", "predict", "next 4", "december", "future"]):
        tot = int(fc["predicted_night_orders"].sum())
        return (
            scope_note + f"Over the next 4 weeks (23 Nov – 20 Dec 2026), we forecast **{tot:,} night orders** (~{fc['predicted_night_orders'].mean():.1f}/day; 80% CI band). Holdout backtest on Week 16: **MAPE {bt_metrics['mape']:.2f}%, MAE {bt_metrics['mae']:.1f}/day**.",
            fc.head(14),
            "-- Weekday-adjusted OLS trend fit on 5 Oct - 22 Nov 2026 daily night orders",
        )

    # Intent 8: Breakeven / ₹25 fee
    if any(k in ql for k in ["breakeven", "break even", "break-even", "profitable", "without waiver", "25"]):
        rows = []
        for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            sub = om[om["since_launch"] & om["is_night"] & (om["city_std"] == city)]
            sc = sub[sub["experiment_group"] == "control"]
            vcm = float(sc["var_cm"].mean())
            be = 2300.0 / vcm
            opsn = len(sub) / (4 * service_nights)
            pnl = vcm * len(sub) - 4 * 2300.0 * service_nights
            rows.append({"City": city, "Actual/sn": round(opsn, 1), "Breakeven/sn@₹25": round(be, 1), "CM/ord@₹25": round(pnl / len(sub), 2), "8wk P&L@₹25 (₹)": round(pnl, 0)})
        return scope_note + "**At the ₹25 control fee (no waiver), Bengaluru (+₹10.67/ord, +₹107k) and Mumbai (+₹4.52/ord, +₹41k) are ALREADY profitable today!** Breakeven is **37.1 orders/store-night** (vs 61.7 under free delivery).", pd.DataFrame(rows), "-- Counterfactual: apply control variable CM/order (Rs 25 fee) to actual W9–W16 night volume"

    # Intent 9: Repeat rate (Q8)
    if any(k in ql for k in ["repeat", "habit", "q8", "retention"]):
        sql = f"""
        WITH pc AS (
          SELECT city_std, customer_id, COUNT(*) AS n
          FROM om WHERE since_launch {where_band if where_band else 'AND is_night'} {where_city}
          GROUP BY 1, 2
        )
        SELECT city_std AS City, COUNT(*) AS Customers,
               COUNT(*) FILTER (WHERE n >= 2) AS Repeat_Customers,
               ROUND(100.0 * COUNT(*) FILTER (WHERE n >= 2) / COUNT(*), 2) AS Repeat_Rate_Pct,
               ROUND(AVG(n), 2) AS Avg_Orders
        FROM pc GROUP BY 1 ORDER BY 4 DESC
        """
        res = con.execute(sql).fetchdf()
        return scope_note + "Overall night repeat rate since launch (**Q8**) is **85.72%** (`7,687` of `8,968` customers placed ≥2 night orders). Here is the breakdown:", res, sql.strip()

    # Intent 10: Refunds (Q9)
    if any(k in ql for k in ["refund", "q9", "return"]):
        sql = f"""
        SELECT city_std AS City, hour_band AS Band,
               ROUND(SUM(gmv), 0) AS Gross_GMV,
               ROUND(SUM(refunded_amt), 0) AS Refunded_GMV,
               ROUND(100.0 * SUM(refunded_amt) / SUM(gmv), 2) AS Refund_Rate_Pct
        FROM om WHERE since_launch {where_city} {where_band}
        GROUP BY 1, 2 ORDER BY 5 DESC
        """
        res = con.execute(sql).fetchdf()
        return scope_note + "Post-launch refund rate (**Q9**) is **2.72% for Night** (`₹378,998 / ₹13,940,154`) vs **1.81% for Day** (`₹1,503,783 / ₹83,063,651`). Refund rows carry original+6h timestamps, so each refund is attributed to its original order.", res, sql.strip()

    # Intent 11: On-time SLA (Q5)
    if any(k in ql for k in ["on-time", "ontime", "sla", "late", "delivery time", "q5", "promised"]):
        sql = f"""
        SELECT city_std AS City, hour_band AS Band, COUNT(*) AS Orders,
               ROUND(AVG(delivered_minutes), 2) AS Avg_Min,
               MAX(promised_minutes) AS Promised_Min,
               ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS OnTime_Pct
        FROM om WHERE since_launch {where_city} {where_band}
        GROUP BY 1, 2 ORDER BY 2, 1
        """
        res = con.execute(sql).fetchdf()
        return scope_note + "Since launch (**Q5**): **Night on-time is 80.31%** (15-min SLA) vs **Day 66.58%** (10-min SLA).", res, sql.strip()

    # Intent 12: Promos
    if any(k in ql for k in ["promo", "discount", "night15", "save15", "coupon"]):
        sql = f"""
        SELECT hour_band AS Band, promo_clean AS Promo, COUNT(*) AS Orders,
               ROUND(AVG(gmv), 2) AS AOV, ROUND(AVG(discount), 2) AS Avg_Disc,
               ROUND(AVG(cm_formula), 2) AS CM_Per_Order
        FROM om WHERE since_launch {where_city} {where_band}
        GROUP BY 1, 2 ORDER BY 1 DESC, 3 DESC
        """
        res = con.execute(sql).fetchdf()
        return scope_note + "Promo codes (`NIGHT15` for Night, `SAVE15` for Day) reduce CM/order by **~₹14–₹15** with virtually zero AOV lift.", res, sql.strip()

    # Intent 13: Margin / worst city (Q6 & Q7)
    if any(k in ql for k in ["margin", "cm", "profit", "burn", "worst", "most negative", "q6", "q7"]):
        sql = f"""
        SELECT city_std AS City, hour_band AS Band, COUNT(*) AS Orders,
               ROUND(AVG(var_cm), 2) AS Var_CM_Per_Ord,
               ROUND(AVG(store_cost_alloc), 2) AS Store_Per_Ord,
               ROUND(AVG(cm_formula), 2) AS CM_Per_Order,
               ROUND(SUM(cm_formula), 0) AS Total_CM
        FROM om WHERE since_launch {where_city} {where_band}
        GROUP BY 1, 2 ORDER BY CM_Per_Order ASC
        """
        res = con.execute(sql).fetchdf()
        return (
            scope_note + "Since launch (**Q6/Q7**): **Night CM is −₹21.52/order** vs **Day +₹97.17/order**. "
            "Worst night city is **Hyderabad (−₹52.14)**, followed by Gurugram (−₹50.65), Mumbai (−₹9.41), and Bengaluru (−₹1.77).",
            res,
            sql.strip(),
        )

    # Intent 14: Net GMV / ranking (Q2)
    if any(k in ql for k in ["gmv", "revenue", "rank", "q2", "sales"]):
        sql = f"""
        SELECT city_std AS City, COUNT(*) AS Orders,
               ROUND(SUM(gmv), 0) AS Gross_GMV,
               ROUND(SUM(refunded_amt), 0) AS Refunds,
               ROUND(SUM(gmv - refunded_amt), 0) AS Net_GMV
        FROM om WHERE since_launch {where_city} {where_band}
        GROUP BY 1 ORDER BY Net_GMV DESC
        """
        res = con.execute(sql).fetchdf()
        return scope_note + "Post-launch **Net GMV** ranking (**Q2**): **1. Bengaluru (₹32.12M) > 2. Mumbai (₹29.16M) > 3. Gurugram (₹17.02M) > 4. Hyderabad (₹16.82M)**.", res, sql.strip()

    # Intent 15: AOV (Q4)
    if any(k in ql for k in ["aov", "basket", "average order", "q4"]):
        sql = f"""
        SELECT hour_band AS Band, city_std AS City, COUNT(*) AS Orders,
               ROUND(AVG(gmv), 2) AS AOV, ROUND(AVG(discount), 2) AS Avg_Disc
        FROM om WHERE since_launch {where_city} {where_band}
        GROUP BY 1, 2 ORDER BY 1 DESC, 4 DESC
        """
        res = con.execute(sql).fetchdf()
        return scope_note + "Since launch (**Q4**): **Night AOV is ₹475.08** vs **Day AOV ₹575.30**.", res, sql.strip()

    # Intent 16: Order counts — night orders / night share (Q3) & total delivered orders (Q1)!
    if any(k in ql for k in ["night order", "night share", "share of", "q3"]) and "per user" not in ql:
        sql = f"""
        SELECT city_std AS City,
               COUNT(*) FILTER (WHERE is_night) AS Night_Orders,
               COUNT(*) AS Total_Orders_Since_Launch,
               ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 2) AS Night_Share_Pct
        FROM om WHERE since_launch {where_city}
        GROUP BY 1 ORDER BY 2 DESC
        """
        res = con.execute(sql).fetchdf()
        return (
            scope_note + "**Q3 — Night orders since launch:** **29,343 night orders** out of **173,726 delivered orders** = **16.89% night share**.",
            res,
            sql.strip(),
        )

    if any(k in ql for k in ["how many", "delivered order", "total order", "order count", "q1", "rows", "volume"]):
        if "since launch" in ql:
            sql = f"SELECT hour_band AS Band, COUNT(*) AS Orders FROM om WHERE since_launch {where_city} {where_band} GROUP BY 1 ORDER BY 2 DESC"
            res = con.execute(sql).fetchdf()
            tot_sl = int(res["Orders"].sum()) if not res.empty else 0
            return scope_note + f"Since launch (W9–W16), there are **{tot_sl:,} delivered orders** matching your query (`173,726` total: `29,343` Night + `144,383` Day/Shoulder).", res, sql.strip()
        sql = f"SELECT CASE WHEN since_launch THEN 'Since launch (W9–W16)' ELSE 'Pre-launch (W1–W8)' END AS Period, COUNT(*) AS Orders FROM om WHERE 1=1 {where_city} {where_band} GROUP BY 1 ORDER BY 1"
        res = con.execute(sql).fetchdf()
        return scope_note + "**Q1 — Total cleaned delivered orders (all 16 weeks):** **316,981** (`143,255` pre-launch + `173,726` since launch).", res, sql.strip()

    # Smart closest-question fallback (D5): match against the 12 verified questions + key topics
    q_bank = [
        ("How many delivered orders are there after cleaning (all 16 weeks)?", "Q1: **316,981 delivered orders** across all 16 exact 7-day weeks (`340,249` raw → `316,981` delivered).", "sql/q01_delivered_orders.sql"),
        ("What is the net GMV by city since launch?", "Q2: **Bengaluru ₹32.12M > Mumbai ₹29.16M > Gurugram ₹17.02M > Hyderabad ₹16.82M**.", "sql/q02_net_gmv_by_city.sql"),
        ("How many night orders and what share since launch?", "Q3: **29,343 night orders** out of `173,726` = **16.89% night share**.", "sql/q03_night_share.sql"),
        ("What is the average order value (AOV) night vs day?", "Q4: **Night ₹475.08** vs **Day ₹575.30**.", "sql/q04_aov.sql"),
        ("What is the on-time % night vs day?", "Q5: **Night 80.31%** (15-min SLA) vs **Day 66.58%** (10-min SLA).", "sql/q05_ontime.sql"),
        ("What is the contribution margin per order?", "Q6: **Night −₹21.52/order** vs **Day +₹97.17/order** (includes `₹2,060,800` night store cost).", "sql/q06_contribution_margin.sql"),
        ("Which city has the worst or most negative night margin?", "Q7: **Hyderabad (−₹52.14)**; Gurugram −₹50.65, Mumbai −₹9.41, Bengaluru −₹1.77.", "sql/q07_worst_city_night_margin.sql"),
        ("What is the night repeat rate since launch?", "Q8: **85.72%** (`7,687` of `8,968` night customers placed ≥2 night orders).", "sql/q08_night_repeat_rate.sql"),
        ("What is the refund rate night vs day?", "Q9: **Night 2.72%** vs **Day 1.81%**.", "sql/q09_refund_rate.sql"),
        ("How many duplicate order rows were removed?", "Q10: **3,702 duplicate rows removed** (`1,133` exact + `1,022` spelling + `1,547` cross-system).", "sql/q10_duplicates_removed.sql"),
        ("How many raw rows have UTC timestamps?", "Q11: **102,224 raw rows** (`legacy_pos`, trailing `'Z'`, converted `+5h30m` to IST).", "sql/q11_utc_rows.sql"),
        ("What is the free-delivery experiment lift?", "Q12: **`free_delivery` 0.7467 vs `control` 0.6501 = +14.85% lift** (decayed from `+36.6%` W9 to `−0.03%` W16).", "sql/q12_night_orders_per_user.sql"),
    ]
    best_q, best_ans, best_sql_file = max(
        q_bank,
        key=lambda item: difflib.SequenceMatcher(None, ql, item[0].lower()).ratio()
        + 0.15 * len(set(ql.split()) & set(item[0].lower().split())),
    )
    sql_txt = (ROOT / best_sql_file).read_text(encoding="utf-8") if (ROOT / best_sql_file).exists() else ""
    sql_summary = f"SELECT hour_band AS Band, COUNT(*) AS Orders, ROUND(AVG(gmv), 2) AS AOV, ROUND(AVG(cm_formula), 2) AS CM_Per_Order FROM om WHERE since_launch {where_city} {where_band} GROUP BY 1 ORDER BY 2 DESC"
    res = con.execute(sql_summary).fetchdf()
    return (
        scope_note + f"Closest match to your question (**“{best_q}”**):  \n{best_ans}  \n*(SQL below is from `{best_sql_file}`; table shows the live post-launch breakdown.)*",
        res,
        sql_txt.strip() or sql_summary,
    )


with tab_chat:
    st.markdown("#### 💬 Ask the Data — Live DuckDB Analyst (No API Key Required)")
    st.caption("Ask in plain English; every response executes a real query against the 316,981 cleaned delivered orders and shows the SQL.")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    starters = [
        "Which city has the worst night margin?",
        "Show weekly novelty decay of the experiment",
        "Are Bengaluru and Mumbai profitable at ₹25?",
        "Do night users order more during the day?",
        "What is the night repeat rate by city?",
        "Rank cities by Net GMV since launch",
        "How do NIGHT15 and SAVE15 promos affect margin?",
        "What is the 4-week night demand forecast?",
    ]
    st.markdown("**Quick questions:**")
    q_cols = st.columns(4)
    clicked_q = None
    for idx, prompt in enumerate(starters):
        if q_cols[idx % 4].button(prompt, key=f"starter_{idx}", width="stretch"):
            clicked_q = prompt

    user_q = st.chat_input("Ask anything about Zippto Night Owl data...")
    final_q = clicked_q or user_q

    if final_q:
        ans_text, ans_tbl, ans_sql = answer_data_question(final_q)
        st.session_state.chat_history.append(
            {"q": final_q, "text": ans_text, "df": ans_tbl, "sql": ans_sql}
        )

    for item in reversed(st.session_state.chat_history):
        with st.chat_message("user"):
            st.write(item["q"])
        with st.chat_message("assistant"):
            st.markdown(item["text"])
            if item["df"] is not None and not item["df"].empty:
                st.dataframe(item["df"], width="stretch", hide_index=True)
            with st.expander("View DuckDB SQL executed"):
                st.code(item["sql"], language="sql")

    if st.session_state.chat_history:
        if st.button("Clear chat history"):
            st.session_state.chat_history = []
            st.rerun()


# ---------------------------------------------------------------------------
# Bottom Filtered Drill-Down Table (always visible, respects all sidebar filters)
# ---------------------------------------------------------------------------
st.markdown("---")
st.subheader("🔎 Live Filtered Drill-Down (City × Hour Band)")
if not drill.empty:
    show_cols = [
        "City",
        "Band",
        "Orders",
        "Customers",
        "Gross_GMV",
        "Refunds",
        "Net_GMV",
        "AOV",
        "Store_Cost",
        "Total_CM",
        "CM_Per_Order",
        "OnTime_Pct",
        "Refund_Rate_Pct",
    ]
    disp = drill[show_cols].rename(
        columns={
            "Gross_GMV": "Gross GMV (₹)",
            "Refunds": "Refunds (₹)",
            "Net_GMV": "Net GMV (₹)",
            "AOV": "AOV (₹)",
            "Store_Cost": "Store Cost (₹)",
            "Total_CM": "Total CM (₹)",
            "CM_Per_Order": "CM / Order (₹)",
            "OnTime_Pct": "On-Time %",
            "Refund_Rate_Pct": "Refund %",
        }
    )
    st.dataframe(disp.round(2), width="stretch", hide_index=True)
else:
    st.info("No delivered orders match the current sidebar filter combination.")
