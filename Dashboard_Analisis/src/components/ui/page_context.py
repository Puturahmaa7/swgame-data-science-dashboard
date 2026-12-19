import streamlit as st
from src.components.ui import dashboard_shell


def current_view():
    return st.session_state.get("dashboard_view")


def render_custom(render_view, title, description, question_number, sections):
    view = current_view()

    try:
        render_view(view)
    except (LookupError, TypeError, ValueError, AttributeError):
        st.warning(
            "Hasil analisis ini tidak cocok dengan tampilan terbaru (kemungkinan dibuat "
            "oleh versi pipeline lama), sehingga ditampilkan dalam bentuk umum. "
            "Jalankan Perbarui data untuk mendapatkan tampilan lengkap."
        )
        from src.components.ui.page_renderer import render_page as generic

        generic(title, description, view, question_number, sections)

    dashboard_shell.data_footer(view)