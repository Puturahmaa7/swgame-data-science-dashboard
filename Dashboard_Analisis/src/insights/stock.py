from __future__ import annotations
import pandas as pd
from src.components.ui.common import normalize, present, rows_for, total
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

STATUS_KEYS = ("aman", "belowSevenDayNeed", "belowMinimumStock", "zeroOrNegativeStock")


def status_counts(view, q4):
    counts = q4.get("jumlahBahanPerStatusStok", {}) or {}
    branch_names = present(view, counts)

    return {
        key: int(total(counts, branch_names, key))
        for key in STATUS_KEYS
    }, branch_names


def need(row):
    return (
        core.to_number(row.get("shortfallValueIdr"))
        + core.to_number(row.get("negativeShortfallValueIdr"))
    )


def menu_links(view):
    """Menghubungkan setiap bahan dengan menu yang menggunakannya berdasarkan data resep."""

    def build():
        usage = core.get_detail_dataframe(
            view,
            "usage",
            ("branchName", "menuName", "ingredientName", "usageQty"),
        )

        if usage is None:
            return None

        usage["usageQty"] = (
            pd.to_numeric(usage["usageQty"], errors="coerce")
            .fillna(0)
        )

        grouped = (
            usage.groupby(
                ["branchName", "ingredientName", "menuName"]
            )["usageQty"]
            .sum()
            .reset_index()
        )

        result = {}

        for (branch, ingredient), part in grouped.groupby(
            ["branchName", "ingredientName"]
        ):
            menu_usage = (
                part.set_index("menuName")["usageQty"]
                .sort_values(ascending=False)
            )

            total_usage = menu_usage.sum()

            if total_usage > 0:
                result[(branch, ingredient)] = [
                    (menu, float(value) / float(total_usage) * 100)
                    for menu, value in menu_usage.items()
                ]
            else:
                result[(branch, ingredient)] = []

        return result

    return core.cached_result(view, "menu_links", build)


def _top_menu_rank(view):
    """Menyimpan peringkat pendapatan lima menu teratas di setiap cabang."""

    ranks = {}
    rows = normalize(
        view.q(2).get("top5RevenuePerCabang") or []
    )

    for branch in {row.get("branchName") for row in rows}:
        branch_rows = sorted(
            (
                row for row in rows
                if row.get("branchName") == branch
            ),
            key=lambda row: -core.to_number(row.get("revenue")),
        )

        ranks[branch] = {
            row["name"]: index + 1
            for index, row in enumerate(branch_rows[:5])
        }

    return ranks


def _month_rates(rows, branch_names, start, end):
    """Menghitung rata-rata nilai pemakaian bahan per hari untuk setiap bulan."""

    days_per_month = {}

    for date in pd.date_range(start, end):
        month = date.strftime("%Y-%m")
        days_per_month[month] = days_per_month.get(month, 0) + 1

    monthly_usage = {}

    for row in rows:
        if row.get("branchName") in branch_names:
            month = row["month"]

            monthly_usage.setdefault(
                month,
                {"use": 0.0},
            )

            monthly_usage[month]["use"] += core.to_number(
                row.get("usageValueIdr")
            )

    return {
        month: values["use"] / days_per_month[month]
        for month, values in monthly_usage.items()
        if days_per_month.get(month, 0) >= THRESHOLDS["min_window_days"]
    }


