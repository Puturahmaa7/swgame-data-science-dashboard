from __future__ import annotations
import pandas as pd
from src.components.ui.common import normalize
from src.data.analysis_config import BRANCHES
from src.insights import core
from src.insights.core import (
    THRESHOLDS,
    Insights,
    escape_markdown,
    format_currency,
    format_number,
    format_percentage,
    join_with_and,
)


def _items(view):
    def build():
        frame = core.get_detail_dataframe(
            view,
            "saleItems",
            ("branchName", "name", "qty", "lineTotal"),
        )

        if frame is None:
            return None

        frame["qty"] = pd.to_numeric(
            frame["qty"],
            errors="coerce",
        ).fillna(0)

        frame["lineTotal"] = pd.to_numeric(
            frame["lineTotal"],
            errors="coerce",
        ).fillna(0)

        return frame

    return core.cached_result(view, "menu_items", build)


def _food_cost(view):
    """Menghitung biaya bahan berdasarkan resep per cabang dan menu."""

    def build():
        usage = core.get_detail_dataframe(
            view,
            "usage",
            ("branchName", "menuName", "usageValueIdr"),
        )

        if usage is None:
            return None

        usage["usageValueIdr"] = pd.to_numeric(
            usage["usageValueIdr"],
            errors="coerce",
        )

        return (
            usage.groupby(
                ["branchName", "menuName"]
            )["usageValueIdr"]
            .sum(min_count=1)
            .rename("cost")
            .reset_index()
            .rename(columns={"menuName": "name"})
        )

    return core.cached_result(view, "menu_cost", build)


def _by_menu(items, branches):
    part = items[
        items["branchName"].isin(branches)
    ]

    return (
        part.groupby("name")
        .agg(
            rev=("lineTotal", "sum"),
            qty=("qty", "sum"),
        )
        .reset_index()
        .sort_values("rev", ascending=False)
        .reset_index(drop=True)
    )


def _concentration(ins, view, menus):
    total = float(menus["rev"].sum())

    if total <= 0:
        return

    top = menus.head(5)

    share1 = float(top["rev"].iloc[0]) / total * 100
    share5 = float(top["rev"].sum()) / total * 100

    concentrated = (
        share1 >= THRESHOLDS["top1_concentrated"]
        or share5 >= THRESHOLDS["top5_concentrated"]
    )

    ins.add(
        "watch" if concentrated else "info",
        f"Menu **{escape_markdown(top['name'].iloc[0])}** menghasilkan pendapatan "
        f"terbesar, yaitu {format_currency(top['rev'].iloc[0])} atau {format_percentage(share1)} "
        f"dari total pendapatan menu. Jika digabungkan, lima menu "
        f"dengan pendapatan tertinggi menyumbang {format_percentage(share5)} "
        f"dari total pendapatan {format_number(len(menus))} menu yang terjual."
        + (
            " Pendapatan menu cukup terkonsentrasi pada beberapa menu tersebut."
            if concentrated else ""
        ),
        "headline",
    )

    ins.note(
        f"Pendapatan dianggap terkonsentrasi pada sedikit menu jika "
        f"satu menu teratas menyumbang minimal "
        f"{format_percentage(THRESHOLDS['top1_concentrated'], 0)} atau lima menu teratas "
        f"menyumbang minimal {format_percentage(THRESHOLDS['top5_concentrated'], 0)}."
    )

    if concentrated:
        top3 = top.head(3)

        ins.act(
            "week",
            f"Pastikan bahan untuk {join_with_and(escape_markdown(n) for n in top3['name'])} "
            f"selalu tersedia. Ketiga menu tersebut menghasilkan "
            f"{format_percentage(float(top3['rev'].sum()) / total * 100)} "
            "dari total pendapatan menu. Periksa kebutuhan bahannya "
            "di halaman Perencanaan Stok.",
            "headline",
            "Perencanaan Stok",
        )


