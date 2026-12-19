import html
from datetime import date, timedelta
import streamlit as st
from src.components.ui import components
from src.data import analysis_store, streamlit_data
from src.data.analysis_config import BRANCHES, GABUNGAN
from src.data.formatting import tgl, waktu_wita
from src.pipeline import pipeline_runner


def status_data(meta):
    checks = meta.get("validasi", [])

    if any(check.get("wajib") and check.get("pelanggaran", 0) for check in checks):
        return "GAGAL"

    if any(check.get("pelanggaran", 0) for check in checks):
        return "PERINGATAN"

    return "LULUS"


def auto_update():
    if st.session_state.get("auto_check_done"):
        return

    st.session_state["auto_check_done"] = True

    try:
        source_engine, analysis_engine = streamlit_data.get_engines()
        status = pipeline_runner.auto_check(
            source_engine,
            analysis_engine,
            settings=streamlit_data.get_settings(),
        )
    except Exception:
        status = "tidak_terbaca"

    if status == "perlu_konfirmasi":
        st.session_state["new_data_detected"] = True
    elif status == "tunggu_retry":
        st.session_state["auto_notice"] = (
            "info",
            "Pembaruan terakhir gagal. Tawaran pembaruan baru akan muncul lagi "
            f"setelah {streamlit_data.get_settings().retry_after_minutes} menit.",
        )
    elif status == "tidak_terbaca":
        st.session_state["auto_notice"] = (
            "info",
            pipeline_runner.MSG_CONNECT,
        )
    elif status == "sedang_berjalan":
        st.session_state["auto_notice"] = (
            "info",
            "Analisis sedang berjalan. Hasil terakhir tetap dapat digunakan.",
        )


def confirm_new_data():
    if not st.session_state.get("new_data_detected"):
        return

    st.info(
        "Ada perubahan pada data sumber sejak analisis terakhir. "
        "Apakah ingin menjalankan analisis baru?"
    )

    run_column, previous_column = st.columns(2)

    if run_column.button(
        "Jalankan analisis baru",
        type="primary",
        width="stretch",
        key="confirm_run_new",
    ):
        st.session_state["new_data_detected"] = False
        st.session_state["run_new_analysis"] = True
        st.rerun()

    if previous_column.button(
        "Gunakan analisis sebelumnya",
        width="stretch",
        key="confirm_use_previous",
    ):
        st.session_state["new_data_detected"] = False
        st.rerun()


def _run_pipeline(period=None, label=None):
    source_engine, analysis_engine = streamlit_data.get_engines()
    progress = st.empty()

    try:
        with st.spinner(
            "Pipeline sedang membaca, memvalidasi, dan menganalisis data..."
        ):
            outcome = pipeline_runner.renew_manual(
                source_engine,
                analysis_engine,
                settings=streamlit_data.get_settings(),
                period=period,
                label=label,
            )

    except analysis_store.RunInProgress:
        st.warning("Sudah ada proses analisis yang sedang berjalan.")
        return

    except Exception:
        st.error(pipeline_runner.MSG_GENERIC)
        return

    finally:
        progress.empty()

    if outcome.ok:

        st.cache_data.clear()

        st.session_state["_pending_analysis_id"] = outcome.analysis_id

        st.session_state.pop("date_filter_analysis_id", None)
        st.session_state.pop("period_filter", None)
        st.session_state.pop("applied_period_filter", None)

        st.session_state["renew_notice"] = outcome.message

        st.rerun()

    st.error(outcome.message)

    if outcome.kind == "VALIDASI":
        st.caption(
            "Analisis sebelumnya tetap digunakan. "
            "Periksa data sumber lalu coba lagi."
        )


def run_confirmed_update():
    if not st.session_state.pop("run_new_analysis", False):
        return

    _run_pipeline()


