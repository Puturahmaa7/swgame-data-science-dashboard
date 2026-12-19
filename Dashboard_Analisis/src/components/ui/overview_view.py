import streamlit as st
from src.components.ui import charts
from src.components.ui import components
from src.components.ui import sales_view
from src.components.ui.common import to_number, present, rows_for, total
from src.components.ui.ingredient_view import status_totals
from src.components.ui.common import STATUS_TEXT
from src.data import formatting
from src.insights import overview as overview_insights
from src.components.ui.insight_box import render_built

DESCRIPTION = "Gambaran umum performa F&B dari hasil analisis tersimpan."


def _sales_metrics(view):
    parsed = sales_view._branch_rows(view.q(1).get("perCabang"))
    if parsed is None:
        return None
    branches, combined = parsed
    return combined if view.gabungan else branches.get(view.branch)


def render(view):
    components.page_intro(DESCRIPTION, view)

    if view is None:
        st.info("Belum ada hasil analisis. Gunakan Perbarui data untuk menjalankan analisis pertama.")
        return

    sales = _sales_metrics(view) or {}
    q4 = view.q(4)
    q5 = view.q(5)

    status = status_totals(view, q4)
    tracked = sum(status.values())

    summary = q5["ringkasan"]
    names5 = present(view, summary)
    items = total(summary, names5, "itemCount")
    diff_items = total(summary, names5, "diffItemCount")

    per_day = sales.get("avgDailyTransactions")
    components.kpi_grid(
        [
            ("Total pendapatan", formatting.rupiah_ringkas(sales.get("totalRevenue")), f"Selama {view.days} hari"),
            (
                "Jumlah transaksi",
                formatting.num(sales.get("transactionCount")),
                f"Rata-rata {formatting.num(per_day, 1)} transaksi per hari" if per_day is not None else None,
            ),
            (
                "Bahan perlu perhatian",
                formatting.num(tracked - status["aman"]),
                f"{formatting.num(status['zeroOrNegativeStock'])} bahan habis di sistem",
            ),
            (
                "Item opname berselisih",
                formatting.pct(diff_items / items * 100, 1) if items else formatting.DASH,
                f"{formatting.num(diff_items)} dari {formatting.num(items)} item opname",
            ),
        ]
    )

    per_month = view.q(1).get("revenuePerBulan")
    if per_month:
        sales_view._monthly_chart(per_month, view)

    q2 = view.q(2)
    with components.card("ov-menu"):
        components.card_title("Menu dengan pendapatan tertinggi")
        charts.hbars(
            [
                {
                    "label": r["name"],
                    "value": to_number(r.get("revenue")),
                    "text": f"{formatting.rupiah_ringkas(r.get('revenue'))} ({formatting.pct(r.get('revenueContributionPct'), 1)})",
                    "color": charts.NEUTRAL_DARK,
                }
                for r in q2["top10RevenueGabungan"][:5]
            ],
            y_title="Menu",
            x_title="Pendapatan (Rp) dan kontribusi terhadap total pendapatan (%)",
        )

    names = present(view, q4["kekurangan7HariIdr"])
    attention = rows_for(q4.get("bahanPerluPerhatian", []), names)
    with components.card("ov-attention"):
        components.card_title(
            "Bahan yang perlu diperhatikan",
            "Lima bahan dengan kebutuhan 7 hari terbesar.",
        )
        top = sorted(attention, key=lambda r: -(to_number(r.get("shortfallValueIdr")) + to_number(r.get("negativeShortfallValueIdr"))))[:5]
        if not top:
            st.success("Tidak ada bahan yang perlu diperhatikan.")
        else:
            components.html_table(
                ["Bahan", "Cabang", "Status", "Cakupan"],
                [
                    [
                        r["name"],
                        r.get("branchName", formatting.DASH),
                        STATUS_TEXT.get(r.get("stockStatus"), ""),
                        "Habis" if r.get("stockStatus") == "zeroOrNegativeStock" else f"{formatting.num(r.get('coverDays'), 1)} hari",
                    ]
                    for r in top
                ],
            )

    render_built(overview_insights.build, view, key="overview-insights")