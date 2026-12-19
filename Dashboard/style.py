import html

import pandas as pd
import streamlit as st

from formatting import format_number

CSS = """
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

/* ---------- Dasar halaman ---------- */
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

/* ---------- Header halaman ---------- */
.sw-title {
    margin: 0 0 8px;
    padding: 0;
    font-size: 30px;
    font-weight: 700;
    line-height: 1.2;
    letter-spacing: -0.02em;
    color: var(--sw-ink);
}
.stMarkdown p.sw-desc {
    margin: 0;
    font-size: 14px;
    color: var(--sw-muted);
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

/* ---------- Kartu ---------- */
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
.stMarkdown p.sw-note {
    margin: 10px 0 0;
    font-size: 12px;
    color: var(--sw-muted);
}

/* ---------- Kartu angka (KPI) ---------- */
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

/* ---------- Tombol, input, tabel ---------- */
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

/* ---------- Footer ---------- */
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

/* ---------- Sidebar ---------- */
[data-testid="stSidebar"] {
    background-color: #ffffff;
    border-right: 1px solid #e6e9ef;
}
[data-testid="stSidebarContent"] {
    padding: 0.6rem 0.9rem 1.5rem;
}
.brand-container {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 0.4rem 0 1.4rem;
    padding: 0 8px;
}
.brand-container img { width: 40px; height: auto; }
.brand-name {
    font-size: 16px;
    font-weight: 700;
    color: #172033;
    line-height: 1.2;
}
.brand-description {
    font-size: 12px;
    color: #5b6578;
}
.section-label {
    font-size: 12px;
    font-weight: 600;
    color: #5b6578;
    display: block;
    height: 38px;
    line-height: 26px;
    margin: 14px 0 0;
    padding: 0 12px;
}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] {
    display: flex;
    align-items: center;
    min-height: 44px;
    padding: 6px 12px;
    margin-bottom: 2px;
    border-radius: 8px;
    color: #172033;
    font-size: 14px;
    font-weight: 500;
}
[data-testid="stSidebarContent"] [data-testid="stVerticalBlock"] {
    gap: 0.15rem;
}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover {
    background-color: #f0f3f8;
}

/* ---------- Layar kecil ---------- */
@media (max-width: 760px) {
    [data-testid="stMainBlockContainer"] { padding: 1rem 1rem 2rem; }
    .sw-title { font-size: 24px; }
    div[class*="st-key-card"] { padding: 18px 16px !important; }
    .kpi-value { font-size: 24px; }
}
</style>
"""

def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def create_card(name):
    """Kartu putih berbingkai; nama harus unik di satu halaman."""
    return st.container(key=f"card-{name}")


def show_card_title(title, subtitle=None):
    subtitle_html = f'<p class="sw-card-sub">{html.escape(subtitle)}</p>' if subtitle else ""
    st.markdown(
        f'<p class="sw-card-title">{html.escape(title)}</p>{subtitle_html}',
        unsafe_allow_html=True,
    )


def show_note(text):
    st.markdown(f'<p class="sw-note">{html.escape(text)}</p>', unsafe_allow_html=True)


def show_page_header(title, description, chip_texts):
    chips = "".join(f'<span class="sw-chip">{html.escape(text)}</span>' for text in chip_texts)
    st.markdown(
        f'<h1 class="sw-title">{html.escape(title)}</h1>'
        f'<p class="sw-desc">{html.escape(description)}</p>'
        f'<div class="sw-chips">{chips}</div>',
        unsafe_allow_html=True,
    )


def show_kpi_grid(kpi_items):
    """Maksimal empat kartu angka. Tiap item: (label, nilai, keterangan, nilai_kecil=False)."""
    cards = ""
    for item in list(kpi_items)[:4]:
        label, value, subtitle = item[0], item[1], item[2]
        value_class = "kpi-value small" if len(item) > 3 and item[3] else "kpi-value"
        subtitle_html = f'<span class="kpi-sub">{html.escape(str(subtitle))}</span>' if subtitle else ""
        cards += (
            '<div class="kpi">'
            f'<span class="kpi-label">{html.escape(str(label))}</span>'
            f'<span class="{value_class}">{html.escape(str(value))}</span>'
            f"{subtitle_html}</div>"
        )
    st.markdown(f'<div class="kpi-grid">{cards}</div>', unsafe_allow_html=True)


def show_table(frame):
    """Tabel dengan angka gaya Indonesia dan kolom angka rata kanan."""
    display = frame.copy()
    column_config = {}

    for column in frame.columns:
        if pd.api.types.is_numeric_dtype(frame[column]):
            is_whole = (frame[column].dropna() % 1 == 0).all()
            decimals = 0 if is_whole else 1
            display[column] = frame[column].map(lambda value: format_number(value, decimals))
            column_config[column] = st.column_config.TextColumn(column, alignment="right")
        else:
            column_config[column] = st.column_config.TextColumn(column)

    st.dataframe(display, width="stretch", hide_index=True, column_config=column_config)


def show_footer(title, details):
    st.markdown(
        '<div class="sw-footer">'
        f"<strong>{html.escape(title)}</strong><br>"
        f'{html.escape(" | ".join(details))}'
        "</div>",
        unsafe_allow_html=True,
    )