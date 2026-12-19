from __future__ import annotations
import math
import pandas as pd
from src.data import formatting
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


def sales_frame(view):
    def build():
        frame = core.get_detail_dataframe(
            view,
            "sales",
            ("branchName", "businessDate", "total", "status"),
        )

        if frame is None:
            return None

        frame["businessDate"] = pd.to_datetime(
            frame["businessDate"],
            errors="coerce",
        )
        frame["total"] = pd.to_numeric(
            frame["total"],
            errors="coerce",
        ).fillna(0)

        return frame.dropna(subset=["businessDate"])

    return core.cached_result(view, "sales_frame", build)


def _window(df, start, end):
    days = (end - start).days + 1

    part = df[
        (df["businessDate"] >= start)
        & (df["businessDate"] <= end)
    ]

    revenue = float(part["total"].sum())
    count = len(part)

    return {
        "days": days,
        "start": start,
        "end": end,
        "revenue": revenue,
        "count": count,
        "rev_pd": revenue / days,
        "n_pd": count / days,
        "ticket": revenue / count if count else 0.0,
    }


def _month_windows(start, end):
    """Menggunakan seluruh hari yang tersedia pada setiap bulan."""
    cover = {}

    for day in pd.date_range(start, end):
        cover.setdefault(day.strftime("%Y-%m"), []).append(day)

    return {
        month: (days[0], days[-1])
        for month, days in cover.items()
        if len(days) >= THRESHOLDS["min_window_days"]
    }


def _span_label(start, end):
    return core.format_date_ranges(pd.date_range(start, end))[0]


def _change_clause(d_n, d_t):
    if d_n is None or d_t is None:
        return ""

    parts = [
        (
            abs(d_n),
            f"jumlah transaksi {core.direction_word(d_n)} {format_percentage(abs(d_n))}",
            d_n,
        ),
        (
            abs(d_t),
            f"nilai per transaksi {core.direction_word(d_t)} {format_percentage(abs(d_t))}",
            d_t,
        ),
    ]

    parts.sort(key=lambda p: -p[0])

    joiner = (
        " dan "
        if (d_n >= 0) == (d_t >= 0)
        else ", sedangkan "
    )

    return joiner.join(p[1] for p in parts)


