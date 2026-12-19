import streamlit as st

import forecast_data
import style
from formatting import format_branch_name, format_date, format_datetime_wita
from sidebar import LOGO_PATH, show_sidebar

st.set_page_config(
    page_title="SW Game | Forecasting Dashboard",
    page_icon=str(LOGO_PATH),
    layout="wide",
    initial_sidebar_state="auto",
)

style.inject_css()

PAGE_DESCRIPTIONS = {
    "Daftar Belanja": "Bahan yang perlu dibeli untuk 7 hari ke depan berdasarkan hasil forecast per cabang.",
    "Prediksi Harian": "Prediksi kebutuhan bahan per hari selama periode forecast.",
}


def load_run_list_or_stop():
    try:
        runs = forecast_data.load_run_list()
    except Exception as error:
        st.error("Dashboard belum dapat terhubung ke database.")
        st.caption(
            "Periksa DASHBOARD_DATABASE_URL (.env untuk lokal, Secrets untuk Streamlit Cloud). "
            f"Jenis error: {type(error).__name__}"
        )
        st.stop()

    if runs.empty:
        st.warning("Belum ada hasil forecast di database. Jalankan pipeline.py dulu.")
        st.stop()

    return runs


def load_items_or_stop(run_id):
    try:
        items = forecast_data.load_forecast_items(run_id)
    except Exception as error:
        st.error(f"Gagal membaca hasil forecast. Jenis error: {type(error).__name__}")
        st.stop()

    if items.empty:
        st.warning("Periode ini tidak punya baris hasil.")
        st.stop()

    return items


def build_run_labels(runs):
    """Label periode; periode kembar (run ulang) dibedakan dengan waktu hitung."""
    labels = [
        f"{format_date(start)} – {format_date(end)}"
        for start, end in zip(runs["period_start"], runs["period_end"])
    ]
    for index, label in enumerate(labels):
        if labels.count(label) > 1:
            labels[index] = f"{label} (dihitung {format_datetime_wita(runs['run_at'].iloc[index])})"
    return labels


def reset_filters(latest_run_id):
    st.session_state["run_filter"] = latest_run_id
    st.session_state["branch_filter"] = "Semua"


def keep_branch_selection():
    """Segmented control bisa dikosongkan; kembalikan ke Semua supaya filter selalu terisi."""
    if st.session_state.get("branch_filter") is None:
        st.session_state["branch_filter"] = "Semua"


def show_filter_bar(runs):
    """Tampilkan filter periode dan cabang. Kembalikan run_id, seluruh item run, dan kode cabang terpilih."""
    run_ids = runs["run_id"].tolist()
    run_labels = dict(zip(run_ids, build_run_labels(runs)))

    if st.session_state.get("run_filter") not in run_ids:
        st.session_state["run_filter"] = run_ids[0]

    with style.create_card("filter"):
        run_column, branch_column, reset_column = st.columns(
            [3, 3, 1], vertical_alignment="bottom", gap="medium"
        )

        with run_column:
            run_id = st.selectbox(
                "Periode prediksi", run_ids, format_func=run_labels.get, key="run_filter"
            )

        items = load_items_or_stop(run_id)
        branch_codes = sorted(items["branch"].dropna().unique())
        branch_options = ["Semua", *branch_codes]

        if st.session_state.get("branch_filter") not in branch_options:
            st.session_state["branch_filter"] = "Semua"

        with branch_column:
            selected_branch = st.segmented_control(
                "Cabang",
                branch_options,
                format_func=lambda code: "Semua" if code == "Semua" else format_branch_name(code),
                selection_mode="single",
                key="branch_filter",
                on_change=keep_branch_selection,
            )

        with reset_column:
            st.button(
                "Reset",
                icon=":material/restart_alt:",
                help="Kembalikan periode dan cabang ke bawaan",
                width="stretch",
                on_click=reset_filters,
                args=(run_ids[0],),
            )

    selected_codes = branch_codes if selected_branch in (None, "Semua") else [selected_branch]
    return run_id, items, selected_codes


def show_header(page_title, run, is_latest):
    computed_label = "Dihitung" if is_latest else "Hasil sebelumnya, dihitung"
    style.show_page_header(
        page_title,
        PAGE_DESCRIPTIONS.get(page_title, ""),
        [
            f"Prediksi {format_date(run['period_start'])} – {format_date(run['period_end'])}",
            f"Data penjualan sampai {format_date(run['data_end'])}",
            f"{computed_label} {format_datetime_wita(run['run_at'])}",
        ],
    )


def show_footer(run):
    style.show_footer(
        "SW Game | Forecasting Dashboard",
        [
            f"ID run: {run['run_id'][:8]}",
            f"Dihitung: {format_datetime_wita(run['run_at'])}",
            f"Data penjualan sampai: {format_date(run['data_end'])}",
        ],
    )



pages = [
    st.Page("pages/shopping_list.py", title="Daftar Belanja", icon=":material/shopping_cart:", default=True),
    st.Page("pages/daily_forecast.py", title="Prediksi Harian", icon=":material/bar_chart:"),
]
navigation = st.navigation(pages, position="hidden")
show_sidebar(pages)

runs = load_run_list_or_stop()

header_slot = st.container()
run_id, items, branch_codes = show_filter_bar(runs)

run = runs[runs["run_id"] == run_id].iloc[0]
st.session_state["forecast_view"] = {
    "run_id": run_id,
    "run": run,
    "items": items[items["branch"].isin(branch_codes)],
    "branch_codes": branch_codes,
}

with header_slot:
    show_header(navigation.title, run, is_latest=(run_id == runs["run_id"].iloc[0]))

navigation.run()
show_footer(run)