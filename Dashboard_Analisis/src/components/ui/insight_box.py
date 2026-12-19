import streamlit as st
from src.components.ui import components
from src.insights.core import WHEN_LABEL


def render_insights(ins, key="page-insights"):
    """Tampilkan temuan dan rekomendasi berdasarkan hasil analisis."""
    findings, actions = ins.prepared()

    if not findings and not actions:
        return

    with components.card(key):
        components.card_title(
            "Insight & rekomendasi",
            ins.scope or "Ringkasan kondisi berdasarkan data dan filter yang dipilih.",
        )

        if findings:
            st.markdown("**Temuan**")

            for finding in findings:
                st.markdown(f"- {finding.text}")

        if actions:
            if findings:
                st.markdown("---")

            st.markdown("**Rekomendasi**")

            for number, action in enumerate(actions, start=1):
                when_label = WHEN_LABEL.get(action.when, "")
                prefix = f"**{when_label}:** " if when_label else ""

                st.markdown(
                    f"{number}. {prefix}{action.text}"
                )

        if ins.notes:
            if findings or actions:
                st.markdown("---")

            st.markdown("**Catatan penilaian**")
            for note in ins.notes:
                st.markdown(f"- {note}")


def render_built(build, *args, key="page-insights"):
    """Susun insight tanpa mengganggu tampilan halaman jika terjadi kesalahan."""
    try:
        ins = build(*args)

    except Exception:
        st.caption(
            "Insight belum tersedia untuk hasil analisis ini. "
            "Coba perbarui data agar insight dapat disusun kembali."
        )
        return

    render_insights(ins, key)