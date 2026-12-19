import pandas as pd
import streamlit as st
from src.components.ui import charts
from src.components.ui import components
from src.components.ui.common import to_number, present, rows_for, total
from src.components.ui.page_renderer import table
from src.data import formatting
from src.insights import opname as opname_insights
from src.components.ui.insight_box import render_built

DESCRIPTION = "Perbandingan stok sistem dan stok fisik berdasarkan hasil stock opname."

RED = charts.STATUS_COLORS["bad"]
PURPLE = "#5b4bd6"
PURPLE_LIGHT = "#b4a9f0"
GRAY = "#d5d9e0"
ZERO_NEGATIVE = "stok_sistem_nol_atau_negatif"


def render(view):
    components.page_intro(DESCRIPTION, view, period_filtered=False)

    if view is None:
        st.info("Belum ada hasil analisis. Gunakan Perbarui data untuk menjalankan analisis pertama.")
        return

    q5 = view.q(5)
    summary = q5["ringkasan"]
    names = present(view, summary)

    categories = rows_for(q5.get("nilaiSelisihPerKategori", []), names)
    short_value = sum(to_number(r.get("kurang")) for r in categories)
    surplus_value = sum(to_number(r.get("lebih")) for r in categories)

    items = total(summary, names, "itemCount")
    diff_items = total(summary, names, "diffItemCount")
    unique = total(summary, names, "uniqueIngredientCount")
    branch_total = total(summary, names, "branchIngredientCount")

    components.kpi_grid(
        [
            (
                "Item berselisih",
                formatting.pct(diff_items / items * 100, 1) if items else formatting.DASH,
                f"{formatting.num(diff_items)} dari {formatting.num(items)} item opname",
            ),
            (
                "Selisih kurang",
                formatting.rupiah_ringkas(short_value),
                f"{formatting.num(total(summary, names, 'shortageItemCount'))} item (dinilai dengan HPP)",
            ),
            (
                "Selisih lebih",
                formatting.rupiah_ringkas(surplus_value),
                f"{formatting.num(total(summary, names, 'surplusItemCount'))} item (dinilai dengan HPP)",
            ),
            (
                "Cakupan bahan diopname",
                formatting.pct(unique / branch_total * 100, 1) if branch_total else formatting.DASH,
                f"{formatting.num(unique)} dari {formatting.num(branch_total)} bahan milik cabang",
            ),
        ]
    )

    with components.card("opname-share"):
        components.card_title(
            "Perbandingan hasil stock opname dengan stok sistem",
            "Persentase item yang kurang, lebih, dan sesuai, sehingga cabang dapat dibandingkan walau jumlah itemnya berbeda.",
        )
        rows = []
        for name in names:
            s = summary[name]
            count = to_number(s.get("itemCount"))
            short, over = to_number(s.get("shortageItemCount")), to_number(s.get("surplusItemCount"))
            rows.append(
                (
                    f"{name} ({formatting.num(count)} item)",
                    [
                        ("Stok kurang", short, RED, "#ffffff"),
                        ("Stok lebih", over, PURPLE, "#ffffff"),
                        ("Sesuai", max(count - short - over, 0), GRAY, charts.INK),
                    ],
                )
            )
        charts.stacked_rows(
            rows,
            x_title="persentase item opname (%) dan jumlah item",
            y_title="cabang dan jumlah item yang diopname",
        )
        charts.legend([("Stok kurang", RED), ("Stok lebih", PURPLE), ("Sesuai", GRAY)])
        medians = q5.get("medianPersenKetidaksesuaianStokPositif", {}) or {}
        shown = [f"{b} {formatting.pct(medians[b], 1)}" for b in names if b in medians]
        if shown:
            charts.note("Median ketidaksesuaian pada item dengan stok sistem positif: " + "; ".join(shown) + ".")

    with components.card("opname-value"):
        components.card_title(
            "Nilai selisih stok hasil opname",
            "Selisih kurang ke kiri, selisih lebih ke kanan. Selisih lebih pada stok sistem nol atau negatif diberi warna "
            "lebih terang karena lebih mencerminkan celah pencatatan.",
        )
        diverging, table_rows = [], []
        for name in names:
            mine = [r for r in categories if r.get("branchName") == name]
            short = sum(to_number(r.get("kurang")) for r in mine)
            normal = sum(to_number(r.get("lebih")) for r in mine if r.get("systemStockCategory") != ZERO_NEGATIVE)
            zero = sum(to_number(r.get("lebih")) for r in mine if r.get("systemStockCategory") == ZERO_NEGATIVE)
            diverging.append(
                (
                    name,
                    short,
                    [
                        (normal, PURPLE, f"Stok lebih (saldo normal): {formatting.rupiah(normal)}"),
                        (zero, PURPLE_LIGHT, f"Stok lebih (saldo sistem ≤ 0): {formatting.rupiah(zero)}"),
                    ],
                )
            )
            table_rows.append(
                [name, formatting.rupiah(-short), formatting.rupiah(normal), formatting.rupiah(zero), formatting.rupiah(normal + zero - short)]
            )
        charts.diverging_rows(
            diverging,
            x_title="nilai selisih stok (Rp); selisih kurang ke kiri dan selisih lebih ke kanan",
            y_title="cabang",
        )
        charts.legend(
            [("Stok kurang", RED), ("Stok lebih (saldo normal)", PURPLE), ("Stok lebih (saldo sistem ≤ 0)", PURPLE_LIGHT)]
        )
        components.html_table(
            ["Cabang", "Stok kurang", "Lebih (saldo normal)", "Lebih (saldo sistem ≤ 0)", "Netto"],
            table_rows,
            strong_last=True,
        )

    monthly = pd.DataFrame(rows_for(q5.get("selisihPerBulan", []), names))
    if not monthly.empty:
        months = sorted(monthly["month"].unique())
        labels = [charts.month_label(m) for m in months]
        monthly["Bulan"] = monthly["month"].map(charts.month_label)

        with components.card("opname-month"):
            components.card_title(
                "Nilai selisih per bulan opname",
                "Titik hitam menunjukkan netto, yaitu selisih lebih dikurangi selisih kurang. Netto positif perlu diperiksa pencatatannya.",
            )
            columns = st.columns(len(names), gap="large")
            for column, name in zip(columns, names):
                part = monthly[monthly["branchName"] == name]
                with column:
                    st.markdown(f'<p class="hb-head">{name}</p>', unsafe_allow_html=True)
                    charts.month_diverging(part, labels)

    biggest = rows_for(q5.get("itemSelisihTerbesar10", []), names)
    with components.card("opname-items"):
        components.card_title(
            "Item dengan nilai selisih terbesar",
            "Sepuluh item dengan nilai selisih terbesar sebagai prioritas pemeriksaan takaran dan pencatatan stok.",
        )
        if biggest:
            frame = pd.DataFrame(biggest)
            frame["systemStockCategory"] = frame["systemStockCategory"].map(
                lambda c: "Stok sistem nol atau negatif" if c == ZERO_NEGATIVE else "Stok sistem positif"
            )
            table(frame)
        else:
            st.info("Tidak ada item berselisih.")
        without_hpp = q5.get("itemBerselisihTanpaHpp")
        if without_hpp:
            charts.note(
                f"Terdapat {formatting.num(without_hpp)} item berselisih yang tidak memiliki HPP, sehingga nilai rupiahnya merupakan batas bawah. "
                "Selisih tidak dapat dikaitkan dengan staf tertentu karena stok sistem dihitung dari catatan stok (ledger) berbasis BOM."
            )

    render_built(opname_insights.build, view, key="opname-insights")