import pandas as pd
import streamlit as st
from src.components.ui import charts
from src.components.ui import components
from src.components.ui.common import STATUS_TEXT, to_number, present, rows_for, total
from src.components.ui.ingredient_view import status_totals
from src.components.ui.page_renderer import table
from src.data import formatting
from src.insights import stock as stock_insights
from src.components.ui.insight_box import render_built

DESCRIPTION = (
    "Indikasi kebutuhan bahan untuk tujuh hari ke depan berdasarkan rata-rata "
    "pemakaian historis. Bukan purchase order."
)

STATUS_COLORS = {
    "zeroOrNegativeStock": charts.STATUS_COLORS["bad"],
    "belowMinimumStock": charts.STATUS_COLORS["warn"],
    "belowSevenDayNeed": charts.STATUS_COLORS["ok"],
}

HORIZON = 8


def _need(row):
    return to_number(row.get("shortfallValueIdr")) + to_number(row.get("negativeShortfallValueIdr"))


def render(view):
    components.page_intro(DESCRIPTION, view, period_filtered=False)

    if view is None:
        st.info("Belum ada hasil analisis. Gunakan Perbarui data untuk menjalankan analisis pertama.")
        return

    q4 = view.q(4)
    shortage = q4["kekurangan7HariIdr"]
    names = present(view, shortage)
    status = status_totals(view, q4)

    gap = total(shortage, names, "saldoNolDanPositif")
    gap_negative = total(shortage, names, "saldoNegatif")

    components.kpi_grid(
        [
            (
                "Kekurangan kebutuhan 7 hari",
                formatting.rupiah_ringkas(gap),
                f"Saldo negatif dicatat terpisah sebesar {formatting.rupiah(gap_negative)}" if gap_negative else "Batas bawah (hanya bahan yang memiliki HPP)",
            ),
            ("Habis di sistem", formatting.num(status["zeroOrNegativeStock"]), "Bahan dengan saldo nol atau negatif"),
            ("Di bawah stok minimum", formatting.num(status["belowMinimumStock"]), "Perlu dibeli lebih dahulu"),
            ("Di bawah kebutuhan 7 hari", formatting.num(status["belowSevenDayNeed"]), f"Sebanyak {formatting.num(status['aman'])} bahan lainnya aman"),
        ]
    )

    attention = rows_for(q4.get("bahanPerluPerhatian", []), names)

    with components.card("forecast-priority"):
        components.card_title(
            "Bahan prioritas untuk opname atau pembelian",
            "Sepuluh bahan dengan kebutuhan 7 hari terbesar per cabang. Garis putus-putus adalah batas 7 hari; "
            "cakupan dihitung dari rata-rata pemakaian seluruh periode dan saldo saat data diekstrak.",
        )
        columns = st.columns(len(names), gap="large")
        for column, name in zip(columns, names):
            rows = sorted(
                (r for r in attention if r.get("branchName") == name),
                key=lambda r: -_need(r),
            )[:10]
            with column:
                charts.hbars(
                    [
                        {
                            "label": r["name"],
                            "value": 0 if r.get("stockStatus") == "zeroOrNegativeStock" else to_number(r.get("coverDays")),
                            "text": (
                                "Habis di sistem"
                                if r.get("stockStatus") == "zeroOrNegativeStock"
                                else f"{formatting.num(r.get('coverDays'), 1)} hari"
                            ),
                            "color": STATUS_COLORS.get(r.get("stockStatus"), charts.NEUTRAL_LIGHT),
                        }
                        for r in rows
                    ],
                    max_value=HORIZON,
                    marker=7,
                    heading=name,
                    empty_text="Tidak ada bahan yang perlu diperhatikan.",
                    y_title="Bahan",
                    x_title="Cakupan stok (hari); garis putus-putus menandai batas 7 hari",
                )
        charts.legend(
            [
                ("Habis di sistem", STATUS_COLORS["zeroOrNegativeStock"]),
                ("Di bawah stok minimum", STATUS_COLORS["belowMinimumStock"]),
                ("Di bawah kebutuhan 7 hari", STATUS_COLORS["belowSevenDayNeed"]),
            ]
        )

    with components.card("forecast-table"):
        components.card_title(
            "Semua bahan yang perlu diperhatikan",
            "Bahan yang habis di sistem, berada di bawah stok minimum, atau di bawah kebutuhan 7 hari.",
        )
        if not attention:
            st.info("Tidak ada bahan yang perlu diperhatikan.")
        else:
            frame = pd.DataFrame(attention)
            frame["stockStatus"] = frame["stockStatus"].map(lambda s: STATUS_TEXT.get(s, s))
            table(frame)
            charts.note(
                "Nilai kekurangan dihitung dengan harga pokok (HPP), sehingga bahan yang tidak memiliki HPP tidak ikut dihitung. "
                "Konfirmasikan waktu pengiriman pemasok sebelum mengubah angka stok minimum."
            )

    render_built(stock_insights.forecast, view, key="forecast-insights")