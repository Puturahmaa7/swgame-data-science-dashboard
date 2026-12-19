import streamlit as st
from src.components.ui import charts
from src.components.ui import components
from src.components.ui.common import to_number, normalize
from src.data import formatting
from src.insights import menu as menu_insights
from src.components.ui.insight_box import render_built

DESCRIPTION = (
    "Menu dengan kontribusi pendapatan dan jumlah porsi tertinggi, "
    "serta menu aktif tanpa transaksi."
)


def _menu_name(value):
    return str(value or "").strip()


def _unique_menu_count(rows):
    return len({
        _menu_name(r.get("name"))
        for r in rows
        if _menu_name(r.get("name"))
    })


def _pair(rows):
    left, right = st.columns(2, gap="large")

    top_rev = max([to_number(r.get("revenue")) for r in rows] + [1])
    top_por = max([to_number(r.get("portionsSold")) for r in rows] + [1])

    with left:
        charts.hbars(
            [
                {
                    "label": r.get("name", formatting.DASH),
                    "value": to_number(r.get("revenue")),
                    "text": (
                        f"{formatting.rupiah_ringkas(r.get('revenue'))} "
                        f"({to_number(r.get('revenueContributionPct')):.2f}%)"
                        if to_number(r.get("revenueContributionPct")) < 1
                        else (
                            f"{formatting.rupiah_ringkas(r.get('revenue'))} "
                            f"({to_number(r.get('revenueContributionPct')):.1f}%)"
                        )
                    ),
                    "color": charts.NEUTRAL_DARK,
                }
                for r in rows
            ],
            max_value=top_rev,
            heading="Pendapatan dan kontribusi",
            y_title="Menu",
            x_title="Pendapatan (Rp) dan kontribusi terhadap total (%)",
            empty_text="Belum ada data pendapatan menu.",
        )

    with right:
        charts.hbars(
            [
                {
                    "label": r.get("name", formatting.DASH),
                    "value": to_number(r.get("portionsSold")),
                    "text": formatting.num(r.get("portionsSold")),
                    "color": charts.NEUTRAL_LIGHT,
                }
                for r in rows
            ],
            max_value=top_por,
            heading="Porsi terjual",
            y_title="Menu",
            x_title="Jumlah porsi terjual (porsi)",
            empty_text="Belum ada data porsi terjual.",
        )


def _branch_top5(rows, names):
    top = max([to_number(r.get("revenue")) for r in rows] + [1])
    columns = st.columns(len(names), gap="large") if names else []

    for index, (column, name) in enumerate(zip(columns, names)):
        branch_rows = sorted(
            (
                r for r in rows
                if r.get("branchName") == name
            ),
            key=lambda r: -to_number(r.get("revenue")),
        )[:5]

        with column:
            charts.hbars(
                [
                    {
                        "label": r.get("name", formatting.DASH),
                        "value": to_number(r.get("revenue")),
                        "text": (
                            f"{formatting.rupiah_ringkas(r.get('revenue'))} "
                            f"· {formatting.num(r.get('portionsSold'))} porsi"
                        ),
                        "color": components.branch_color(name, index),
                    }
                    for r in branch_rows
                ],
                max_value=top,
                heading=name,
                empty_text="Belum ada penjualan.",
                y_title="Menu",
                x_title="Pendapatan (Rp)",
            )


def _inactive(inactive, names):

    by_branch = {
        name: {
            _menu_name(r.get("name"))
            for r in inactive
            if (
                r.get("branchName") == name
                and _menu_name(r.get("name"))
            )
        }
        for name in names
    }

    menu_names = sorted(
        {
            label
            for labels in by_branch.values()
            for label in labels
        },
        key=lambda label: (
            -sum(label in labels for labels in by_branch.values()),
            label.lower(),
        ),
    )

    if not menu_names:
        st.success(
            "Semua menu aktif pernah terjual pada periode ini."
        )
        return

    charts.dot_matrix(
        menu_names,
        [
            (
                f"{name} ({len(by_branch[name])} menu)",
                components.branch_color(name, i),
                by_branch[name],
            )
            for i, name in enumerate(names)
        ],
    )

    charts.note(
        "Titik berwarna menandakan menu aktif yang tidak memiliki "
        "transaksi di cabang tersebut. Titik abu-abu menandakan menu "
        "itu memiliki transaksi atau tidak terdaftar sebagai menu "
        "aktif di cabang tersebut."
    )


