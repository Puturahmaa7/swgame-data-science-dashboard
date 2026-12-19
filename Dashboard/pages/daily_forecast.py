import pandas as pd
import streamlit as st

import charts
import forecast_data
import style
from formatting import format_branch_name, format_day_label

SNAPSHOT_TYPE = "tebakan_harian"


def build_daily_table(snapshots, branch_codes):
    """Gabungkan prediksi harian semua cabang terpilih. Kembalikan (tabel atau None, nama cabang yang gagal dibaca)."""
    tables = []
    unreadable_names = []

    for branch_code in branch_codes:
        branch_rows = snapshots[snapshots["branch"] == branch_code]
        branch_name = format_branch_name(branch_code)
        daily_table = None if branch_rows.empty else forecast_data.parse_daily_payload(branch_rows.iloc[0]["payload"])

        if daily_table is None:
            unreadable_names.append(branch_name)
        else:
            tables.append(daily_table.assign(branch=branch_name))

    return (pd.concat(tables, ignore_index=True) if tables else None), unreadable_names


def find_base_unit(items, ingredient_name):
    units = items.loc[items["ingredient_name"] == ingredient_name, "base_unit"].dropna().unique()
    return ", ".join(units)


def show_ingredient_chart(daily_table, items):
    ingredient_names = sorted(daily_table["ingredient_name"].dropna().unique())

    with style.create_card("daily-chart"):
        style.show_card_title(
            "Prediksi harian per bahan",
            "Pilih bahan untuk melihat jumlah prediksi tiap hari selama periode forecast.",
        )

        select_column, _ = st.columns([1, 2])
        ingredient_name = select_column.selectbox("Bahan", ingredient_names)

        selected = daily_table[daily_table["ingredient_name"] == ingredient_name]
        per_day = selected.groupby(["date", "branch"], as_index=False)["quantity"].sum()
        per_day["Hari"] = per_day["date"].map(format_day_label)
        per_day = per_day.rename(columns={"branch": "Cabang", "quantity": "Jumlah"})

        unit = find_base_unit(items, ingredient_name)
        charts.show_daily_bars(
            per_day,
            day_order=list(per_day.sort_values("date")["Hari"].unique()),
            branch_names=sorted(per_day["Cabang"].unique()),
            y_title=f"Jumlah prediksi ({unit})" if unit else "Jumlah prediksi",
        )


def show_all_ingredients_table(daily_table):
    wide_table = daily_table.pivot_table(
        index=["branch", "ingredient_name"], columns="date", values="quantity", aggfunc="sum"
    )
    wide_table = wide_table.rename(columns=format_day_label)
    wide_table["Total"] = wide_table.sum(axis=1)
    wide_table = wide_table.reset_index().rename(columns={"branch": "Cabang", "ingredient_name": "Bahan"})

    with style.create_card("daily-table"):
        style.show_card_title(
            "Prediksi harian semua bahan",
            "Jumlah prediksi per hari dan totalnya selama periode forecast.",
        )
        style.show_table(wide_table)


def show_raw_payloads(snapshots, branch_codes):
    """Bentuk payload belum dikenali: tampilkan apa adanya supaya tetap bisa diperiksa."""
    with st.expander("Isi payload"):
        for branch_code in branch_codes:
            for payload in snapshots.loc[snapshots["branch"] == branch_code, "payload"]:
                st.markdown(f"**{format_branch_name(branch_code)}**")
                st.json(payload)


def show_page():
    view = st.session_state["forecast_view"]

    try:
        snapshots = forecast_data.load_snapshot(view["run_id"], SNAPSHOT_TYPE)
    except Exception as error:
        st.error(f"Gagal membaca prediksi harian. Jenis error: {type(error).__name__}")
        return

    if snapshots.empty:
        st.info("Prediksi harian belum tersedia untuk run ini.")
        return

    daily_table, unreadable_names = build_daily_table(snapshots, view["branch_codes"])

    if daily_table is None:
        st.warning(
            "Bentuk data prediksi harian belum dikenali oleh halaman ini, "
            "jadi ditampilkan apa adanya."
        )
        show_raw_payloads(snapshots, view["branch_codes"])
        return

    if unreadable_names:
        st.warning(f"Prediksi harian untuk {' dan '.join(unreadable_names)} belum tersedia atau belum dapat dibaca.")

    show_ingredient_chart(daily_table, view["items"])
    show_all_ingredients_table(daily_table)


show_page()