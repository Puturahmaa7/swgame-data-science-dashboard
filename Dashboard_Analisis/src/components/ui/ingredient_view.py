import pandas as pd
import streamlit as st
from src.components.ui import charts
from src.components.ui import components
from src.components.ui.common import to_number, present, total
from src.data import formatting
from src.insights import stock as stock_insights
from src.components.ui.insight_box import render_built

DESCRIPTION = "Pemakaian bahan, nilai stok masuk, dan nilai reject berdasarkan resep (BOM)."


def status_totals(view, q4):
    counts = q4.get("jumlahBahanPerStatusStok", {}) or {}
    names = present(view, counts)
    keys = ("aman", "belowSevenDayNeed", "belowMinimumStock", "zeroOrNegativeStock")
    return {key: int(total(counts, names, key)) for key in keys}


def render(view):
    components.page_intro(DESCRIPTION, view, period_filtered=False)

    if view is None:
        st.info("Belum ada hasil analisis. Gunakan Perbarui data untuk menjalankan analisis pertama.")
        return

    q4 = view.q(4)
    totals = q4["totalNilaiPerCabang"]
    names = present(view, totals)

    usage = total(totals, names, "usageValueIdr")
    stock_in = total(totals, names, "stockInValueIdr")
    reject = total(totals, names, "rejectValueIdr")
    status = status_totals(view, q4)
    tracked = sum(status.values())
    attention = tracked - status["aman"]

    stock_vs_usage = formatting.delta_pct(usage, stock_in)
    components.kpi_grid(
        [
            ("Nilai pemakaian bahan", formatting.rupiah_ringkas(usage), "Hanya bahan yang memiliki HPP (batas bawah)"),
            (
                "Nilai stok masuk",
                formatting.rupiah_ringkas(stock_in),
                (f"{formatting.pct(abs(stock_vs_usage), 1)} {'lebih tinggi' if stock_vs_usage >= 0 else 'lebih rendah'} daripada nilai pemakaian") if stock_vs_usage is not None else None,
            ),
            (
                "Nilai reject",
                formatting.rupiah_ringkas(reject),
                f"{formatting.pct(reject / usage * 100, 1)} dari nilai pemakaian" if usage else None,
            ),
            ("Bahan perlu perhatian", formatting.num(attention), f"Dari {formatting.num(tracked)} bahan yang terpakai"),
        ]
    )

    top10 = q4["top10BahanPemakaianNilai"]
    top_names = present(view, top10)
    peak = max([to_number(r.get("usageValueIdr")) for name in top_names for r in top10[name]] + [1])

    with components.card("ing-top"):
        components.card_title(
            "10 bahan dengan nilai pemakaian tertinggi",
            "Panjang batang memakai skala yang sama untuk kedua cabang. Tiga bahan teratas diberi warna cabang.",
        )
        columns = st.columns(len(top_names), gap="large")
        for index, (column, name) in enumerate(zip(columns, top_names)):
            with column:
                charts.hbars(
                    [
                        {
                            "label": r["name"],
                            "value": to_number(r.get("usageValueIdr")),
                            "text": (
                                f"{formatting.rupiah_ringkas(r.get('usageValueIdr'))} · "
                                f"{formatting.num(r.get('avgDailyUsage'), 1)} {r.get('baseUnit', '')}/hari"
                            ),
                            "color": components.branch_color(name, index) if rank < 3 else charts.NEUTRAL_LIGHT,
                        }
                        for rank, r in enumerate(top10[name])
                    ],
                    max_value=peak,
                    heading=name,
                    y_title="Bahan",
                    x_title="Nilai pemakaian (Rp) dan rata-rata pemakaian per hari",
                )

    monthly = pd.DataFrame(q4.get("nilaiBulanan", []))
    if not monthly.empty:
        monthly = monthly[monthly["branchName"].isin(names)]
        months = sorted(monthly["month"].unique())
        labels = [charts.month_label(m) for m in months]
        monthly["Bulan"] = monthly["month"].map(charts.month_label)

        with components.card("ing-month"):
            components.card_title(
                "Perbandingan stok masuk dan pemakaian per bulan",
                "Stok masuk berwarna abu-abu, sedangkan pemakaian berwarna sesuai cabang.",
            )
            columns = st.columns(len(names), gap="large")
            for index, (column, name) in enumerate(zip(columns, names)):
                part = monthly[monthly["branchName"] == name]
                long = part.melt(
                    id_vars="Bulan",
                    value_vars=["stockInValueIdr", "usageValueIdr"],
                    var_name="Seri",
                    value_name="Rupiah",
                )
                long["Seri"] = long["Seri"].map(
                    {"stockInValueIdr": "Stok masuk", "usageValueIdr": "Pemakaian (BOM)"}
                )
                long["Juta"] = long["Rupiah"] / 1_000_000
                with column:
                    st.markdown(f'<p class="hb-head">{name}</p>', unsafe_allow_html=True)
                    charts.grouped_bars(
                        long, x="Bulan", series="Seri", value="Juta",
                        order_x=labels, order_series=["Stok masuk", "Pemakaian (BOM)"],
                        colors=[charts.NEUTRAL_LIGHT, components.branch_color(name, index)],
                        x_title="Bulan", y_title="Nilai (juta Rp)", height=260,
                        tooltip_value=lambda v: f"{formatting.num(v, 2)} juta", label_fn=charts.juta_label,
                    )

        with components.card("ing-reject"):
            components.card_title(
                "Nilai reject per bulan",
                "Nilai reject jauh lebih kecil daripada nilai pemakaian, sehingga ditampilkan pada grafik tersendiri.",
            )
            long = monthly.rename(columns={"branchName": "Cabang"})[["Bulan", "Cabang", "rejectValueIdr"]].copy()
            long["Ribu"] = long["rejectValueIdr"] / 1000
            charts.grouped_bars(
                long, x="Bulan", series="Cabang", value="Ribu",
                order_x=labels, order_series=names,
                colors=[components.branch_color(b, i) for i, b in enumerate(names)],
                x_title="Bulan", y_title="Nilai reject (ribu Rp)", height=260,
                tooltip_value=lambda v: f"Rp{formatting.num(v, 0)} ribu", label_fn=lambda v: f"{formatting.num(v, 0)} rb",
            )
            charts.note("Nilai reject hanya mencakup bahan yang memiliki HPP, sehingga merupakan batas bawah.")

    render_built(stock_insights.ingredient, view, key="ingredient-insights")