def _volume_vs_revenue(ins, menus):
    if len(menus) < 15:
        return

    m = menus.copy()

    m["rev_rank"] = (
        m["rev"]
        .rank(ascending=False, method="first")
        .astype(int)
    )

    m["qty_rank"] = (
        m["qty"]
        .rank(ascending=False, method="first")
        .astype(int)
    )

    cand = m[
        (m["qty_rank"] <= 10)
        & (m["rev_rank"] - m["qty_rank"] >= 5)
    ].sort_values("qty_rank")

    if cand.empty:
        return

    r = cand.iloc[0]

    avg_all = float(
        m["rev"].sum() / m["qty"].sum()
    ) if m["qty"].sum() > 0 else 0

    if r["qty"] <= 0:
        return

    ins.add(
        "info",
        f"Menu **{escape_markdown(r['name'])}** termasuk 10 menu dengan jumlah "
        f"penjualan tertinggi, yaitu {format_number(r['qty'])} porsi "
        f"(peringkat ke-{int(r['qty_rank'])}). Namun, pendapatannya "
        f"berada di peringkat ke-{int(r['rev_rank'])}. "
        f"Rata-rata pendapatannya hanya {format_currency(r['rev'] / r['qty'])} "
        f"per porsi, lebih rendah dibandingkan rata-rata seluruh "
        f"menu sebesar {format_currency(avg_all)}.",
        "volume_vs_revenue",
    )

    ins.act(
        "month",
        f"Pertimbangkan menawarkan {escape_markdown(r['name'])} sebagai paket "
        "bersama menu lain, misalnya makanan dan minuman. "
        "Tujuannya meningkatkan nilai pembelian pelanggan, "
        "bukan sekadar menambah jumlah porsi yang terjual.",
        "volume_vs_revenue",
        "Performa Menu",
    )


def _food_cost_finding(ins, view, items, menus):
    cost = _food_cost(view)

    if cost is None:
        return

    rows = (
        items[
            items["branchName"].isin(view.shown)
        ]
        .groupby(["branchName", "name"])["lineTotal"]
        .sum()
        .reset_index()
    )

    rows = rows.merge(
        cost,
        on=["branchName", "name"],
        how="left",
    )

    agg = (
        rows.groupby("name")
        .agg(
            rev=("lineTotal", "sum"),
            cost=("cost", "sum"),
        )
        .reset_index()
    )

    total = float(agg["rev"].sum())

    agg = agg[
        (agg["rev"] > 0)
        & (agg["cost"] > 0)
    ].copy()

    if agg.empty or total <= 0:
        return

    agg["ratio"] = (
        agg["cost"] / agg["rev"] * 100
    )

    high = agg[
        (agg["ratio"] >= THRESHOLDS["food_cost_high"])
        & (
            agg["rev"] / total * 100
            >= THRESHOLDS["food_cost_min_share"]
        )
    ]

    high = (
        high.sort_values("rev", ascending=False)
        .head(3)
    )

    if high.empty:
        return

    names = join_with_and(
        f"{escape_markdown(r['name'])} ({format_percentage(r['ratio'], 0)})"
        for _, r in high.iterrows()
    )

    first = high.iloc[0]

    ins.add(
        "watch",
        f"Biaya bahan untuk menu {names} mencapai atau melebihi "
        f"{format_percentage(THRESHOLDS['food_cost_high'], 0)} dari pendapatan penjualannya. "
        "Perhitungan ini belum mencakup bahan yang belum memiliki "
        "data HPP, sehingga biaya bahan sebenarnya bisa lebih tinggi.",
        "food_cost",
    )

    ins.act(
        "week",
        f"Tinjau harga jual dan takaran resep {escape_markdown(first['name'])}. "
        f"Berdasarkan perhitungan saat ini, jika harga jual dinaikkan "
        f"10% dan biaya bahan serta jumlah penjualan tetap, "
        f"proporsi biaya bahan terhadap pendapatan akan turun "
        f"menjadi sekitar {format_percentage(first['ratio'] / 1.1, 0)}.",
        "food_cost",
        "Performa Menu",
    )

    ins.note(
        "Biaya bahan dihitung berdasarkan penggunaan bahan dalam resep "
        "(BOM) dikalikan dengan HPP bahan. Hasilnya dibandingkan "
        "dengan pendapatan menu. Menu dianalisis jika kontribusinya "
        f"minimal {format_percentage(THRESHOLDS['food_cost_min_share'], 0)} dari total pendapatan."
    )


def _slow(ins, view, menus):
    days = core.get_analysis_days(view)
    total = float(menus["rev"].sum())

    if days <= 0 or total <= 0:
        return

    slow = (
        menus[
            menus["qty"] / days < THRESHOLDS["slow_menu_per_day"]
        ]
        .sort_values("qty")
    )

    if len(slow) < 3:
        return

    k = len(slow)

    ins.add(
        "watch" if k >= 5 else "info",
        f"Ada {format_number(k)} menu yang rata-rata terjual kurang dari "
        "satu porsi setiap empat hari selama periode analisis. "
        f"Total pendapatannya sebesar {format_currency(slow['rev'].sum())}, "
        f"atau {core.format_small_percentage(float(slow['rev'].sum()) / total * 100)} "
        f"dari total pendapatan menu. Tiga menu dengan jumlah "
        f"penjualan terendah adalah "
        f"{join_with_and(escape_markdown(n) for n in slow['name'].head(3))}.",
        "slow",
    )

    ins.act(
        "month",
        "Evaluasi menu dengan penjualan rendah. Pertimbangkan "
        "memberikan promo, memperbaiki penempatannya pada daftar "
        "menu kasir, atau menonaktifkannya jika sudah tidak "
        "ditawarkan. Periksa juga apakah bahannya masih digunakan "
        "oleh menu lain agar tidak menimbulkan stok bahan yang menganggur.",
        "slow",
        "Performa Menu",
    )


