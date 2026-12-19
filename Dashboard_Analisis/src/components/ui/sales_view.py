import html
import pandas as pd
import streamlit as st
from src.components.ui import charts
from src.components.ui import components
from src.components.ui.page_renderer import render_section
from src.data import formatting
from src.insights import sales as sales_insights
from src.data.analysis_config import GABUNGAN
from src.components.ui.insight_box import render_built

DESCRIPTION = "Nilai transaksi, jumlah transaksi, dan kontribusi pendapatan."

SECTION_TITLES = {
    "perCabang": "Ringkasan penjualan per cabang",
    "revenuePerBulan": "Pendapatan per bulan",
    "revenuePerStatus": "Pendapatan berdasarkan status",
}


def _branch_rows(per_branch):
    if not isinstance(per_branch, dict) or not per_branch:
        return None

    if not all(isinstance(item, dict) for item in per_branch.values()):
        return None

    branches = {name: item for name, item in per_branch.items() if name != GABUNGAN}
    return branches, per_branch.get(GABUNGAN)


def _get(metrics, key):
    value = (metrics or {}).get(key)
    return value if isinstance(value, (int, float)) else None


def _delta(new, old):
    return formatting.delta_pct(old, new)


def _insight(leader, other, branches):
    a, b = branches[leader], branches[other]
    revenue_gap = (_get(a, "totalRevenue") or 0) - (_get(b, "totalRevenue") or 0)
    count_gap = _delta(_get(a, "transactionCount"), _get(b, "transactionCount"))
    basket_gap = _delta(
        _get(a, "avgRevenuePerTransaction"), _get(b, "avgRevenuePerTransaction")
    )

    text = (
        f"<strong>{html.escape(leader)}</strong> unggul "
        f"<strong>{formatting.rupiah(revenue_gap)}</strong> dari {html.escape(other)}."
    )

    parts = []
    if count_gap is not None:
        word = "lebih banyak" if count_gap >= 0 else "lebih sedikit"
        parts.append(f"jumlah transaksinya {formatting.num(abs(count_gap), 0)}% {word}")
    if basket_gap is not None:
        word = "lebih tinggi" if basket_gap >= 0 else "lebih rendah"
        parts.append(f"nilai per transaksinya {formatting.num(abs(basket_gap), 0)}% {word}")

    if parts:
        text += " Selisih ini terlihat dari " + ", sedangkan ".join(parts) + "."

    return text


def _summary_cards(view, branches, combined):
    if view.gabungan:
        metrics = combined
        if metrics is None and len(branches) == 1:
            metrics = next(iter(branches.values()))
        scope = "Seluruh cabang"
    else:
        metrics = branches.get(view.branch)
        share = _get(metrics, "revenueContributionPct")
        scope = (
            f"Cabang {view.branch}"
            + (f" ({formatting.pct(share, 1)} dari total pendapatan)" if share is not None else "")
        )

    if metrics is None:
        st.info("Tidak ada data transaksi pada filter yang dipilih.")
        return False

    per_day = _get(metrics, "avgDailyTransactions")
    components.kpi_grid(
        [
            ("Total pendapatan", formatting.rupiah(_get(metrics, "totalRevenue")), scope),
            (
                "Jumlah transaksi",
                formatting.num(_get(metrics, "transactionCount")),
                f"Rata-rata {formatting.num(per_day, 1)} transaksi per hari" if per_day is not None else None,
            ),
            (
                "Rata-rata per transaksi",
                formatting.rupiah(_get(metrics, "avgRevenuePerTransaction")),
                "Total pendapatan dibagi jumlah transaksi",
            ),
            (
                "Rata-rata per hari",
                formatting.rupiah(_get(metrics, "avgDailyRevenue")),
                f"Pendapatan harian rata-rata selama {view.days} hari",
            ),
        ]
    )
    return True


def _comparison(view, branches):
    names = [name for name in view.shown if name in branches]
    if len(names) < 2:
        return

    ordered = sorted(names, key=lambda n: _get(branches[n], "totalRevenue") or 0, reverse=True)
    leader, other = ordered[0], ordered[1]

    def block(title, key, text_fn, x_title):
        values = {n: _get(branches[n], key) or 0 for n in names}
        top = max(values.values()) or 1
        charts.hbars(
            [
                {
                    "label": n,
                    "value": values[n],
                    "text": text_fn(n, values[n]),
                    "color": components.branch_color(n, i),
                }
                for i, n in enumerate(names)
            ],
            max_value=top,
            heading=title,
            y_title="Cabang",
            x_title=x_title,
        )

    with components.card("comparison"):
        components.card_title(
            "Perbandingan cabang",
            "Panjang batang memakai skala yang sama, sehingga terlihat siapa yang lebih tinggi.",
        )
        block(
            "Total pendapatan",
            "totalRevenue",
            lambda n, v: f"{formatting.rupiah_ringkas(v)} ({formatting.pct(_get(branches[n], 'revenueContributionPct'), 1)})",
            "Total pendapatan (Rp) dan kontribusi terhadap total (%)",
        )
        block(
            "Jumlah transaksi",
            "transactionCount",
            lambda n, v: f"{formatting.num(v)} ({formatting.num(_get(branches[n], 'avgDailyTransactions'), 1)} per hari)",
            "Jumlah transaksi dan rata-rata transaksi per hari",
        )
        block(
            "Rata-rata nilai per transaksi",
            "avgRevenuePerTransaction",
            lambda n, v: formatting.rupiah(v),
            "Rata-rata nilai per transaksi (Rp)",
        )
        st.markdown(
            f'<p class="sw-insight">{_insight(leader, other, branches)}</p>',
            unsafe_allow_html=True,
        )


