import pandas as pd
import streamlit as st

import style
from formatting import DASH, format_branch_name, format_number

STATUS_BUY = "Beli"
COLUMN_LABELS = {
    "branch": "Cabang",
    "ingredient_name": "Bahan",
    "base_unit": "Satuan",
    "forecast_qty": "Prediksi 7 hari",
    "safety_stock": "Stok pengaman",
    "current_stock": "Stok saat ini",
    "buy_qty": "Jumlah beli",
    "status": "Status",
}


def summarize_buy_quantity(buy_items):
    """Total jumlah beli per satuan, contoh '1.200 gram · 30 pcs'."""
    totals = buy_items.groupby("base_unit")["buy_qty"].sum()
    return " · ".join(f"{format_number(total)} {unit}" for unit, total in totals.items()) or DASH


def show_kpi_cards(view):
    items = view["items"]
    buy_items = items[items["status"] == STATUS_BUY]
    branch_names = [format_branch_name(code) for code in view["branch_codes"]]

    kpi_items = [
        (
            "Bahan perlu dibeli",
            f"{len(buy_items)} dari {len(items)}",
            f"Bahan dipantau di {' dan '.join(branch_names)}",
        ),
        ("Total jumlah beli", summarize_buy_quantity(buy_items), "Dijumlahkan per satuan", True),
    ]

    if len(view["branch_codes"]) > 1:
        for branch_code in view["branch_codes"]:
            branch_items = items[items["branch"] == branch_code]
            branch_buy_items = branch_items[branch_items["status"] == STATUS_BUY]
            kpi_items.append(
                (
                    f"Perlu dibeli · {format_branch_name(branch_code)}",
                    f"{len(branch_buy_items)} dari {len(branch_items)}",
                    summarize_buy_quantity(branch_buy_items),
                )
            )

    style.show_kpi_grid(kpi_items)


def filter_items(items, statuses, search_text):
    filtered = items
    if statuses:
        filtered = filtered[filtered["status"].isin(statuses)]
    if search_text:
        filtered = filtered[filtered["ingredient_name"].str.contains(search_text, case=False, na=False)]
    return filtered.sort_values(["branch", "buy_qty"], ascending=[True, False])


def build_display_table(items):
    table = items[list(COLUMN_LABELS)].rename(columns=COLUMN_LABELS)
    table["Cabang"] = table["Cabang"].map(format_branch_name)
    return table


def show_shopping_table(view):
    items = view["items"]
    all_statuses = sorted(items["status"].dropna().unique())
    default_statuses = [STATUS_BUY] if STATUS_BUY in all_statuses else all_statuses

    with style.create_card("shopping-table"):
        style.show_card_title(
            "Daftar belanja bahan",
            "Prediksi kebutuhan, stok saat ini, dan jumlah yang perlu dibeli per cabang.",
        )

        status_column, search_column = st.columns(2, gap="medium")
        statuses = status_column.multiselect("Status", all_statuses, default=default_statuses)
        search_text = search_column.text_input("Cari bahan", placeholder="ketik sebagian nama bahan")

        table = build_display_table(filter_items(items, statuses, search_text))
        style.show_table(table)
        style.show_note(
            f"{len(table)} baris. Stok saat ini dihitung dari riwayat pergerakan stok; "
            "stok negatif dianggap 0. Jumlah beli sudah dibulatkan ke kelipatan satuan."
        )

        st.download_button(
            "Unduh tabel (CSV)",
            table.to_csv(index=False).encode("utf-8"),
            file_name=f"daftar_belanja_{pd.Timestamp(view['run']['period_start']):%Y-%m-%d}.csv",
            mime="text/csv",
            icon=":material/download:",
        )


def show_page():
    view = st.session_state["forecast_view"]
    show_kpi_cards(view)
    show_shopping_table(view)


show_page()