def ingredient(view) -> Insights:
    ins = Insights(
        scope=core.build_scope_caption(view, period_filtered=False)
    )

    q4 = view.q(4)
    totals = q4["totalNilaiPerCabang"]
    branch_names = present(view, totals)

    usage = total(totals, branch_names, "usageValueIdr")
    stock_in = total(totals, branch_names, "stockInValueIdr")
    reject = total(totals, branch_names, "rejectValueIdr")

    if usage <= 0:
        ins.add(
            "info",
            "Belum ada nilai pemakaian bahan yang dapat dihitung. "
            "Perhitungan ini hanya mencakup bahan yang sudah memiliki HPP.",
            "headline",
        )
        return ins

    ratio = stock_in / usage

    per_branch = {
        branch: (
            core.to_number(totals[branch].get("stockInValueIdr"))
            / core.to_number(totals[branch].get("usageValueIdr"))
        )
        for branch in branch_names
        if core.to_number(totals[branch].get("usageValueIdr")) > 0
    }

    low = [
        branch
        for branch, value in per_branch.items()
        if value < THRESHOLDS["stockin_low"]
    ]

    high = [
        branch
        for branch, value in per_branch.items()
        if value > THRESHOLDS["stockin_very_high"]
    ]

    if low or high:
        level = "watch"
    elif ratio > THRESHOLDS["stockin_high"]:
        level = "info"
    else:
        level = "good"

    text = (
        f"Nilai stok masuk yang tercatat sebesar {format_currency(stock_in)}, "
        f"atau {format_percentage(ratio * 100, 0)} dari nilai pemakaian bahan "
        f"sebesar {format_currency(usage)} selama periode analisis."
    )

    if len(per_branch) > 1:
        text += (
            " Perbandingan setiap cabang: "
            + ", ".join(
                f"{branch} {format_percentage(value * 100, 0)}"
                for branch, value in per_branch.items()
            )
            + "."
        )

    if level == "good":
        text += (
            " Nilai stok masuk dan pemakaian bahan relatif seimbang."
        )

    elif low:
        text += (
            f" Di {join_with_and(low)}, nilai stok masuk lebih kecil daripada "
            "nilai bahan yang digunakan. Kondisi ini perlu diperiksa "
            "karena stok mungkin sedang menipis atau ada pembelian "
            "yang belum dicatat sebagai stok masuk."
        )

    elif high:
        text += (
            f" Di {join_with_and(high)}, nilai stok masuk jauh lebih besar "
            "daripada nilai pemakaian. Kondisi ini dapat menunjukkan "
            "penambahan persediaan atau perbedaan waktu pencatatan."
        )

    elif ratio > THRESHOLDS["stockin_high"]:
        text += (
            " Nilai stok masuk lebih besar daripada pemakaian bahan. "
            "Hal ini dapat terjadi karena persediaan sedang ditambah "
            "atau pembelian dilakukan untuk kebutuhan di luar "
            "pemakaian resep yang tercatat."
        )

    ins.add(level, text, "headline")

    for branch in low:
        ins.act(
            "week",
            f"Periksa pencatatan stok masuk di {branch}. "
            "Cocokkan nota pembelian selama satu bulan terakhir "
            "dengan data stok masuk di sistem. "
            "Pembelian yang belum dicatat dapat membuat saldo "
            "stok di sistem lebih kecil daripada stok fisik.",
            "headline",
            "Bahan Baku",
        )

    ins.note(
        f"Nilai stok masuk dianggap rendah jika kurang dari "
        f"{format_percentage(THRESHOLDS['stockin_low'] * 100, 0)} dari nilai pemakaian. "
        f"Nilainya dianggap tinggi jika melebihi "
        f"{format_percentage(THRESHOLDS['stockin_high'] * 100, 0)}. "
        "Perbandingan ini tidak menunjukkan perubahan saldo stok "
        "karena persediaan awal tidak ikut dihitung."
    )

    reject_rate = reject / usage * 100

    reject_rate_branch = {
        branch: (
            core.to_number(totals[branch].get("rejectValueIdr"))
            / core.to_number(totals[branch].get("usageValueIdr"))
            * 100
        )
        for branch in per_branch
    }

    level = (
        "risk"
        if reject_rate >= THRESHOLDS["reject_high"]
        else "watch"
        if reject_rate >= THRESHOLDS["reject_good"]
        else "good"
    )

    text = (
        f"Nilai bahan yang dicatat sebagai reject sebesar {format_currency(reject)}, "
        f"atau {format_percentage(reject_rate)} dari nilai pemakaian bahan."
    )

    worst = (
        max(reject_rate_branch, key=reject_rate_branch.get)
        if reject_rate_branch
        else None
    )

    if len(reject_rate_branch) > 1:
        text += (
            " Perbandingan setiap cabang: "
            + ", ".join(
                f"{branch} {format_percentage(value)}"
                for branch, value in reject_rate_branch.items()
            )
            + "."
        )

        highest_rate = max(reject_rate_branch.values())

        level = (
            "risk"
            if highest_rate >= THRESHOLDS["reject_high"]
            else "watch"
            if highest_rate >= THRESHOLDS["reject_good"]
            else "good"
        )

    reject_df = core.get_detail_dataframe(
        view,
        "reject",
        ("branchName", "ingredientName", "rejectValueIdr"),
    )

    if reject_df is not None and worst:
        reject_branch_df = reject_df[
            reject_df["branchName"] == worst
        ]

        top_reject = (
            reject_branch_df.groupby("ingredientName")["rejectValueIdr"]
            .sum()
            .sort_values(ascending=False)
        )

        if not top_reject.empty and top_reject.iloc[0] > 0:
            text += (
                f" Bahan dengan nilai reject terbesar di {worst} "
                f"adalah {escape_markdown(top_reject.index[0])} "
                f"sebesar {format_currency(top_reject.iloc[0])}."
            )

    ins.add(level, text, "reject")

    if level != "good" and worst:
        ins.act(
            "week",
            f"Periksa penyebab reject di {worst}. "
            "Selama dua minggu, catat alasan setiap bahan dibuang "
            "atau mengalami reject, seperti kedaluwarsa, tumpah, "
            "atau salah pengolahan. Prioritaskan bahan dengan "
            "nilai reject terbesar. Targetkan nilai reject "
            f"di bawah {format_percentage(THRESHOLDS['reject_good'], 0)} dari pemakaian.",
            "reject",
            "Bahan Baku",
        )

    ins.note(
        f"Nilai reject dianggap rendah jika di bawah "
        f"{format_percentage(THRESHOLDS['reject_good'], 0)} dari pemakaian. "
        f"Mulai perlu dipantau pada {format_percentage(THRESHOLDS['reject_good'], 0)} "
        f"dan perlu ditangani pada {format_percentage(THRESHOLDS['reject_high'], 0)}. "
        "Nilai yang ditampilkan merupakan batas bawah karena "
        "hanya bahan yang memiliki HPP yang dapat dihitung."
    )

    sales_saved = (
        view.result.get("pertanyaan1_performaPenjualan", {})
        .get("perCabang", {})
    )

    revenue = sum(
        core.to_number((sales_saved.get(branch) or {}).get("totalRevenue"))
        for branch in branch_names
    )

    if revenue > 0:
        food_cost = usage / revenue * 100

        ins.add(
            "watch"
            if food_cost >= THRESHOLDS["food_cost_overall_high"]
            else "info",
            f"Biaya bahan berdasarkan pemakaian resep mencapai "
            f"{format_percentage(food_cost)} dari pendapatan. "
            f"Nilai pemakaian bahan sebesar {format_currency(usage)} "
            f"dari total pendapatan {format_currency(revenue)}. "
            "Angka ini merupakan batas bawah karena bahan "
            "yang belum memiliki HPP tidak ikut dihitung.",
            "food_cost",
        )

        if food_cost >= THRESHOLDS["food_cost_overall_high"]:
            ins.act(
                "month",
                "Tinjau harga jual dan takaran bahan pada menu "
                "dengan biaya bahan terbesar. Prioritaskan "
                "pemeriksaan menu tersebut di halaman Performa Menu.",
                "food_cost",
                "Performa Menu",
            )

    top10 = q4.get("top10BahanPemakaianNilai", {}) or {}
    ingredient_usage = {}

    for branch in present(view, top10):
        for row in top10[branch]:
            ingredient_name = row["name"]

            ingredient_usage[ingredient_name] = (
                ingredient_usage.get(ingredient_name, 0.0)
                + core.to_number(row.get("usageValueIdr"))
            )

    if ingredient_usage:
        top3 = sorted(
            ingredient_usage.items(),
            key=lambda item: -item[1],
        )[:3]

        top3_value = sum(
            value for _, value in top3
        )

        ins.add(
            "info",
            f"Tiga bahan dengan nilai pemakaian terbesar adalah "
            f"{join_with_and(escape_markdown(name) for name, _ in top3)}. "
            f"Total nilai pemakaiannya mencapai "
            f"{format_currency(top3_value)}, atau {format_percentage(top3_value / usage * 100)} "
            "dari seluruh nilai pemakaian bahan.",
            "top_ingredients",
        )

        ins.act(
            "month",
            f"Bandingkan penawaran harga dari beberapa pemasok "
            f"untuk {join_with_and(escape_markdown(name) for name, _ in top3)}. "
            f"Jika harga ketiga bahan tersebut naik 10%, "
            f"tambahan biaya diperkirakan sekitar "
            f"{format_currency(top3_value * 0.1)} selama periode analisis.",
            "top_ingredients",
            "Bahan Baku",
        )

    status, _ = status_counts(view, q4)

    tracked = sum(status.values())
    attention = tracked - status["aman"]

    if tracked:
        attention_share = attention / tracked * 100

        level = (
            "risk"
            if attention_share >= THRESHOLDS["attention_risk"]
            else "watch"
            if attention_share >= THRESHOLDS["attention_watch"]
            or status["zeroOrNegativeStock"]
            else "good"
        )

        if attention:
            text = (
                f"{format_number(attention)} dari {format_number(tracked)} bahan yang digunakan "
                f"({format_percentage(attention_share)}) belum memenuhi kondisi stok aman. "
                "Daftar bahan yang perlu diperiksa dan urutan tindakannya "
                "tersedia di halaman Perencanaan Stok."
            )
        else:
            text = (
                f"Seluruh {format_number(tracked)} bahan yang digunakan memiliki "
                "stok di atas kebutuhan rata-rata untuk tujuh hari."
            )

        ins.add(level, text, "status")

    start = pd.Timestamp(view.row["periodStart"])
    end = pd.Timestamp(view.row["periodEnd"])

    monthly_rates = _month_rates(
        q4.get("nilaiBulanan", []),
        branch_names,
        start,
        core.effective_end_date(view, end),
    )

    months = sorted(monthly_rates)

    if len(months) >= 2 and monthly_rates[months[-2]] > 0:
        change = (
            monthly_rates[months[-1]]
            / monthly_rates[months[-2]]
            - 1
        ) * 100

        if abs(change) >= THRESHOLDS["trend_big"]:
            ins.add(
                "info",
                f"Rata-rata nilai pemakaian bahan per hari "
                f"{core.direction_word(change)} {format_percentage(abs(change))} "
                f"dari {core.format_month_label(months[-2])} ke "
                f"{core.format_month_label(months[-1])}. "
                f"Rata-rata berubah dari "
                f"{format_currency(monthly_rates[months[-2]])} menjadi "
                f"{format_currency(monthly_rates[months[-1]])} per hari.",
                "usage_trend",
            )

    no_hpp = int(
        view.meta.get("sumberData", {}).get("bahanTanpaHpp") or 0
    )

    if no_hpp:
        ins.add(
            "watch" if no_hpp >= 5 else "info",
            f"Ada {format_number(no_hpp)} bahan yang belum memiliki HPP "
            "karena belum memiliki riwayat stok masuk dengan "
            "harga beli. Akibatnya, nilai pemakaian, reject, "
            "dan kekurangan stok yang ditampilkan belum mencakup "
            "seluruh bahan.",
            "no_hpp",
        )

        ins.act(
            "week",
            "Catat stok masuk beserta jumlah dan harga belinya "
            "untuk bahan yang belum memiliki HPP. "
            "Data tersebut diperlukan agar nilai pemakaian "
            "dan selisih stok dapat dihitung dengan lebih lengkap.",
            "no_hpp",
            "Bahan Baku",
        )

    return ins


