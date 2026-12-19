import base64
from pathlib import Path
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[3]
LOGO_PATH = PROJECT_ROOT / "src" / "components" / "assets" / "logo.png"

NAV_GROUPS = [
    ("Analisis", ["Ringkasan", "Penjualan", "Performa Menu", "Pola Waktu"]),
    ("Stok", ["Bahan Baku", "Selisih Opname", "Perencanaan Stok"]),
    ("Data", ["Kualitas Data", "Riwayat Analisis"]),
]


@st.cache_data(show_spinner=False)
def _logo_data_uri():
    if not LOGO_PATH.exists():
        return ""
    encoded = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def load_sidebar_style():
    st.markdown(
        """
        <style>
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
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar(pages):
    load_sidebar_style()

    by_title = {page.title: page for page in pages}
    grouped = {title for _, titles in NAV_GROUPS for title in titles}
    groups = list(NAV_GROUPS)
    leftovers = [page.title for page in pages if page.title not in grouped]
    if leftovers:
        groups.append(("Lainnya", leftovers))

    with st.sidebar:
        logo = _logo_data_uri()
        image = f'<img src="{logo}" alt="Logo SW Game">' if logo else ""
        st.markdown(
            '<div class="brand-container">'
            f"{image}"
            '<div><div class="brand-name">SW Game</div>'
            '<div class="brand-description">Business Analytics Dashboard</div></div>'
            "</div>",
            unsafe_allow_html=True,
        )

        for group_name, titles in groups:
            st.markdown(
                f'<div class="section-label">{group_name}</div>',
                unsafe_allow_html=True,
            )
            for title in titles:
                page = by_title.get(title)
                if page is not None:
                    st.page_link(
                        page,
                        label=page.title,
                        icon=page.icon,
                        use_container_width=True,
                    )