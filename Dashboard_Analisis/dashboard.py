import streamlit as st
from src.components.ui import components, dashboard_shell
from src.components.ui.sidebar import render_sidebar
from src.data import streamlit_data

st.set_page_config(
    page_title="SW Game | Business Analytics Dashboard",
    page_icon="src/components/assets/logo.png",
    layout="wide",
    initial_sidebar_state="auto",
)

components.inject_css()

try:
    dashboard_shell.auto_update()
    rows = streamlit_data.analyses()
except Exception:
    st.error("Dashboard belum dapat terhubung ke database.")
    st.caption("Periksa SOURCE_DATABASE_URL dan ANALYSIS_DATABASE_URL pada file .env.")
    st.stop()

pages = [
    st.Page("pages/overview.py", title="Ringkasan", icon=":material/dashboard:", default=True),
    st.Page("pages/sales.py", title="Penjualan", icon=":material/payments:"),
    st.Page("pages/menu.py", title="Performa Menu", icon=":material/restaurant:"),
    st.Page("pages/transaction.py", title="Pola Waktu", icon=":material/schedule:"),
    st.Page("pages/ingredient.py", title="Bahan Baku", icon=":material/inventory_2:"),
    st.Page("pages/stock_opname.py", title="Selisih Opname", icon=":material/fact_check:"),
    st.Page("pages/stock_plan.py", title="Perencanaan Stok", icon=":material/trending_up:"),
    st.Page("pages/data_quality.py", title="Kualitas Data", icon=":material/verified:"),
    st.Page("pages/data_history.py", title="Riwayat Analisis", icon=":material/history:"),
]

navigation = st.navigation(pages, position="hidden")

render_sidebar(pages)

header_slot = st.container()
view = dashboard_shell.filter_bar(rows)
st.session_state["dashboard_view"] = view

with header_slot:
    dashboard_shell.header(view, navigation.title)

navigation.run()
dashboard_shell.finish_intro()