def forecast(view) -> Insights:
    ins = Insights(
        scope=core.build_scope_caption(view, period_filtered=False)
    )

    q4 = view.q(4)

    status, branch_names = status_counts(view, q4)
    tracked = sum(status.values())

    attention = rows_for(
        q4.get("bahanPerluPerhatian", []),
        branch_names,
    )

    if not attention:
        ins.add(
            "good",
            f"Seluruh {format_number(tracked)} bahan yang digunakan memiliki "
            "stok di atas kebutuhan rata-rata tujuh hari "
            "dan tidak berada di bawah batas stok minimum.",
            "headline",
        )

        ins.act(
            "month",
            "Lakukan pemeriksaan stok secara berkala, terutama "
            "untuk bahan dengan pemakaian tinggi, agar jumlah "
            "stok fisik dan saldo di sistem tetap sesuai.",
            "ok",
            "Selisih Opname",
        )

        return ins

    def label(row):
        if view.gabungan:
            return f"{escape_markdown(row['name'])} ({row['branchName']})"

        return escape_markdown(row["name"])

    urgent = sorted(
        (
            row
            for row in attention
            if row.get("stockStatus") != "zeroOrNegativeStock"
            and row.get("coverDays") is not None
            and core.to_number(row["coverDays"]) <= THRESHOLDS["urgent_cover_days"]
        ),
        key=lambda row: core.to_number(row["coverDays"]),
    )

    zero = [
        row
        for row in attention
        if row.get("stockStatus") == "zeroOrNegativeStock"
    ]

    below_min = [
        row
        for row in attention
        if row.get("stockStatus") == "belowMinimumStock"
    ]

    detail = ", ".join(
        f"{format_number(count)} {description}"
        for count, description in (
            (len(zero), "bersaldo nol atau negatif"),
            (len(below_min), "di bawah batas stok minimum"),
            (
                status["belowSevenDayNeed"],
                "di bawah kebutuhan rata-rata tujuh hari",
            ),
        )
        if count
    )

    ins.add(
        "risk" if urgent else "watch",
        f"{format_number(len(attention))} dari {format_number(tracked)} bahan "
        f"({format_percentage(len(attention) / tracked * 100)}) perlu diperiksa: "
        f"{detail}.",
        "headline",
    )

    if urgent:
        first = urgent[:3]

        ins.add(
            "risk",
            f"{format_number(len(urgent))} bahan diperkirakan hanya cukup "
            f"{format_number(THRESHOLDS['urgent_cover_days'])} hari atau kurang "
            "jika pemakaian tetap seperti rata-rata selama "
            "periode analisis. Tiga bahan dengan waktu habis "
            "terdekat: "
            + "; ".join(
                f"{label(row)} sekitar "
                f"{format_number(row['coverDays'], 1)} hari"
                for row in first
            )
            + ".",
            "urgent",
        )

        ins.act(
            "today",
            f"Prioritaskan pembelian atau pemesanan "
            f"{join_with_and(label(row) for row in first)} hari ini. "
            "Perhatikan waktu pengiriman pemasok. Jika pengiriman "
            "lebih lama daripada perkiraan sisa stok, pesan lebih "
            "awal atau cari pemasok alternatif.",
            "urgent",
            "Perencanaan Stok",
        )

    links = menu_links(view)
    ranks = _top_menu_rank(view)

    if links:
        critical = [
            row
            for row in attention
            if row.get("stockStatus") == "zeroOrNegativeStock"
            or row in urgent
        ]

        hits = []

        for row in critical:
            ingredient_menus = (
                links.get((row["branchName"], row["name"])) or []
            )

            for menu_name, share in ingredient_menus[:5]:
                rank = (
                    ranks.get(row["branchName"], {})
                    .get(menu_name)
                )

                if rank:
                    hits.append((rank, row, menu_name))
                    break

        hits.sort(key=lambda item: item[0])

        if hits:
            rank, row, menu_name = hits[0]

            ins.add(
                "risk",
                f"Ada {format_number(len(hits))} bahan kritis yang terkait "
                "dengan menu dalam lima besar pendapatan. "
                f"Salah satu contohnya adalah {escape_markdown(row['name'])}, "
                f"yang digunakan untuk membuat {escape_markdown(menu_name)}. "
                f"Menu tersebut berada di peringkat {rank} "
                f"pendapatan di cabang {row['branchName']}.",
                "critical_menu",
            )

            ins.act(
                "today",
                f"Prioritaskan ketersediaan {escape_markdown(row['name'])} "
                f"di {row['branchName']}. Bahan tersebut digunakan "
                f"untuk membuat {escape_markdown(menu_name)}, yang termasuk "
                "lima menu dengan pendapatan tertinggi. "
                "Kekurangan bahan dapat menghambat penjualan "
                "menu tersebut.",
                "critical_menu",
                "Perencanaan Stok",
            )

    if zero:
        negative_value = sum(
            core.to_number(row.get("negativeShortfallValueIdr"))
            for row in zero
        )

        text = (
            f"{format_number(len(zero))} bahan memiliki saldo nol atau negatif "
            "di sistem, tetapi masih tercatat digunakan dalam "
            "penjualan. Kondisi ini perlu diperiksa karena dapat "
            "disebabkan oleh pembelian yang belum dicatat sebagai "
            "stok masuk atau jumlah stok awal yang tidak sesuai. "
            f"Contoh bahan: "
            f"{'; '.join(label(row) for row in zero[:3])}."
        )

        if negative_value:
            text += (
                f" Estimasi nilai kekurangan untuk saldo negatif "
                f"adalah {format_currency(negative_value)}."
            )

        ins.add("watch", text, "zero")

        ins.act(
            "today",
            "Periksa jumlah fisik bahan yang bersaldo nol atau "
            "negatif. Jika bahan masih tersedia, perbarui catatan "
            "stok masuk atau lakukan penyesuaian stok sesuai "
            "hasil pemeriksaan. Jika stok fisik tidak mencukupi, "
            "segera lakukan pembelian.",
            "zero",
            "Perencanaan Stok",
        )

    needs = sorted(
        attention,
        key=need,
        reverse=True,
    )

    total_need = sum(
        need(row)
        for row in attention
    )

    if total_need > 0:
        top3 = needs[:3]

        top3_share = (
            sum(need(row) for row in top3)
            / total_need
            * 100
        )

        totals = q4["totalNilaiPerCabang"]

        weekly_stock_in = (
            total(totals, branch_names, "stockInValueIdr")
            / (core.get_analysis_days(view) / 7)
        )

        comparison = ""

        if weekly_stock_in > 0:
            comparison = (
                f". Nilai tersebut setara {format_percentage(total_need / weekly_stock_in * 100, 0)} "
                f"dari rata-rata stok masuk per minggu "
                f"sebesar {format_currency(weekly_stock_in)}"
            )

        ins.add(
            "info",
            f"Estimasi tambahan biaya untuk memenuhi kebutuhan "
            f"stok tujuh hari ke depan sekitar {format_currency(total_need)}"
            f"{comparison}. "
            f"Tiga bahan dengan estimasi kebutuhan terbesar "
            f"menyumbang {format_percentage(top3_share, 0)} dari total tersebut: "
            f"{join_with_and(f'{label(row)} {format_currency(need(row))}' for row in top3)}. "
            "Estimasi ini merupakan batas bawah karena bahan "
            "yang belum memiliki HPP tidak ikut dihitung.",
            "need",
        )

        ins.act(
            "week",
            f"Susun daftar pembelian dengan memprioritaskan "
            f"{join_with_and(label(row) for row in top3)}. "
            f"Siapkan estimasi dana sekitar {format_currency(total_need)}. "
            "Pastikan jumlah stok fisik dan waktu pengiriman "
            "pemasok sudah diperiksa sebelum menentukan jumlah "
            "pembelian.",
            "need",
            "Perencanaan Stok",
        )

    too_high = [
        row
        for row in below_min
        if row.get("coverDays") is not None
        and core.to_number(row["coverDays"]) >= THRESHOLDS["min_stock_ok_days"]
    ]

    too_low = [
        row
        for row in attention
        if row.get("stockStatus") == "belowSevenDayNeed"
        and row.get("coverDays") is not None
        and core.to_number(row["coverDays"]) <= THRESHOLDS["urgent_cover_days"]
    ]

    if too_high:
        ins.add(
            "info",
            f"{format_number(len(too_high))} dari {format_number(len(below_min))} bahan "
            "yang berada di bawah batas stok minimum sebenarnya "
            f"masih diperkirakan cukup untuk {format_number(THRESHOLDS['min_stock_ok_days'])} "
            "hari atau lebih. Contohnya "
            f"{label(too_high[0])}, dengan perkiraan stok cukup "
            f"{format_number(too_high[0]['coverDays'], 1)} hari. "
            "Batas stok minimum untuk bahan tersebut mungkin "
            "terlalu tinggi dibandingkan kebutuhan pemakaiannya.",
            "min_high",
        )

    if too_low:
        ins.add(
            "watch",
            f"{format_number(len(too_low))} bahan masih berada di atas batas "
            "stok minimum, tetapi stoknya diperkirakan hanya cukup "
            f"{format_number(THRESHOLDS['urgent_cover_days'])} hari atau kurang. "
            f"Contohnya {label(too_low[0])}. "
            "Batas stok minimum bahan tersebut mungkin terlalu "
            "rendah sehingga peringatan stok muncul terlalu dekat "
            "dengan waktu bahan habis.",
            "min_low",
        )

    if too_high or too_low:
        ins.act(
            "month",
            "Tinjau kembali batas stok minimum bahan yang disebutkan. "
            "Gunakan patokan pemakaian rata-rata per hari dikalikan "
            "lama pengiriman pemasok, kemudian tambahkan cadangan "
            "stok untuk satu hingga dua hari.",
            "min_high" if too_high else "min_low",
            "Perencanaan Stok",
        )

    ins.note(
        f"Bahan masuk kategori mendesak jika saldo stoknya masih "
        f"positif, tetapi diperkirakan hanya cukup "
        f"{format_number(THRESHOLDS['urgent_cover_days'])} hari atau kurang. "
        "Perkiraan lama stok bertahan dihitung berdasarkan "
        "rata-rata pemakaian selama seluruh periode analisis."
    )

    return ins