import html
import streamlit as st
from src.components.assets.glossary import GLOSARIUM, PANDUAN

BRANCH_COLORS = {
    "Bedugul": "#257de0",
    "Nangka": "#f47230",
}
FALLBACK_COLORS = ["#257de0", "#f47230", "#2a8f6b", "#6a4ce2"]


def branch_color(name, index=0):
    return BRANCH_COLORS.get(name, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

:root {
    --sw-bg: #f5f7fa;
    --sw-card: #ffffff;
    --sw-line: #e6e9ef;
    --sw-line-strong: #cfd5df;
    --sw-ink: #172033;
    --sw-muted: #5b6578;
    --sw-brand: #1d5fb8;
    --sw-brand-soft: #e8f1fd;
}

.stApp {
    background: var(--sw-bg);
    color: var(--sw-ink);
    font-family: 'Plus Jakarta Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
    font-variant-numeric: tabular-nums;
}
[data-testid="stHeader"] {
    background: transparent;
}
[data-testid="stMainBlockContainer"] {
    max-width: 1360px;
    padding: 1.6rem 2.5rem 3rem;
}
h1, h2, h3, h4 {
    color: var(--sw-ink);
    letter-spacing: -0.01em;
    font-family: inherit;
}
.stMarkdown p, label, [data-testid="stCaptionContainer"] {
    font-family: inherit;
}

.sw-title {
    margin: 0 0 8px;
    padding: 0;
    font-size: 30px;
    font-weight: 700;
    line-height: 1.2;
    letter-spacing: -0.02em;
    color: var(--sw-ink);
}
.sw-chips {
    margin: 14px 0 20px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
}
.sw-chip {
    display: inline-flex;
    align-items: center;
    padding: 6px 14px;
    border: 1px solid var(--sw-brand);
    border-radius: 8px;
    background: #e8eff8;
    color: var(--sw-brand);
    font-size: 13px;
    font-weight: 500;
    line-height: 1.3;
}
.sw-chip.warn { border-color: #b7791f; background: #fdf3dc; color: #7a4b00; }
.sw-chip.bad { border-color: #b42318; background: #fde8e6; color: #8f1d14; }
.stMarkdown p.sw-desc {
    margin: 0;
    font-size: 14px;
    color: var(--sw-muted);
}

div[class*="st-key-card"] {
    background: var(--sw-card);
    border: 1px solid var(--sw-line);
    border-radius: 12px;
    padding: 24px 28px !important;
}
.stMarkdown p.sw-card-title {
    margin: 0 0 4px;
    font-size: 17px;
    font-weight: 700;
    color: var(--sw-ink);
}
.stMarkdown p.sw-card-sub {
    margin: 0 0 12px;
    font-size: 13px;
    color: var(--sw-muted);
}

.kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 16px;
    margin: 4px 0 20px;
}
.kpi {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 20px;
    background: var(--sw-card);
    border: 1px solid var(--sw-line);
    border-radius: 12px;
}
[class*="st-key-card"] .kpi {
    background: #f7f9fc;
    border-color: transparent;
}
.kpi-label { font-size: 13px; color: var(--sw-muted); }
.kpi-value {
    font-size: 28px;
    font-weight: 700;
    letter-spacing: -0.02em;
    line-height: 1.15;
    color: var(--sw-ink);
}
.kpi-value.small { font-size: 21px; line-height: 1.3; overflow-wrap: anywhere; }
.kpi-sub { font-size: 12px; color: var(--sw-muted); }

.sw-table-wrap { overflow-x: auto; }
table.sw-table {
    width: 100%;
    min-width: 380px;
    border-collapse: separate;
    border-spacing: 0;
    font-size: 14px;
}
table.sw-table th, table.sw-table td {
    padding: 12px 12px;
    border: 0 !important;
    border-bottom: 1px solid var(--sw-line) !important;
    background: transparent !important;
    text-align: right;
    color: var(--sw-ink);
}
table.sw-table th:first-child, table.sw-table td:first-child { text-align: left; }
table.sw-table thead th {
    font-size: 12px;
    font-weight: 600;
    color: var(--sw-muted);
}
table.sw-table tbody th { font-weight: 500; }
table.sw-table tbody tr:last-child th,
table.sw-table tbody tr:last-child td { border-bottom: 0 !important; }
table.sw-table td.strong { font-weight: 700; }

.sw-bar {
    display: flex;
    gap: 2px;
    height: 28px;
}
.sw-bar > div:first-child { border-radius: 6px 0 0 6px; }
.sw-bar > div:last-child { border-radius: 0 6px 6px 0; }
.sw-bar > div:only-child { border-radius: 6px; }
.sw-legend {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 10px 16px;
    margin-top: 12px;
    font-size: 14px;
}
.sw-dot {
    display: inline-block;
    width: 10px;
    height: 10px;
    margin-right: 8px;
    border-radius: 3px;
}
.stMarkdown p.sw-insight {
    margin: 20px 0 0;
    padding: 16px 20px;
    background: #eef5fd;
    border-radius: 8px;
    font-size: 14px;
    line-height: 1.6;
}

.stMarkdown p.hb-head {
    margin: 18px 0 8px;
    font-size: 13px;
    font-weight: 600;
    color: var(--sw-muted);
}
.hb-row {
    display: grid;
    grid-template-columns: minmax(72px, min(var(--lw, 30%), 42%)) 1fr;
    align-items: center;
    gap: 10px;
    margin: 5px 0;
    font-size: 13px;
}
.hb-label {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--sw-ink);
}
.hb-track {
    position: relative;
    height: 24px;
    background: #f0f3f8;
    border-radius: 4px;
}
.hb-bar {
    position: absolute;
    top: 0;
    left: 0;
    height: 100%;
    border-radius: 4px;
}
.hb-text {
    position: absolute;
    top: 0;
    line-height: 24px;
    margin-left: 8px;
    font-size: 12px;
    color: var(--sw-ink);
    white-space: nowrap;
}
.hb-text.inside {
    margin-left: 0;
    padding-right: 8px;
    box-sizing: border-box;
    text-align: right;
    color: #ffffff;
    font-weight: 600;
    left: 0;
}
.hb-marker {
    position: absolute;
    top: -3px;
    bottom: -3px;
    border-left: 2px dashed #5b6578;
}
.hb-axis-y, .hb-axis-x {
    font-size: 12px;
    font-weight: 500;
    color: var(--sw-muted);
}
.hb-xrow { margin-top: 8px; }
.stMarkdown p.sw-axis {
    margin: 10px 0 0;
    font-size: 12px;
    color: var(--sw-muted);
}
.sw-stack {
    display: flex;
    gap: 2px;
    height: 30px;
}
.sw-stack > div {
    display: flex;
    align-items: center;
    justify-content: center;
    min-width: 2px;
    overflow: hidden;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
}
.sw-stack > div:first-child { border-radius: 6px 0 0 6px; }
.sw-stack > div:last-child { border-radius: 0 6px 6px 0; }
.sw-split {
    display: grid;
    grid-template-columns: 1fr 1fr;
    height: 28px;
    align-items: center;
}
.sw-split .neg { display: flex; justify-content: flex-end; height: 100%; }
.sw-split .pos { display: flex; justify-content: flex-start; height: 100%; border-left: 2px solid #5b6578; }
.sw-split .neg > div, .sw-split .pos > div {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100%;
    overflow: hidden;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
}
.sw-footer {
    margin-top: 8px;
    padding: 20px 0 4px;
    border-top: 1px solid var(--sw-line);
    text-align: center;
    color: var(--sw-muted);
    font-size: 13px;
    line-height: 1.7;
}
.sw-footer strong { color: var(--sw-ink); font-weight: 600; }
.stMarkdown p.sw-row-title { margin: 14px 0 6px; font-size: 14px; font-weight: 600; color: var(--sw-ink); }
.sw-legend-inline {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 18px;
    margin-top: 10px;
    font-size: 13px;
    color: var(--sw-ink);
}
.stMarkdown p.sw-note { margin: 10px 0 0; font-size: 12px; color: var(--sw-muted); }
.sw-dotcell { display: inline-block; width: 12px; height: 12px; border-radius: 50%; }

.stButton > button, [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-primary"] {
    min-height: 44px;
    border-radius: 8px;
    font-weight: 600;
    font-size: 14px;
}
[data-baseweb="select"] > div, [data-baseweb="input"], [data-testid="stDateInput"] input {
    min-height: 44px;
    border-radius: 8px;
    border-color: var(--sw-line-strong);
    background: #ffffff;
    font-size: 14px;
}
[data-testid="stWidgetLabel"] p {
    font-size: 12px;
    font-weight: 600;
    color: var(--sw-muted);
}
button:focus-visible, a:focus-visible, input:focus-visible {
    outline: 3px solid #7cb0f2 !important;
    outline-offset: 2px;
}
[data-testid="stAlert"] { border-radius: 10px; }
[data-testid="stDataFrame"] {
    border: 1px solid var(--sw-line);
    border-radius: 10px;
    overflow: hidden;
}
[data-testid="stExpander"] {
    background: #ffffff;
    border: 1px solid var(--sw-line);
    border-radius: 10px;
}

@media (max-width: 760px) {
    .hb-text { font-size: 11px; }
    .hb-row { grid-template-columns: minmax(64px, min(var(--lw, 32%), 36%)) 1fr; gap: 6px; }
    [data-testid="stMainBlockContainer"] { padding: 1rem 1rem 2rem; }
    .sw-title { font-size: 24px; }
    div[class*="st-key-card"] { padding: 18px 16px !important; }
    .kpi-value { font-size: 24px; }
}
</style>
"""


def inject_css():
    st.session_state["_card_seq"] = 0
    st.markdown(_CSS, unsafe_allow_html=True)


def card(name=None):
    st.session_state["_card_seq"] = st.session_state.get("_card_seq", 0) + 1
    suffix = name or st.session_state["_card_seq"]
    return st.container(key=f"card-{suffix}-{st.session_state['_card_seq']}")


def card_title(title, subtitle=None):
    st.markdown(
        f'<p class="sw-card-title">{html.escape(str(title))}</p>'
        + (f'<p class="sw-card-sub">{html.escape(subtitle)}</p>' if subtitle else ""),
        unsafe_allow_html=True,
    )


def kpi_grid(items):
    items = list(items)[:4]
    cards = ""
    for item in items:
        name, value, sub = item[0], item[1], item[2]
        small = len(item) > 3 and item[3]
        cards += (
            '<div class="kpi">'
            f'<span class="kpi-label">{html.escape(str(name))}</span>'
            f'<span class="kpi-value{" small" if small else ""}">{html.escape(str(value))}</span>'
            + (f'<span class="kpi-sub">{html.escape(str(sub))}</span>' if sub else "")
            + "</div>"
        )
    st.markdown(f'<div class="kpi-grid">{cards}</div>', unsafe_allow_html=True)


def html_table(headers, rows, strong_last=False):
    head = "".join(
        f'<th scope="col">{html.escape(str(h))}</th>' for h in headers
    )
    body = ""
    for row in rows:
        cells = f'<th scope="row">{html.escape(str(row[0]))}</th>'
        for index, cell in enumerate(row[1:], start=1):
            css = ' class="strong"' if strong_last and index == len(row) - 1 else ""
            cells += f"<td{css}>{html.escape(str(cell))}</td>"
        body += f"<tr>{cells}</tr>"

    st.markdown(
        '<div class="sw-table-wrap"><table class="sw-table">'
        f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>",
        unsafe_allow_html=True,
    )


def chips_html(items):
    return '<div class="sw-chips">' + "".join(items) + "</div>"


def chip(text, kind=""):
    return f'<span class="sw-chip {kind}">{html.escape(str(text))}</span>'


def page_intro(description, view, period_filtered=True, scope=True):
    chips = list(st.session_state.get("base_chips", []))
    if view is not None and scope:
        if period_filtered:
            text = view.caption
        else:
            from src.data.formatting import tgl

            text = (
                f"{view.scope_label} · Periode analisis "
                f"{tgl(view.row['periodStart'])} – {tgl(view.row['periodEnd'])}"
            )
        chips.append(chip(text))

    body = ""
    if description:
        body += f'<p class="sw-desc">{html.escape(description)}</p>'
    if chips:
        body += chips_html(chips)

    slot = st.session_state.get("intro_slot")
    st.session_state["intro_done"] = True
    if slot is not None:
        with slot:
            st.markdown(body, unsafe_allow_html=True)
    else:
        st.markdown(body, unsafe_allow_html=True)


def badge(value):
    colors = {
        "LULUS": "#16834A",
        "PERINGATAN": "#B7791F",
        "GAGAL": "#C53030",
    }
    color = colors.get(value, "#596579")
    return f'<span style="color:{color};font-weight:700">{value}</span>'


def status_chip(value):
    kind = {"LULUS": "", "PERINGATAN": "warn", "GAGAL": "bad"}.get(value, "")
    text = {
        "LULUS": "Data Lolos Validasi",
        "PERINGATAN": "Validasi Data: Ada Peringatan",
        "GAGAL": "Validasi Data: Gagal",
    }.get(value, f"Validasi Data: {value}")
    return chip(text, kind)


@st.dialog("Panduan dashboard", width="large")
def guide_dialog():
    for heading, items in PANDUAN:
        st.markdown(f"**{heading}**")
        st.markdown("\n".join(f"- {item}" for item in items))


@st.dialog("Glosarium", width="large")
def glossary_dialog():
    for title, description in GLOSARIUM:
        st.markdown(f"**{title}**")
        st.write(description)


def error_state(title, message, suggestion):
    st.error(title)
    st.write(message)
    st.info(suggestion)