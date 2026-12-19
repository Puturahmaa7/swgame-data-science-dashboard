import inspect
import pandas as pd
import streamlit as st
from src.components.ui import components
from src.components.ui.labels import fmt_value, label


def _branch_data(value, branch):
    if not isinstance(value, dict):
        return value

    if branch != "Gabungan" and branch in value:
        return value[branch]

    return value


def _is_scalar(item):
    return item is None or isinstance(item, (int, float, str, bool))


def _is_number(item):
    return isinstance(item, (int, float)) and not isinstance(item, bool)

_TEXT_ALIGN = (
    "alignment" in inspect.signature(st.column_config.TextColumn).parameters
)


def _dataframe(frame):
    display = frame.copy()
    config = {}

    for column in frame.columns:
        series = frame[column]
        title = label(column)

        if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
            display[column] = series.map(lambda v, c=column: fmt_value(c, v))
            options = {"alignment": "right"} if _TEXT_ALIGN else {}
            config[column] = st.column_config.TextColumn(title, **options)
        else:
            if str(column).lower() in ("month", "bulan"):
                display[column] = series.map(lambda v, c=column: fmt_value(c, v))
            config[column] = st.column_config.TextColumn(title)

    st.dataframe(
        display,
        width="stretch",
        hide_index=True,
        column_config=config,
    )

table = _dataframe


def _matrix(value, title=None):
    columns = list(value.keys())
    metrics = []
    for item in value.values():
        for key in item:
            if key not in metrics:
                metrics.append(key)

    rows = [
        [label(metric)] + [fmt_value(metric, value[column].get(metric), hint=title) for column in columns]
        for metric in metrics
    ]
    components.html_table(["Metrik", *[label(column) for column in columns]], rows)


def _render_body(title, value, branch):
    if isinstance(value, list):
        if not value:
            st.info("Belum ada data pada bagian ini.")
            return

        frame = pd.DataFrame(value)

        date_columns = [
            column for column in ("date", "tanggal", "businessDate", "orderDate")
            if column in frame.columns
        ]
        if date_columns and st.session_state.get("dashboard_view"):
            date_range = st.session_state["dashboard_view"].date_range
            if date_range:
                date_column = date_columns[0]
                dates = pd.to_datetime(frame[date_column], errors="coerce").dt.date
                frame = frame[dates.between(date_range[0], date_range[1])]

        if branch != "Gabungan" and "branchName" in frame.columns:
            frame = frame[frame["branchName"] == branch]

        if frame.empty:
            st.info("Tidak ada data untuk cabang yang dipilih.")
        else:
            _dataframe(frame)
        return

    if isinstance(value, dict):
        if not value:
            st.info("Tidak ada data untuk filter yang dipilih.")
            return

        numeric_items = {
            key: item for key, item in value.items() if _is_number(item)
        }

        if numeric_items:
            components.kpi_grid(
                [(label(key), fmt_value(key, item, hint=title), None) for key, item in numeric_items.items()]
            )

        remaining = {
            key: item for key, item in value.items() if key not in numeric_items
        }

        if remaining and all(
            isinstance(item, dict) and item and all(_is_scalar(v) for v in item.values())
            for item in remaining.values()
        ):
            _matrix(remaining, title)
            return

        for key, item in remaining.items():
            if isinstance(item, list):
                components.card_title(label(key))
                _render_body(key, item, branch)
            elif isinstance(item, dict):
                with st.expander(label(key), expanded=True):
                    _render_body(key, item, branch)
            else:
                st.write(f"**{label(key)}:** {fmt_value(key, item, hint=title)}")
        return

    if value is None:
        st.caption("Tidak tersedia.")
    else:
        st.write(value)


def _render_value(title, value, branch):
    value = _branch_data(value, branch)

    with components.card():
        components.card_title(title)
        _render_body(title, value, branch)


def render_page(title, description, view, question_number, sections):
    components.page_intro(description, view)

    if view is None:
        st.info(
            "Belum ada hasil analisis. Periksa koneksi database, "
            "lalu gunakan Perbarui data untuk menjalankan analisis pertama."
        )
        return

    result = view.q(question_number)

    for section_key, section_title in sections:
        if section_key not in result:
            continue
        _render_value(section_title, result[section_key], view.branch)


def render_section(title, value, branch="Gabungan"):
    _render_value(title, value, branch)