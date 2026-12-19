import pandas as pd
import streamlit as st
from src.data import streamlit_data
from src.data.formatting import tgl, waktu_wita
from src.components.ui import components
from src.components.ui import dashboard_shell

view = st.session_state.get("dashboard_view")

components.page_intro(
    "Daftar hasil analisis yang tersimpan. Memilih analisis pada bar filter "
    "akan menampilkan hasil tersebut pada seluruh halaman.",
    view,
    scope=False,
)

rows = streamlit_data.analyses(limit=100)
if rows:
    frame = pd.DataFrame(rows)
    columns = [
        column for column in
        ["id", "createdAt", "periodStart", "periodEnd", "label", "dataVersion", "jumlah_transaksi", "versi_pipeline"]
        if column in frame.columns
    ]
    frame = frame[columns].copy()
    frame["createdAt"] = frame["createdAt"].map(waktu_wita)
    frame["periodStart"] = frame["periodStart"].map(tgl)
    frame["periodEnd"] = frame["periodEnd"].map(tgl)
    st.dataframe(frame, use_container_width=True, hide_index=True)
else:
    st.info("Belum ada hasil analisis yang tersimpan.")

dashboard_shell.data_footer(view)