@st.dialog("Perbarui data", width="large")
def renew_dialog():
    st.write(
        "Pembaruan akan membuat hasil analisis baru. "
        "Analisis sebelumnya tidak ditimpa dan tetap tersedia di riwayat."
    )

    source_range = streamlit_data.source_range()
    if not source_range:
        st.warning("Rentang tanggal transaksi belum dapat dibaca dari sumber.")
        return

    earliest_date, latest_date = source_range
    mode = st.radio(
        "Periode analisis",
        ["Otomatis (3 bulan terakhir)", "Satu bulan penuh", "Rentang tanggal"],
        key="renew_period_mode",
    )

    period = None

    if mode == "Satu bulan penuh":
        month_options = []
        current = date(latest_date.year, latest_date.month, 1)
        earliest = date(earliest_date.year, earliest_date.month, 1)

        while current >= earliest:
            month_options.append(current.strftime("%Y-%m"))
            current = (
                date(current.year - 1, 12, 1)
                if current.month == 1
                else date(current.year, current.month - 1, 1)
            )

        selected_month = st.selectbox("Bulan", month_options)
        period = {"month": selected_month}

    elif mode == "Rentang tanggal":
        start_column, end_column = st.columns(2)
        start_date = start_column.date_input(
            "Tanggal mulai",
            value=max(earliest_date, latest_date - timedelta(days=90)),
            min_value=earliest_date,
            max_value=latest_date,
        )
        end_date = end_column.date_input(
            "Tanggal akhir",
            value=latest_date,
            min_value=earliest_date,
            max_value=latest_date,
        )

        if start_date > end_date:
            st.warning("Tanggal mulai tidak boleh setelah tanggal akhir.")
            return

        period = {
            "start": start_date.isoformat(),
            "end": end_date.isoformat(),
        }

    label = st.text_input(
        "Label analisis (opsional)",
        max_chars=80,
        placeholder="Contoh: setelah opname Desember",
    )

    if st.button("Mulai analisis", type="primary", width="stretch"):
        _run_pipeline(period=period, label=label)


def header(view, page_title):
    st.session_state["intro_done"] = False
    st.session_state["base_chips"] = []

    title_column, action_column = st.columns(
        [5, 3.2], vertical_alignment="center", gap="medium"
    )

    with title_column:
        st.markdown(
            f'<h1 class="sw-title">{html.escape(str(page_title))}</h1>',
            unsafe_allow_html=True,
        )

        if view:
            latest_id = streamlit_data.analyses(limit=1)
            is_latest = bool(latest_id and latest_id[0]["id"] == view.row["id"])
            label = f' · {view.row["label"]}' if view.row.get("label") else ""
            st.session_state["base_chips"] = [
                components.status_chip(status_data(view.meta)),
                components.chip(f'Transaksi terakhir {tgl(view.meta["sumberData"]["tanggalTransaksiTerbaru"])}'),
                components.chip(
                    f'{"Dianalisis" if is_latest else "Analisis sebelumnya"} '
                    f'{waktu_wita(view.row["createdAt"])}{label}'
                ),
            ]

    with action_column:
        guide_column, glossary_column, renew_column = st.columns([1, 1, 1.5])

        if guide_column.button(
            "Panduan",
            icon=":material/help:",
            help="Panduan dashboard",
            width="stretch",
        ):
            components.guide_dialog()

        if glossary_column.button(
            "Glosarium",
            icon=":material/menu_book:",
            help="Arti istilah yang dipakai",
            width="stretch",
        ):
            components.glossary_dialog()

        if renew_column.button(
            "Perbarui data",
            type="primary",
            icon=":material/refresh:",
            width="stretch",
            disabled=bool(streamlit_data.active_run()),
        ):
            renew_dialog()

    st.session_state["intro_slot"] = st.container()

    renewed_notice = st.session_state.pop("renew_notice", None)
    if renewed_notice:
        st.toast(renewed_notice, icon=":material/check_circle:")

    notice = st.session_state.pop("auto_notice", None)
    if notice:
        st.info(notice[1])

    confirm_new_data()
    run_confirmed_update()


def finish_intro():
    if st.session_state.get("intro_done"):
        return

    chips = st.session_state.get("base_chips", [])
    slot = st.session_state.get("intro_slot")
    if chips and slot is not None:
        with slot:
            st.markdown(components.chips_html(chips), unsafe_allow_html=True)


def _keep_branch_selection():
    if st.session_state.get("branch_filter_input") is None:
        st.session_state["branch_filter_input"] = st.session_state.get(
            "branch_filter", "Semua Cabang"
        )


def _as_date(value):
    return date.fromisoformat(value[:10]) if isinstance(value, str) else value


