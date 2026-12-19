import base64
from pathlib import Path

import streamlit as st

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.png"


@st.cache_data(show_spinner=False)
def load_logo_data_uri():
    if not LOGO_PATH.exists():
        return ""
    encoded = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def show_sidebar(pages):
    with st.sidebar:
        logo = load_logo_data_uri()
        image_html = f'<img src="{logo}" alt="Logo SW Game">' if logo else ""
        st.markdown(
            '<div class="brand-container">'
            f"{image_html}"
            '<div><div class="brand-name">SW Game</div>'
            '<div class="brand-description">Forecasting Dashboard</div></div>'
            "</div>"
            '<div class="section-label">Forecasting</div>',
            unsafe_allow_html=True,
        )

        for page in pages:
            st.page_link(page, label=page.title, icon=page.icon, use_container_width=True)