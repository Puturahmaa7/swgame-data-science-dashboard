import pandas as pd
import streamlit as st
from src.components.ui import components
from src.components.ui.page_context import current_view
from src.components.ui import dashboard_shell

view = current_view()

components.page_intro("Hasil pemeriksaan validasi yang dijalankan oleh pipeline.", view, scope=False)

if view is None:
    st.info("Belum ada hasil analisis untuk ditampilkan.")
else:
    checks = view.meta.get("validasi", [])
    if checks:
        frame = pd.DataFrame(checks)
        st.dataframe(frame, use_container_width=True, hide_index=True)

        failed = frame[
            (frame["pelanggaran"] > 0)
            & (frame["wajib"] == True)
        ]
        warnings = frame[frame["pelanggaran"] > 0]

        col1, col2, col3 = st.columns(3)
        col1.metric("Pemeriksaan", len(frame))
        col2.metric("Temuan", int(frame["pelanggaran"].sum()))
        col3.metric("Temuan wajib", len(failed))

        if len(failed):
            st.error("Ada temuan pada pemeriksaan wajib.")
        elif len(warnings):
            st.warning("Ada temuan pada pemeriksaan non-wajib.")
        else:
            st.success("Seluruh pemeriksaan tidak menemukan pelanggaran.")
    else:
        st.info("Pipeline tidak menyertakan rincian validasi.")

dashboard_shell.data_footer(view)