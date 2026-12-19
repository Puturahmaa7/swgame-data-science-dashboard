"""Halaman utama Dashboard SW Game.

Jalankan dari folder Dashboard/:
    streamlit run app.py

Halaman lain ada di folder pages/ dan muncul otomatis di menu samping.
"""
import streamlit as st

st.set_page_config(page_title="Dashboard SW Game", page_icon="📊", layout="wide")

st.title("Dashboard SW Game")
st.write(
    "Dashboard ini membaca hasil olahan data dari database. "
    "Pilih halaman di menu sebelah kiri."
)

st.subheader("Halaman")
st.page_link(
    "pages/2_Forecasting.py",
    label="Forecasting Stok 7 Hari: daftar belanja bahan per cabang",
    icon="📦",
)
# Halaman Analisis (pages/1_Analisis.py) dikerjakan terpisah.
# Setelah file itu ada, tambahkan st.page_link-nya di sini.

st.caption("Dashboard hanya membaca data. Perhitungan dijalankan terpisah oleh pipeline.")