def _trend(ins, view, df, all_df, start, end):
    eff_end = core.effective_end_date(view, end)

    months = _month_windows(start, eff_end)
    keys = sorted(months)

    if len(keys) >= 2:
        (a0, a1), (b0, b1) = (
            months[keys[0]],
            months[keys[-1]],
        )

        flat, big = THRESHOLDS["trend_flat"], THRESHOLDS["trend_big"]

    elif (eff_end - start).days + 1 >= 14:
        b0, b1 = (
            eff_end - pd.Timedelta(days=6),
            eff_end,
        )

        a0, a1 = (
            b0 - pd.Timedelta(days=7),
            b0 - pd.Timedelta(days=1),
        )

        flat, big = THRESHOLDS["week_flat"], THRESHOLDS["week_big"]

    else:
        ins.add(
            "info",
            "Periode yang dipilih kurang dari 14 hari, jadi tren belum dapat dibaca. "
            "Pilih periode yang lebih panjang untuk melihat naik atau turunnya penjualan.",
            "trend_na",
        )
        return

    label_a = _span_label(a0, a1)
    label_b = _span_label(b0, b1)

    note = ""

    A = _window(df, a0, a1)
    B = _window(df, b0, b1)

    d_rev = formatting.delta_pct(
        A["revenue"],
        B["revenue"],
    )

    if d_rev is None:
        return

    d_n = formatting.delta_pct(
        A["count"],
        B["count"],
    )

    d_t = formatting.delta_pct(
        A["ticket"],
        B["ticket"],
    )

    per_branch = ""
    declining = []

    if view.gabungan:
        deltas = {}

        for b in view.shown:
            sub = all_df[
                all_df["branchName"] == b
            ]

            if sub.empty:
                continue

            branch_a = _window(sub, a0, a1)
            branch_b = _window(sub, b0, b1)

            d = formatting.delta_pct(
                branch_a["revenue"],
                branch_b["revenue"],
            )

            if d is not None:
                deltas[b] = d

        if len(deltas) >= 2:
            per_branch = (
                " Per cabang: "
                + ", ".join(
                    f"{b} {formatting.signed_pct(d)}"
                    for b, d in deltas.items()
                )
                + "."
            )

            declining = [
                b
                for b, d in deltas.items()
                if d <= -flat
            ]

    if d_rev <= -big:
        level, word = "risk", "turun tajam"

    elif d_rev <= -flat:
        level, word = "watch", "turun"

    elif d_rev >= flat:
        level, word = "good", "naik"

    else:
        level, word = "info", "relatif stabil"

    if level == "info":
        head = (
            f"Pendapatan {core.scope_description(view)} "
            f"relatif stabil ({formatting.signed_pct(d_rev)})"
        )

    else:
        head = (
            f"Pendapatan {core.scope_description(view)} "
            f"{word} {format_percentage(abs(d_rev))}"
        )

    clause = _change_clause(d_n, d_t)

    ins.add(
        level,
        f"{head} dari {label_a} ke {label_b}: "
        f"{format_currency(A['revenue'])} menjadi {format_currency(B['revenue'])}."
        + (
            f" Penyebabnya: {clause}."
            if clause and level != "info"
            else ""
        )
        + per_branch
        + note,
        "trend",
    )

    ins.note(
        "Tren pendapatan membandingkan total revenue pada bulan "
        "kalender pertama dan terakhir yang tersedia. Jika periode "
        "filter hanya mencakup sebagian bulan, perhitungan menggunakan "
        "hari yang termasuk dalam filter. Perubahan di bawah "
        f"{format_percentage(flat, 0)} dianggap stabil dan "
        f"{format_percentage(big, 0)} atau lebih dianggap besar."
    )

    target = (
        join_with_and(declining)
        if declining and len(declining) < len(view.shown)
        else core.scope_description(view)
    )

    if level in ("risk", "watch"):
        volume = abs(d_n or 0) >= abs(d_t or 0)

        if volume:
            ins.act(
                "week",
                f"Cari penyebab turunnya jumlah transaksi di {target}: "
                "bandingkan hari dan jam sepi di halaman Pola Waktu, "
                "dan periksa apakah menu laris sempat kehabisan bahan "
                "di halaman Perencanaan Stok.",
                "trend",
                "Pola Waktu",
            )

        else:
            ins.act(
                "week",
                f"Cari penyebab turunnya nilai per transaksi di {target}: "
                "periksa perubahan harga, promo, atau pergeseran "
                "pembelian ke menu yang lebih murah di halaman Performa Menu.",
                "trend",
                "Performa Menu",
            )

    elif level == "good" and d_rev >= big:
        ins.act(
            "week",
            f"Pastikan stok cukup untuk kenaikan {format_percentage(d_rev, 0)}: "
            "cek bahan dengan cakupan di bawah 7 hari "
            "di halaman Perencanaan Stok sebelum akhir pekan.",
            "trend",
            "Perencanaan Stok",
        )


def _branch_gap(ins, view, df, days):
    g = df.groupby("branchName").agg(
        rev=("total", "sum"),
        n=("total", "size"),
    )

    g = g[g["n"] > 0].sort_values(
        "rev",
        ascending=False,
    )

    if len(g) < 2:
        return

    lead, oth = g.index[0], g.index[1]
    L, O = g.iloc[0], g.iloc[1]

    gap = (
        (L["rev"] - O["rev"]) / O["rev"] * 100
        if O["rev"]
        else 0
    )

    if gap < THRESHOLDS["branch_gap_notable"]:
        ins.add(
            "info",
            f"Pendapatan kedua cabang relatif seimbang: "
            f"{lead} {format_currency(L['rev'])} dan {oth} {format_currency(O['rev'])} "
            f"(selisih {format_percentage(gap)}).",
            "branch_gap",
        )
        return

    r_n = L["n"] / O["n"]

    r_b = (
        (L["rev"] / L["n"])
        / (O["rev"] / O["n"])
    )

    volume = abs(math.log(r_n)) >= abs(math.log(r_b))

    def cmp(ratio, more, less):
        d = (ratio - 1) * 100

        return (
            "hampir sama dengan " + oth
            if abs(d) < 3
            else f"{format_percentage(abs(d), 0)} "
            f"{more if d > 0 else less} daripada {oth}"
        )

    n_text = (
        f"jumlah transaksi {lead} "
        f"{cmp(r_n, 'lebih banyak', 'lebih sedikit')} "
        f"({format_number(L['n'] / days, 1)} berbanding "
        f"{format_number(O['n'] / days, 1)} per hari)"
    )

    b_text = (
        f"nilai per transaksi {lead} "
        f"{cmp(r_b, 'lebih tinggi', 'lebih rendah')}"
    )

    first, second = (
        (n_text, b_text)
        if volume
        else (b_text, n_text)
    )

    ins.add(
        "watch" if gap >= THRESHOLDS["branch_gap_large"] else "info",
        f"{lead} unggul {format_currency(L['rev'] - O['rev'])} "
        f"({format_percentage(gap, 0)} lebih tinggi) dari {oth}. "
        f"Penyebab utamanya {first}, sedangkan {second}.",
        "branch_gap",
    )

    if volume:
        ins.act(
            "week",
            f"Tambah jumlah transaksi {oth}: mulai dari jam dan hari "
            f"paling sepi di halaman Pola Waktu, lalu uji promo atau "
            f"paket hemat pada waktu itu. Selisihnya saat ini "
            f"{format_number((L['n'] - O['n']) / days, 1)} transaksi per hari "
            f"dibanding {lead}.",
            "branch_gap",
            "Pola Waktu",
        )

    else:
        ins.act(
            "week",
            f"Naikkan nilai per transaksi {oth}: samakan menu andalan "
            f"dengan {lead} (halaman Performa Menu) dan minta kasir "
            "menawarkan menu pendamping, misalnya minuman bersama makanan.",
            "branch_gap",
            "Performa Menu",
        )