def _monthly_chart(per_month, view):
    rows = _branch_rows(per_month)

    if rows is None:
        render_section(
            SECTION_TITLES["revenuePerBulan"],
            per_month,
            view.branch,
        )
        return

    data, combined = rows

    if not data and combined:
        data = {GABUNGAN: combined}

    names = [
        name
        for name in view.shown
        if name in data
    ] or list(data)

    if not names:
        return

    months = sorted({
        month
        for name in names
        for month in data[name]
    })

    if not months:
        return

    labels = [charts.month_label(month) for month in months]

    records = []
    series_names = []
    colors = []

    for index, name in enumerate(names):
        first_value = data[name].get(months[0])
        last_value = data[name].get(months[-1])

        overall_change = (
            formatting.delta_pct(first_value, last_value)
            if (
                first_value is not None
                and last_value is not None
                and len(months) > 1
            )
            else None
        )

        series = (
            f"{name} ({formatting.signed_pct(overall_change, 1)})"
            if overall_change is not None
            else name
        )

        series_names.append(series)
        colors.append(components.branch_color(name, index))

        previous_value = None
        previous_label = None

        for month, label in zip(months, labels):
            raw_value = data[name].get(month)

            value = (
                float(raw_value)
                if raw_value is not None
                else 0.0
            )

            monthly_change = (
                formatting.delta_pct(previous_value, value)
                if previous_value is not None
                else None
            )

            records.append({
                "Bulan": label,
                "Seri": series,
                "Cabang": name,
                "Juta": value / 1_000_000,
                "Perubahan": (
                    formatting.signed_pct(monthly_change, 1)
                    if monthly_change is not None
                    else "—"
                ),
                "Dibandingkan": (
                    previous_label
                    if previous_label is not None
                    else "Tidak tersedia"
                ),
            })

            previous_value = value
            previous_label = label

    with components.card("monthly"):
        components.card_title(
            "Pendapatan per bulan",
            "Legenda menunjukkan pertumbuhan dari bulan pertama ke bulan terakhir. "
            "Hover pada titik untuk melihat perubahan dibandingkan bulan sebelumnya.",
        )

        charts.lines(
            pd.DataFrame(records),
            x="Bulan",
            series="Seri",
            value="Juta",
            order_x=labels,
            order_series=series_names,
            colors=colors,
            x_title="Bulan",
            y_title="Pendapatan (juta Rp)",
            label_fn=charts.juta_label,
            height=320,
            tooltip=[
                {
                    "field": "Perubahan",
                    "type": "nominal",
                    "title": "Perubahan dari bulan sebelumnya",
                },
                {
                    "field": "Dibandingkan",
                    "type": "nominal",
                    "title": "Dibandingkan dengan",
                },
            ],
        )


def _status_table(per_status, view):
    rows = _branch_rows(per_status)
    if rows is None:
        render_section(SECTION_TITLES["revenuePerStatus"], per_status, view.branch)
        return

    data, combined = rows
    if not data and combined:
        data = {GABUNGAN: combined}
    if not data:
        return

    frame = pd.DataFrame(data).fillna(0)
    names = [n for n in view.shown if n in frame.columns] or list(frame.columns)
    table_rows = []
    for status in frame.index:
        values = [float(frame.loc[status, name]) for name in names]
        table_rows.append(
            [str(status).replace("_", " ").title()] + [formatting.rupiah(v) for v in values] + [formatting.rupiah(sum(values))]
        )

    with components.card("status"):
        components.card_title(
            "Pendapatan berdasarkan status transaksi",
            "Total nilai transaksi (Rp) pada setiap status transaksi, dirinci per cabang.",
        )
        components.html_table(["Status", *names, "Total"], table_rows, strong_last=True)


def render(view):
    components.page_intro(DESCRIPTION, view)

    if view is None:
        st.info(
            "Belum ada hasil analisis. Periksa koneksi database, "
            "lalu gunakan Perbarui data untuk menjalankan analisis pertama."
        )
        return

    result = view.q(1)
    parsed = _branch_rows(result.get("perCabang"))

    if parsed is None:
        if not result.get("perCabang"):
            st.info("Tidak ada data transaksi pada filter yang dipilih.")
        for key, title in SECTION_TITLES.items():
            if key in result:
                render_section(title, result[key], view.branch)
        return

    branches, combined = parsed

    if not _summary_cards(view, branches, combined):
        return

    if view.gabungan:
        _comparison(view, branches)

    if "revenuePerBulan" in result:
        _monthly_chart(result["revenuePerBulan"], view)

    if "revenuePerStatus" in result:
        _status_table(result["revenuePerStatus"], view)

    render_built(sales_insights.build, view, key="sales-insights")