def filter_bar(rows):
    selected_row = None

    if "branch_filter" not in st.session_state:
        st.session_state["branch_filter"] = "Semua Cabang"

    if "branch_filter_input" not in st.session_state:
        st.session_state["branch_filter_input"] = st.session_state["branch_filter"]

    with components.card("filter"):
        branch_column, period_column, analysis_column, reset_column = st.columns(
            [2.3, 2.2, 2.6, 0.9], vertical_alignment="bottom", gap="medium"
        )

        with analysis_column:
            if rows:

                options = [row["id"] for row in rows]
                latest_id = rows[0]["id"]

                pending_id = st.session_state.pop("_pending_analysis_id", None)

                if pending_id in options:
                    st.session_state["analysis_pick"] = pending_id
                elif st.session_state.get("analysis_pick") not in options:
                    st.session_state["analysis_pick"] = latest_id

                if st.session_state.get("analysis_pick") not in options:
                    st.session_state["analysis_pick"] = latest_id

                selected_id = st.selectbox(
                    "Riwayat analisis",
                    options,
                    format_func=lambda item_id: next(
                        (
                            f'#{row["id"]} · {waktu_wita(row["createdAt"])}'
                            + (f' · {row["label"]}' if row.get("label") else "")
                            for row in rows
                            if row["id"] == item_id
                        ),
                        str(item_id),
                    ),
                    key="analysis_pick",
                )

                selected_row = streamlit_data.analysis(selected_id)
            else:
                st.caption("Belum ada hasil analisis tersimpan.")

        if not selected_row:
            with branch_column:
                st.caption("Pilih analisis terlebih dahulu untuk mengatur filter.")
            return None

        period_start = _as_date(selected_row["periodStart"])
        period_end = _as_date(selected_row["periodEnd"])

        if st.session_state.get("date_filter_analysis_id") != selected_row["id"]:
            st.session_state["date_filter_analysis_id"] = selected_row["id"]
            st.session_state["period_filter"] = (period_start, period_end)
            st.session_state["applied_period_filter"] = (period_start, period_end)

        st.session_state.setdefault("period_filter", (period_start, period_end))
        st.session_state.setdefault(
            "applied_period_filter", (period_start, period_end)
        )

        if st.session_state.pop("reset_dashboard_filter", False):
            st.session_state["branch_filter"] = "Semua Cabang"
            st.session_state["branch_filter_input"] = "Semua Cabang"
            st.session_state["period_filter"] = (period_start, period_end)
            st.session_state["applied_period_filter"] = (period_start, period_end)

        current_period = st.session_state["period_filter"]

        if (
            not isinstance(current_period, (tuple, list))
            or len(current_period) != 2
            or current_period[0] is None
            or current_period[1] is None
            or current_period[0] < period_start
            or current_period[1] > period_end
        ):
            st.session_state["period_filter"] = (period_start, period_end)

        with branch_column:
            st.segmented_control(
                "Cabang",
                options=["Semua Cabang", *BRANCHES],
                format_func=lambda name: "Semua" if name == "Semua Cabang" else name,
                selection_mode="single",
                key="branch_filter_input",
                on_change=_keep_branch_selection,
            )
            st.session_state["branch_filter"] = (
                st.session_state.get("branch_filter_input") or "Semua Cabang"
            )

        with period_column:
            selected_period = st.date_input(
                "Periode tampilan",
                min_value=period_start,
                max_value=period_end,
                format="DD/MM/YYYY",
                key="period_filter",
            )

        valid_period = (
            isinstance(selected_period, (tuple, list))
            and len(selected_period) == 2
            and selected_period[0] is not None
            and selected_period[1] is not None
        )

        if valid_period and selected_period[0] <= selected_period[1]:
            st.session_state["applied_period_filter"] = tuple(selected_period)
            warning = None
        elif valid_period:
            warning = "Tanggal mulai tidak boleh melebihi tanggal akhir."
        else:
            warning = "Pilih tanggal mulai dan tanggal akhir."

        with reset_column:
            if st.button(
                "Reset",
                icon=":material/restart_alt:",
                help="Kembalikan cabang dan periode ke bawaan",
                width="stretch",
                key="reset_dashboard_filter_button",
            ):
                st.session_state["reset_dashboard_filter"] = True
                st.rerun()

        if warning:
            st.warning(warning)

    selected_branch = st.session_state["branch_filter"]

    return streamlit_data.View(
        row=selected_row,
        result=selected_row["result"],
        branch=(
            GABUNGAN
            if selected_branch == "Semua Cabang"
            else selected_branch
        ),
        date_range=st.session_state["applied_period_filter"],
    )


def data_footer(view):
    if not view:
        return

    details = " | ".join(
        [
            f'ID analisis: {view.row["id"]}',
            f'Dibuat: {waktu_wita(view.row["createdAt"])}',
            f'Versi pipeline: {view.meta.get("versiPipeline", "—")}',
            f'Versi data: {view.row.get("dataVersion") or "—"}',
            f'Status validasi: {status_data(view.meta)}',
        ]
    )
    st.markdown(
        '<div class="sw-footer">'
        "<strong>SW Game | Business Analytics Dashboard</strong><br>"
        f"{html.escape(details)}"
        "</div>",
        unsafe_allow_html=True,
    )