def _status(ins, df, all_df, view):
    total = float(df["total"].sum())

    if total <= 0:
        return

    by = df.groupby(
        df["status"].astype(str)
    )["total"].sum()

    bon = sum(
        v
        for k, v in by.items()
        if "BON" in k.upper()
    )

    cancelled = {
        k: v
        for k, v in by.items()
        if any(
            w in k.upper()
            for w in ("BATAL", "CANCEL", "VOID", "REFUND", "RETUR")
        )
    }

    share = bon / total * 100

    if share >= 1.0:
        level = (
            "risk"
            if share >= THRESHOLDS["bon_risk"]
            else "watch"
            if share >= THRESHOLDS["bon_watch"]
            else "info"
        )

        detail = ""

        if view.gabungan:
            parts = {}

            for b in view.shown:
                sub = all_df[
                    all_df["branchName"] == b
                ]

                t = float(sub["total"].sum())

                if t > 0:
                    parts[b] = sum(
                        v
                        for k, v in sub.groupby(
                            sub["status"].astype(str)
                        )["total"].sum().items()
                        if "BON" in k.upper()
                    ) / t * 100

            if len(parts) >= 2:
                detail = (
                    " Per cabang: "
                    + ", ".join(
                        f"{b} {format_percentage(v)}"
                        for b, v in parts.items()
                    )
                    + "."
                )

        ins.add(
            level,
            f"Bon pegawai bernilai {format_currency(bon)} atau {format_percentage(share)} "
            f"dari pendapatan.{detail} "
            "Nilai ini dihitung sebagai pendapatan.",
        )

        if level != "info":
            ins.act(
                "week",
                f"Cocokkan bon pegawai senilai {format_currency(bon)} dengan "
                "potongan gaji atau pelunasan yang sudah diterima. "
                "Jika belum ada aturan, tetapkan batas bon per orang per bulan.",
                "bon",
                "Penjualan",
            )

        ins.note(
            f"Bon pegawai dinilai perlu dipantau mulai "
            f"{format_percentage(THRESHOLDS['bon_watch'], 0)} dan perlu tindakan mulai "
            f"{format_percentage(THRESHOLDS['bon_risk'], 0)} dari pendapatan."
        )

    cancel_value = sum(cancelled.values())

    if cancel_value / total * 100 >= THRESHOLDS["cancel_watch"]:
        names = join_with_and(
            k.replace("_", " ").title()
            for k in cancelled
        )

        ins.add(
            "watch",
            f"Pendapatan di atas masih memuat transaksi berstatus "
            f"{escape_markdown(names)} senilai {format_currency(cancel_value)} "
            f"({format_percentage(cancel_value / total * 100)}), "
            "yang kemungkinan tidak menghasilkan uang masuk.",
            "cancel",
        )

        ins.act(
            "week",
            f"Periksa transaksi berstatus {escape_markdown(names)}: pastikan "
            "pembatalan dilakukan oleh penanggung jawab shift "
            "dan punya alasan yang tercatat. Untuk laporan kas, "
            "gunakan pendapatan tanpa transaksi tersebut.",
            "cancel",
            "Penjualan",
        )


