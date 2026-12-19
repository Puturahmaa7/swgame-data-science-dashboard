from __future__ import annotations
from src.components.ui.common import present, rows_for, total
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
from src.insights.stock import menu_links

ZERO = "stok_sistem_nol_atau_negatif"


def _rate_level(rate, median):
    level = (
        0 if rate <= THRESHOLDS["mismatch_good"]
        else 1 if rate <= THRESHOLDS["mismatch_high"]
        else 2
    )

    if (
        median is not None
        and median < THRESHOLDS["mismatch_median_small"]
        and level > 0
    ):
        level -= 1

    return ("good", "watch", "risk")[level]


def build(view) -> Insights:
    ins = Insights(
        scope=core.build_scope_caption(view, period_filtered=False)
    )

    q5 = view.q(5)
    summary = q5["ringkasan"]
    names = present(view, summary)

    items = total(summary, names, "itemCount")

    if not items:
        ins.add(
            "info",
            "Belum ada data stock opname pada cabang yang dipilih.",
            "headline",
        )
        return ins

    diff_items = total(summary, names, "diffItemCount")
    short_items = total(summary, names, "shortageItemCount")
    surplus_items = total(summary, names, "surplusItemCount")

    categories = rows_for(
        q5.get("nilaiSelisihPerKategori", []),
        names,
    )

    short_value = sum(
        core.to_number(r.get("kurang"))
        for r in categories
    )

    surplus_value = sum(
        core.to_number(r.get("lebih"))
        for r in categories
    )

    medians = (
        q5.get("medianPersenKetidaksesuaianStokPositif", {})
        or {}
    )

    median_vals = [
        core.to_number(medians[b])
        for b in names
        if b in medians
    ]

    median = max(median_vals) if median_vals else None

    usage_value = total(
        view.q(4)["totalNilaiPerCabang"],
        names,
        "usageValueIdr",
    )

    rate = diff_items / items * 100

    per_rate = {
        b: (
            core.to_number(summary[b].get("diffItemCount"))
            / core.to_number(summary[b].get("itemCount"))
            * 100
        )
        for b in names
        if core.to_number(summary[b].get("itemCount"))
    }

    level = _rate_level(rate, median)

    text = (
        f"Dari {format_number(items)} item yang diperiksa saat stock opname, "
        f"{format_number(diff_items)} item ({format_percentage(rate)}) memiliki jumlah stok fisik "
        "yang berbeda dari catatan stok di sistem."
    )

    if len(per_rate) > 1:
        text += (
            " Rinciannya: "
            + ", ".join(
                f"{b} {format_percentage(r)}"
                for b, r in per_rate.items()
            )
            + "."
        )

    if median is not None:
        text += (
            f" Pada bahan dengan saldo stok sistem di atas nol, "
            f"nilai tengah persentase selisih stok adalah {format_percentage(median)}."
        )

        if median >= THRESHOLDS["mismatch_median_big"]:
            text += (
                " Ini menunjukkan bahwa perbedaan jumlah stok "
                "cukup besar dan perlu diperiksa lebih lanjut."
            )

    ins.add(level, text, "headline")

    ins.note(
        f"Persentase item berselisih dinilai baik jika maksimal "
        f"{format_percentage(THRESHOLDS['mismatch_good'], 0)}, perlu dipantau sampai "
        f"{format_percentage(THRESHOLDS['mismatch_high'], 0)}, dan tinggi jika melebihi "
        f"batas tersebut. Penilaian dapat turun satu tingkat jika "
        f"nilai tengah persentase selisih pada bahan dengan saldo "
        f"stok positif berada di bawah {format_percentage(THRESHOLDS['mismatch_median_small'], 0)}. "
        "Selisih stock opname menunjukkan perbedaan jumlah stok, "
        "bukan bukti penyebab atau pihak yang bertanggung jawab."
    )

    if short_value or surplus_value:
        share = (
            short_value / usage_value * 100
            if usage_value else None
        )

        level = (
            "good"
            if share is None or share < THRESHOLDS["diff_value_small"]
            else "watch"
            if share < THRESHOLDS["diff_value_big"]
            else "risk"
        )

        text = (
            f"Total nilai kekurangan stok adalah {format_currency(short_value)} "
            f"pada {format_number(short_items)} item. Sementara itu, total nilai "
            f"kelebihan stok adalah {format_currency(surplus_value)} pada "
            f"{format_number(surplus_items)} item. Setelah keduanya diperhitungkan, "
            f"nilai selisih bersih adalah "
            f"{format_currency(surplus_value - short_value)} "
            f"({'kelebihan' if surplus_value >= short_value else 'kekurangan'})."
        )

        if share is not None:
            size = (
                "kecil"
                if share < THRESHOLDS["diff_value_small"]
                else "sedang"
                if share < THRESHOLDS["diff_value_big"]
                else "besar"
            )

            text += (
                f" Nilai kekurangan stok setara dengan {format_percentage(share)} "
                f"dari nilai pemakaian bahan sebesar {format_currency(usage_value)}. "
                f"Proporsi ini tergolong {size}."
            )

        if short_items > THRESHOLDS["skew"] * max(surplus_items, 1):
            text += (
                " Jumlah item yang stok fisiknya kurang jauh lebih banyak "
                "daripada item yang stok fisiknya berlebih. "
                "Hal yang perlu diperiksa antara lain takaran bahan "
                "yang melebihi resep, bahan terbuang yang belum dicatat "
                "sebagai reject, atau jumlah stok masuk yang tidak sesuai "
                "dengan barang yang benar-benar diterima."
            )

            direction = "short"

        elif surplus_items > THRESHOLDS["skew"] * max(short_items, 1):
            text += (
                " Jumlah item yang stok fisiknya berlebih jauh lebih banyak "
                "daripada item yang stok fisiknya kurang. "
                "Hal yang perlu diperiksa antara lain takaran resep "
                "yang lebih besar daripada pemakaian sebenarnya, "
                "atau pembelian yang belum dicatat sebagai stok masuk."
            )

            direction = "surplus"

        else:
            text += (
                " Jumlah item yang kekurangan dan kelebihan stok "
                "relatif berimbang. Periksa kembali konsistensi "
                "pencatatan stok dan penggunaan bahan di kedua arah."
            )

            direction = "mixed"

        ins.add(level, text, "value")

        ins.note(
            f"Nilai kekurangan stok dibandingkan dengan nilai pemakaian "
            f"bahan. Proporsinya dinilai kecil jika di bawah "
            f"{format_percentage(THRESHOLDS['diff_value_small'], 0)}, sedang sampai "
            f"{format_percentage(THRESHOLDS['diff_value_big'], 0)}, dan besar jika melebihi "
            "batas tersebut. Perhitungan rupiah hanya mencakup "
            "bahan yang sudah memiliki HPP."
        )

    else:
        direction = "mixed"

    biggest = rows_for(
        q5.get("itemSelisihTerbesar10", []),
        names,
    )

    if biggest:
        top = max(
            biggest,
            key=lambda r: abs(
                core.to_number(r.get("diffValueIdr"))
            ),
        )

        all_value = short_value + surplus_value

        top3 = sorted(
            biggest,
            key=lambda r: -core.to_number(r.get("diffValueIdr")),
        )[:3]

        share3 = (
            sum(
                core.to_number(r.get("diffValueIdr"))
                for r in top3
            ) / all_value * 100
            if all_value else None
        )

        word = (
            "lebih sedikit"
            if top.get("direction") == "kurang"
            else "lebih banyak"
        )

        unit = ""

        ing = core.get_detail_dataframe(
            view,
            "ingredient",
            ("branchName", "name", "baseUnit"),
        )

        if ing is not None:
            match = ing[
                (ing["branchName"] == top["branchName"])
                & (ing["name"] == top["name"])
            ]

            if len(match):
                unit = f" {match['baseUnit'].iloc[0]}"

        text = (
            f"Bahan **{escape_markdown(top['name'])}** di {top['branchName']} "
            f"memiliki nilai selisih stok terbesar. Jumlah stok fisiknya "
            f"{format_number(abs(core.to_number(top.get('diff'))), 1)}"
            f"{unit or ' dalam satuan dasar bahan'} "
            f"{word} dibandingkan catatan stok di sistem. "
            f"Nilai selisihnya sebesar {format_currency(top.get('diffValueIdr'))}."
        )

        if share3 is not None:
            text += (
                f" Tiga item dengan nilai selisih terbesar "
                f"menyumbang {format_percentage(share3, 0)} dari total nilai "
                "selisih stok."
            )

        ins.add("info", text, "top_item")

        links = menu_links(view)

        menus = (
            (links or {}).get(
                (top["branchName"], top["name"])
            )
            or []
        )

        where = (
            f" Periksa juga takaran resep menu {escape_markdown(menus[0][0])}. "
            f"Menu tersebut menggunakan {format_percentage(menus[0][1], 0)} "
            "dari total pemakaian bahan ini."
            if menus else ""
        )

        ins.act(
            "week",
            f"Lakukan penghitungan ulang stok {escape_markdown(top['name'])} "
            f"di {top['branchName']} bersama staf gudang."
            f"{where} Periksa juga satuan bahan dan riwayat "
            "pencatatan stok sebelum mengubah jumlah stok di sistem.",
            "top_item",
            "Selisih Opname",
        )

        repeated = {}

        for r in biggest:
            repeated.setdefault(
                (r["branchName"], r["name"]),
                [],
            ).append(r.get("month"))

        rep = [
            (key, months)
            for key, months in repeated.items()
            if len(months) >= 2
        ]

        if rep:
            (branch, name), months = rep[0]

            ins.add(
                "watch",
                f"Bahan **{escape_markdown(name)}** di {branch} muncul "
                f"{format_number(len(months))} kali dalam daftar bahan dengan "
                f"nilai selisih terbesar, yaitu pada "
                f"{join_with_and(core.format_month_label(m) for m in sorted(months))}. "
                "Artinya, perbedaan stok pada bahan ini terjadi "
                "berulang kali dan bukan hanya ditemukan pada satu sesi opname.",
                "repeat_item",
            )

            ins.act(
                "week",
                f"Periksa kembali resep dan satuan bahan **{escape_markdown(name)}** "
                f"di {branch}. Bandingkan takaran yang tercatat dalam resep "
                "dengan takaran yang benar-benar digunakan saat operasional.",
                "repeat_item",
                "Selisih Opname",
            )

    if direction == "short":
        worst = max(
            names,
            key=lambda b: (
                core.to_number(summary[b].get("shortageItemCount"))
                / max(core.to_number(summary[b].get("itemCount")), 1)
            ),
        )

        ins.act(
            "week",
            f"Di {worst}, periksa takaran bahan pada tiga menu terlaris "
            "saat jam operasional sibuk. Timbang bahan yang digunakan "
            "dan bandingkan dengan takaran dalam resep. Pastikan juga "
            "setiap bahan yang terbuang dicatat sebagai reject pada "
            "hari terjadinya.",
            "value",
            "Selisih Opname",
        )

    elif direction == "surplus":
        ins.act(
            "week",
            "Bandingkan takaran bahan dalam resep (BOM) menu terlaris "
            "dengan takaran yang benar-benar digunakan. Periksa juga "
            "nota pembelian untuk memastikan seluruh barang yang diterima "
            "sudah dicatat sebagai stok masuk di sistem.",
            "value",
            "Selisih Opname",
        )

    zero_surplus = sum(
        core.to_number(r.get("lebih"))
        for r in categories
        if r.get("systemStockCategory") == ZERO
    )

    if (
        surplus_value > 0
        and zero_surplus / surplus_value * 100
        >= THRESHOLDS["zero_surplus_share"]
    ):
        zero_share = zero_surplus / surplus_value * 100

        ins.add(
            "watch",
            f"Sebesar {format_percentage(zero_share, 0)} dari total nilai kelebihan "
            f"stok ({format_currency(surplus_value)}) berasal dari bahan yang "
            f"saldo stoknya di sistem nol atau negatif. "
            f"Nilai selisih dari kelompok bahan tersebut adalah "
            f"{format_currency(zero_surplus)}. Kondisi ini perlu diperiksa karena "
            "stok fisik mungkin sudah tersedia, tetapi penerimaan "
            "barang belum dicatat di sistem.",
            "zero_surplus",
        )

        ins.act(
            "week",
            "Periksa nota pembelian dan catatan penerimaan barang. "
            "Masukkan stok yang sudah diterima tetapi belum tercatat "
            "sebagai stok masuk sebelum melakukan stock opname berikutnya.",
            "zero_surplus",
            "Selisih Opname",
        )

    for b in names:
        s = summary[b]

        covered = core.to_number(
            s.get("coveredIngredientPct")
        )

        sessions = int(
            core.to_number(s.get("sessionCount"))
        )

        if covered < THRESHOLDS["coverage_mid"]:
            ins.add(
                "watch" if covered < THRESHOLDS["coverage_low"] else "info",
                f"Stock opname di {b} baru mencakup {format_percentage(covered, 0)} "
                f"dari seluruh bahan yang terdaftar, yaitu "
                f"{format_number(s.get('uniqueIngredientCount'))} dari "
                f"{format_number(s.get('branchIngredientCount'))} bahan. "
                f"Pemeriksaan tersebut dilakukan dalam "
                f"{format_number(sessions)} sesi. Karena belum semua bahan "
                "diperiksa, hasilnya belum menggambarkan kondisi "
                "seluruh stok cabang.",
                "coverage",
            )

            ins.act(
                "month",
                f"Pada stock opname berikutnya di {b}, tambahkan "
                "bahan yang belum pernah dihitung. Prioritaskan "
                "bahan dengan nilai pemakaian terbesar. "
                "Daftar pemakaian dapat dilihat di halaman Bahan Baku.",
                "coverage",
                "Bahan Baku",
            )

    if all(
        int(core.to_number(summary[b].get("sessionCount"))) <= 1
        for b in names
    ):
        ins.add(
            "info",
            "Data yang tersedia baru mencakup maksimal satu sesi "
            "stock opname per cabang. Karena itu, perubahan dan "
            "perkembangan selisih stok dari bulan ke bulan "
            "belum dapat dibandingkan.",
            "sessions",
        )

    op = core.get_detail_dataframe(
        view,
        "opnameItems",
        ("branchName", "month", "direction"),
    )

    if op is not None:
        op = op[
            op["branchName"].isin(names)
        ]

        g = (
            op.groupby("month")
            .agg(
                n=("direction", "size"),
                d=(
                    "direction",
                    lambda s: (s != "sesuai").sum(),
                ),
            )
        )

        if len(g) >= 2:
            prev, last = g.index[-2], g.index[-1]

            r0 = (
                g.loc[prev, "d"]
                / g.loc[prev, "n"]
                * 100
            )

            r1 = (
                g.loc[last, "d"]
                / g.loc[last, "n"]
                * 100
            )

            if abs(r1 - r0) >= 5:
                ins.add(
                    "watch" if r1 > r0 else "good",
                    f"Persentase bahan yang memiliki selisih stok "
                    f"{'meningkat' if r1 > r0 else 'menurun'} "
                    f"dari {format_percentage(r0, 0)} pada {core.format_month_label(prev)} "
                    f"menjadi {format_percentage(r1, 0)} pada {core.format_month_label(last)}.",
                    "trend",
                )

    without = int(
        core.to_number(q5.get("itemBerselisihTanpaHpp"))
    )

    if without:
        ins.add(
            "info",
            f"Ada {format_number(without)} item yang memiliki selisih stok "
            "tetapi belum memiliki harga pokok (HPP). "
            "Akibatnya, nilai rupiah selisih yang ditampilkan "
            "belum mencakup seluruh item dan bisa lebih rendah "
            "daripada nilai sebenarnya.",
            "no_hpp",
        )

        ins.act(
            "week",
            f"Lengkapi HPP untuk {format_number(without)} item tersebut. "
            "Catat jumlah barang yang diterima beserta harga belinya "
            "pada transaksi stok masuk agar nilai selisih stok "
            "dapat dihitung dalam rupiah.",
            "no_hpp",
            "Selisih Opname",
        )

    return ins