def _inactive(ins, view, items):
    inactive = normalize(
        view.q(2).get("menuAktifTanpaTransaksi") or []
    )

    mine = [
        r for r in inactive
        if r.get("branchName") in view.shown
    ]

    if not mine:
        ins.add(
            "good",
            "Semua menu yang berstatus aktif memiliki setidaknya "
            "satu transaksi penjualan selama periode analisis.",
            "inactive",
        )
        return

    menu_detail = core.get_detail_dataframe(
        view,
        "menu",
        ("branchName", "isActive"),
    )

    unique_names = {
        str(r.get("name", "")).strip()
        for r in mine
        if r.get("name")
    }

    unique_count = len(unique_names)
    combination_count = len(mine)

    counts = {}

    for r in mine:
        branch = r["branchName"]
        counts[branch] = counts.get(branch, 0) + 1

    parts = []
    share_max = 0.0

    for branch, count in counts.items():
        active = 0

        if menu_detail is not None:
            active = int(
                menu_detail[
                    (menu_detail["branchName"] == branch)
                    & (menu_detail["isActive"] == True)
                ].shape[0]
            )

        if active > 0:
            share_max = max(
                share_max,
                count / active * 100,
            )

            parts.append(
                f"{branch}: {format_number(count)} dari "
                f"{format_number(active)} menu aktif"
            )
        else:
            parts.append(
                f"{branch}: {format_number(count)} menu"
            )

    elsewhere = []

    if items is not None:
        revenue = (
            items.groupby(
                ["branchName", "name"]
            )["lineTotal"]
            .sum()
        )

        for r in mine:
            name = r.get("name")
            home = r.get("branchName")

            if not name or not home:
                continue

            for other in BRANCHES:
                if other == home:
                    continue

                value = float(
                    revenue.get((other, name), 0)
                )

                if value > 0:
                    elsewhere.append(
                        (value, name, home, other)
                    )

    elsewhere.sort(reverse=True)

    text = (
        f"Ada {format_number(unique_count)} menu unik yang masih berstatus "
        f"aktif di sistem, tetapi tidak memiliki transaksi "
        f"penjualan pada cabang terkait selama periode analisis. "
        f"Temuan tersebut mencakup {format_number(combination_count)} "
        f"kombinasi menu dan cabang "
        f"({'; '.join(parts)})."
    )

    if elsewhere:
        value, name, _, other = elsewhere[0]

        text += (
            f" Beberapa menu tersebut sebenarnya terjual di "
            f"cabang lain. Contohnya, {escape_markdown(name)} menghasilkan "
            f"pendapatan {format_currency(value)} di {other}."
        )

    ins.add(
        "watch" if (
            unique_count >= THRESHOLDS["inactive_count_watch"]
            or share_max >= THRESHOLDS["inactive_share_watch"]
        ) else "info",
        text,
        "inactive",
    )

    if elsewhere:
        _, _, home, other = elsewhere[0]

        relevant_names = list(dict.fromkeys(
            name
            for _, name, branch, _ in elsewhere
            if branch == home
        ))[:3]

        same = join_with_and(
            escape_markdown(name)
            for name in relevant_names
        )

        ins.act(
            "week",
            f"Periksa ketersediaan dan pengaturan menu {same} "
            f"di kasir {home}. Pastikan menu muncul pada daftar "
            "kasir, harga jual sudah diisi, dan bahan tersedia. "
            f"Menu tersebut memiliki riwayat penjualan di cabang {other}.",
            "inactive",
            "Performa Menu",
        )

    else:
        ins.act(
            "week",
            "Konfirmasikan kepada staf apakah menu tersebut masih "
            "dijual. Jika sudah tidak ditawarkan, ubah statusnya "
            "menjadi nonaktif agar daftar menu kasir sesuai dengan "
            "kondisi operasional.",
            "inactive",
            "Performa Menu",
        )

    ins.note(
        f"Menu aktif tanpa penjualan perlu dipantau jika jumlahnya "
        f"{THRESHOLDS['inactive_count_watch']} atau lebih, atau mencapai "
        f"{format_percentage(THRESHOLDS['inactive_share_watch'], 0)} dari total menu aktif cabang."
    )