def _zero_days(ins, view, df, full, start, end):
    eff_end = core.effective_end_date(view, end)

    issues = []

    for b in view.shown:
        mine = full[
            full["branchName"] == b
        ]

        if mine.empty:
            continue

        first = max(
            start,
            mine["businessDate"].min().normalize(),
        )

        span = pd.date_range(first, eff_end)

        if len(span) == 0:
            continue

        sold = set(
            df[
                df["branchName"] == b
            ]["businessDate"].dt.normalize()
        )

        missing = [
            d
            for d in span
            if d not in sold
        ]

        if missing:
            issues.append(
                (b, missing, len(span))
            )

    if not issues:
        return

    parts = [
        f"{b} pada {len(m)} dari {n} hari "
        f"({join_with_and(core.format_date_ranges(m)[:3])})"
        for b, m, n in issues
    ]

    worst = max(
        len(m) / n
        for _, m, n in issues
    )

    ins.add(
        "risk" if worst >= 0.10 else "watch",
        "Tidak ada transaksi sama sekali di "
        + "; ".join(parts)
        + ".",
        "zero_days",
    )

    names = join_with_and(
        b
        for b, _, _ in issues
    )

    ins.act(
        "week",
        f"Pastikan tanggal tanpa transaksi itu memang hari libur {names}. "
        "Jika cabang buka, periksa kasir dan sinkronisasi data karena "
        "transaksinya mungkin belum tercatat.",
        "zero_days",
        "Penjualan",
    )


def build(view) -> Insights:
    ins = Insights(
        scope=core.build_scope_caption(view)
    )

    full = sales_frame(view)

    if full is None:
        return _from_saved(view, ins)

    start, end = core.get_date_bounds(view)

    all_df = full[
        (full["businessDate"] >= start)
        & (full["businessDate"] <= end)
    ]

    df = (
        all_df
        if view.gabungan
        else all_df[all_df["branchName"] == view.branch]
    )

    days = view.days

    if df.empty:
        ins.add(
            "info",
            "Tidak ada transaksi pada cabang dan periode yang dipilih, "
            "sehingga insight belum dapat disusun. "
            "Ubah filter cabang atau periode.",
            "headline",
        )
        return ins

    revenue = float(df["total"].sum())
    count = len(df)

    ins.add(
        "info",
        f"Pada {formatting.tgl(start)} – {formatting.tgl(end)} ({days} hari), "
        f"{core.scope_description(view)} mencatat pendapatan "
        f"**{format_currency(revenue)}** dari {format_number(count)} transaksi: "
        f"rata-rata {format_currency(revenue / count)} per transaksi "
        f"dan {format_currency(revenue / days)} per hari.",
        "headline",
    )

    if view.gabungan:
        _branch_gap(
            ins,
            view,
            df,
            days,
        )

    else:
        other = all_df[
            all_df["branchName"] != view.branch
        ]

        total = float(all_df["total"].sum())

        if not other.empty and total > 0:
            ins.add(
                "info",
                f"{view.branch} menyumbang "
                f"{format_percentage(revenue / total * 100)} dari pendapatan "
                "seluruh cabang pada periode ini.",
                "branch_share",
            )

    _trend(
        ins,
        view,
        df,
        all_df,
        start,
        end,
    )

    _status(
        ins,
        df,
        all_df,
        view,
    )

    _zero_days(
        ins,
        view,
        df,
        full,
        start,
        end,
    )

    return ins


def _from_saved(view, ins):
    """Cadangan untuk snapshot lama tanpa data transaksi rinci."""
    perc = view.q(1).get("perCabang") or {}

    key = (
        "Gabungan"
        if view.gabungan
        else view.branch
    )

    m = perc.get(key)

    if not isinstance(m, dict) or not core.to_number(
        m.get("transactionCount")
    ):
        ins.add(
            "info",
            "Data ringkasan penjualan belum tersedia untuk filter ini.",
            "headline",
        )
        return ins

    ins.add(
        "info",
        f"Selama periode analisis, {core.scope_description(view)} "
        f"mencatat pendapatan **{format_currency(m.get('totalRevenue'))}** "
        f"dari {format_number(m.get('transactionCount'))} transaksi, "
        f"rata-rata {format_currency(m.get('avgRevenuePerTransaction'))} "
        "per transaksi.",
        "headline",
    )

    ins.note(
        "Snapshot ini tidak menyimpan transaksi rinci, sehingga "
        "tren dan filter periode tidak tersedia. Jalankan Perbarui data."
    )

    return ins