def render(view):
    components.page_intro(
        DESCRIPTION,
        view,
        period_filtered=False,
    )

    if view is None:
        st.info(
            "Belum ada hasil analisis. Gunakan Perbarui data "
            "untuk menjalankan analisis pertama."
        )
        return

    q = view.q(2)

    top_rev = normalize(q.get("top10RevenueGabungan"))
    top_por = normalize(q.get("top10PortionGabungan"))
    bottom = normalize(q.get("bottom10RevenueGabungan"))
    per_branch = normalize(q.get("top5RevenuePerCabang"))
    inactive = normalize(q.get("menuAktifTanpaTransaksi"))

    names = list(view.shown)

    if view.gabungan:
        best = top_rev[0] if top_rev else {}
        best_por = top_por[0] if top_por else {}

        share5 = sum(
            to_number(r.get("revenueContributionPct"))
            for r in top_rev[:5]
        )

        inactive_unique = _unique_menu_count(inactive)
        inactive_combinations = len({
            (
                r.get("branchName"),
                _menu_name(r.get("name")),
            )
            for r in inactive
            if (
                r.get("branchName")
                and _menu_name(r.get("name"))
            )
        })

        kpis = [
            (
                "Menu pendapatan tertinggi",
                best.get("name", formatting.DASH),
                (
                    f"{formatting.rupiah_ringkas(best.get('revenue'))} "
                    f"({formatting.pct(best.get('revenueContributionPct'), 1)} "
                    "dari total pendapatan)"
                ),
                True,
            ),
            (
                "Kontribusi 5 menu teratas",
                formatting.pct(share5, 1),
                "Dari total pendapatan seluruh cabang",
                False,
            ),
            (
                "Menu terlaris (porsi)",
                best_por.get("name", formatting.DASH),
                f"{formatting.num(best_por.get('portionsSold'))} porsi terjual",
                True,
            ),
            (
                "Menu aktif tanpa transaksi",
                f"{inactive_unique} menu",
                f"{inactive_combinations} kombinasi menu dan cabang",
                False,
            ),
        ]

    else:
        mine = sorted(
            (
                r for r in per_branch
                if r.get("branchName") == view.branch
            ),
            key=lambda r: -to_number(r.get("revenue")),
        )

        best = mine[0] if mine else {}

        inactive_here = [
            r for r in inactive
            if r.get("branchName") == view.branch
        ]

        inactive_unique = _unique_menu_count(inactive_here)

        kpis = [
            (
                "Menu pendapatan tertinggi",
                best.get("name", formatting.DASH),
                (
                    formatting.rupiah_ringkas(best.get("revenue"))
                    if best else None
                ),
                True,
            ),
            (
                "Pendapatan 5 menu teratas",
                formatting.rupiah_ringkas(
                    sum(to_number(r.get("revenue")) for r in mine)
                ),
                f"Cabang {view.branch}",
                False,
            ),
            (
                "Porsi 5 menu teratas",
                formatting.num(
                    sum(to_number(r.get("portionsSold")) for r in mine)
                ),
                "Total porsi terjual",
                False,
            ),
            (
                "Menu aktif tanpa transaksi",
                f"{inactive_unique} menu",
                f"Cabang {view.branch}",
                False,
            ),
        ]

    components.kpi_grid(kpis)

    if view.gabungan:
        with components.card("menu-top"):
            components.card_title(
                "10 menu dengan pendapatan tertinggi",
                (
                    "Dua grafik berpasangan dengan urutan menu yang "
                    "sama. Menu dengan porsi tinggi tetapi pendapatan "
                    "relatif kecil dapat terlihat langsung."
                ),
            )
            _pair(top_rev)

        with components.card("menu-bottom"):
            components.card_title(
                "10 menu dengan pendapatan terendah",
                (
                    "Porsi yang kecil belum tentu berarti kurang "
                    "diminati. Periksa ketersediaan bahan dan periode "
                    "penjualan sebelum mengambil keputusan."
                ),
            )
            _pair(bottom)

    with components.card("menu-branch"):
        components.card_title(
            (
                "5 menu teratas per cabang"
                if view.gabungan
                else f"5 menu teratas cabang {view.branch}"
            ),
            (
                "Skala batang sama antar cabang."
                if view.gabungan
                else None
            ),
        )

        _branch_top5(per_branch, names)

    with components.card("menu-inactive"):
        components.card_title(
            "Menu aktif tanpa transaksi",
            (
                "Menu berstatus aktif yang tidak memiliki transaksi "
                "selama periode analisis. Periksa menu ini di sistem "
                "kasir."
            ),
        )

        _inactive(inactive, names)

    render_built(
        menu_insights.build,
        view,
        key="menu-insights",
    )