def _branch_mix(ins, items):
    tops = {}

    for branch in BRANCHES:
        part = items[
            items["branchName"] == branch
        ]

        if not part.empty:
            tops[branch] = list(
                part.groupby("name")["lineTotal"]
                .sum()
                .sort_values(ascending=False)
                .head(5)
                .index
            )

    if len(tops) < 2:
        return

    a, b = list(tops)

    same = len(
        set(tops[a]) & set(tops[b])
    )

    if same <= 2:
        ins.add(
            "info",
            f"Dari lima menu dengan pendapatan tertinggi di setiap "
            f"cabang, hanya {same} menu yang sama. Menu dengan "
            f"pendapatan tertinggi di {a} adalah "
            f"{join_with_and(escape_markdown(n) for n in tops[a][:3])}, sedangkan "
            f"di {b} adalah {join_with_and(escape_markdown(n) for n in tops[b][:3])}.",
            "branch_mix",
        )

        ins.act(
            "month",
            "Sesuaikan perencanaan stok dan promosi dengan menu "
            "yang paling banyak menghasilkan pendapatan di "
            "masing-masing cabang. Hindari menggunakan prioritas "
            "stok yang sama jika pola penjualannya berbeda.",
            "branch_mix",
            "Performa Menu",
        )

    elif same >= 4:
        ins.add(
            "info",
            f"{same} dari lima menu dengan pendapatan tertinggi "
            "sama di kedua cabang. Hal ini menunjukkan bahwa "
            "menu andalan kedua cabang relatif serupa, sehingga "
            "kebutuhan stok menu tersebut dapat menjadi acuan "
            "perencanaan di kedua cabang.",
            "branch_mix",
        )


def build(view, heavy=True) -> Insights:
    ins = Insights(
        scope=core.build_scope_caption(
            view,
            period_filtered=False,
        )
    )

    items = _items(view)

    if items is None:
        return _from_saved(view, ins)

    menus = _by_menu(
        items,
        view.shown,
    )

    if menus.empty:
        ins.add(
            "info",
            "Belum ada transaksi penjualan menu pada cabang "
            "yang dipilih selama periode analisis.",
            "headline",
        )
        return ins

    _concentration(ins, view, menus)
    _volume_vs_revenue(ins, menus)

    if heavy:
        _food_cost_finding(
            ins,
            view,
            items,
            menus,
        )

        _slow(ins, view, menus)

    _inactive(ins, view, items)

    if view.gabungan:
        _branch_mix(ins, items)

    return ins


def _from_saved(view, ins):
    q = view.q(2)

    if view.gabungan:
        rows = q.get("top10RevenueGabungan")
    else:
        rows = sorted(
            (
                r for r in normalize(
                    q.get("top5RevenuePerCabang") or []
                )
                if r.get("branchName") == view.branch
            ),
            key=lambda r: -core.to_number(r.get("revenue")),
        )

    if rows:
        first = rows[0]
        share = first.get("revenueContributionPct")

        ins.add(
            "info",
            f"Menu **{escape_markdown(first.get('name'))}** memiliki pendapatan "
            f"tertinggi di {core.scope_description(view)}, yaitu "
            f"{format_currency(first.get('revenue'))}"
            + (
                f" atau {format_percentage(share)} dari total pendapatan menu."
                if share is not None else "."
            ),
            "headline",
        )

    inactive = [
        r for r in normalize(
            q.get("menuAktifTanpaTransaksi") or []
        )
        if r.get("branchName") in view.shown
    ]

    if inactive:
        unique_count = len({
            str(r.get("name", "")).strip()
            for r in inactive
            if r.get("name")
        })

        ins.add(
            "info",
            f"Ada {format_number(unique_count)} menu unik berstatus aktif "
            f"yang tidak memiliki transaksi penjualan pada cabang "
            f"terkait ({format_number(len(inactive))} kombinasi menu dan cabang).",
            "inactive",
        )

    ins.note(
        "Snapshot ini tidak menyimpan rincian transaksi setiap menu. "
        "Karena itu, beberapa insight belum dapat dihitung. "
        "Klik Perbarui Data untuk menghasilkan analisis dengan "
        "data rinci terbaru."
    )

    return ins