from __future__ import annotations
from src.data.analysis_config import GABUNGAN
from src.insights import core
from src.insights.core import (
    THRESHOLDS,
    Insights,
    format_number,
    format_percentage,
)

DAYS = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def _window(hour_pct, hours):
    """Mencari rentang tiga jam berurutan dengan jumlah transaksi terbanyak."""
    share = {
        int(hour): float(hour_pct.loc[hour])
        for hour in hours
    }

    best = max(
        range(24),
        key=lambda start: sum(
            share.get((start + i) % 24, 0.0)
            for i in range(3)
        ),
    )

    total = sum(
        share.get((best + i) % 24, 0.0)
        for i in range(3)
    )

    return best, total


def _label(start):
    """Mengubah jam awal menjadi label rentang tiga jam."""
    return f"{start:02d}.00–{(start + 2) % 24:02d}.59"


def _days(ins, avg_day, scope, view):
    """Membandingkan rata-rata jumlah transaksi pada setiap hari."""

    series = avg_day[scope].astype(float)

    top = series.idxmax()
    low = series.idxmin()

    hi = float(series[top])
    lo = float(series[low])

    mean = float(series.mean())

    weekday = float(series[DAYS[:5]].mean())
    weekend = float(series[DAYS[5:]].mean())

    ratio = hi / lo if lo > 0 else None

    if ratio is not None and ratio < THRESHOLDS["day_ratio_flat"]:
        ins.add(
            "info",
            f"Jumlah transaksi {core.scope_description(view)} relatif merata "
            f"sepanjang minggu. Hari tersibuk adalah {top}, dengan "
            f"rata-rata {format_number(hi, 1)} transaksi per hari. Jumlah ini "
            f"hanya {format_percentage((hi / lo - 1) * 100, 0)} lebih tinggi "
            f"daripada hari dengan transaksi paling sedikit, yaitu "
            f"{low} ({format_number(lo, 1)} transaksi per hari).",
            "headline",
        )
        return

    text = (
        f"**{top}** merupakan hari dengan transaksi terbanyak, "
        f"yaitu rata-rata {format_number(hi, 1)} transaksi per hari"
    )

    if ratio:
        text += (
            f". Jumlah tersebut {core.format_ratio(ratio)} dibandingkan "
            f"dengan {low}, yang memiliki rata-rata transaksi "
            f"paling sedikit ({format_number(lo, 1)} per hari)"
        )

    text += "."

    if weekday > 0:
        change = (weekend / weekday - 1) * 100

        text += (
            f" Rata-rata transaksi pada Sabtu–Minggu adalah "
            f"{format_number(weekend, 1)} per hari, "
            f"{format_percentage(abs(change), 0)} "
            f"{'lebih tinggi' if change >= 0 else 'lebih rendah'} "
            f"dibandingkan Senin–Jumat "
            f"({format_number(weekday, 1)} transaksi per hari)."
        )

    ins.add("info", text, "headline")

    if ratio and ratio >= THRESHOLDS["day_ratio_clear"]:
        ins.act(
            "week",
            f"Sesuaikan jadwal staf dan persiapan bahan dengan "
            f"pola transaksi harian. Siapkan staf dan bahan lebih "
            f"banyak pada {top}, karena jumlah transaksinya sekitar "
            f"{format_percentage((hi / mean - 1) * 100, 0)} di atas rata-rata "
            f"harian. Pada {low}, manfaatkan waktu yang lebih "
            "sepi untuk pemeriksaan stok, restock, atau promosi.",
            "headline",
            "Pola Waktu",
        )

    ins.note(
        f"Perbedaan jumlah transaksi antarhari dianggap jelas "
        f"jika rata-rata transaksi pada hari tersibuk minimal "
        f"{core.format_ratio(THRESHOLDS['day_ratio_clear'])} dibandingkan hari tersepi."
    )


def _peaks(ins, data, hour_pct, names, scope, view):
    """Menentukan rentang tiga jam dengan transaksi terbanyak."""

    hours = data["hours"]

    best, share = _window(hour_pct[scope], hours)

    peak = int(hour_pct[scope].idxmax())

    text = (
        f"Pukul {_label(best)} merupakan rentang tiga jam dengan "
        f"transaksi terbanyak. Sebanyak {format_percentage(share)} dari seluruh "
        f"transaksi terjadi pada rentang ini. Jika dilihat per jam, "
        f"jam dengan transaksi terbanyak adalah pukul {peak:02d}.00."
    )

    windows = {}

    if view.gabungan and len(names) > 1:
        windows = {
            branch: _window(hour_pct[branch], hours)
            for branch in names
        }

        if len({window[0] for window in windows.values()}) > 1:
            text += (
                " Rentang tersibuk setiap cabang berbeda: "
                + "; ".join(
                    f"{branch} pukul {_label(window[0])} "
                    f"({format_percentage(window[1], 0)} transaksi)"
                    for branch, window in windows.items()
                )
                + "."
            )

    ins.add("info", text, "peak")

    if windows and len({window[0] for window in windows.values()}) > 1:
        targets = [
            (branch, window[0])
            for branch, window in windows.items()
        ]
    else:
        targets = [(None, best)]

    for branch, start in targets:
        location = f" di {branch}" if branch else ""

        ins.act(
            "week",
            f"Pastikan jumlah staf mencukupi dan bahan sudah "
            f"tersedia sebelum rentang ramai pukul "
            f"{_label(start)}{location}. Selesaikan persiapan "
            f"sebelum pukul {start:02d}.00. Jadwalkan restock "
            "dan pembersihan di luar rentang waktu tersebut "
            "agar tidak mengganggu pelayanan.",
            "peak",
            "Pola Waktu",
        )


def _heat(ins, data, names, scope):
    """Mencari kombinasi hari dan jam dengan transaksi terbanyak."""

    heat = data.get("heat") or {}

    if not heat:
        return

    if scope == GABUNGAN:
        grids = [
            heat[branch]
            for branch in names
            if branch in heat
        ]
    elif scope in heat:
        grids = [heat[scope]]
    else:
        grids = []

    if not grids:
        return

    grid = grids[0].copy()

    for branch_grid in grids[1:]:
        grid = grid.add(branch_grid, fill_value=0)

    grid = grid.fillna(0)

    if grid.empty:
        return

    day = grid.max(axis=1).idxmax()
    hour = int(grid.loc[day].idxmax())

    value = float(grid.loc[day, hour])

    avg = float(grid.to_numpy(dtype=float).mean())

    if avg <= 0 or value <= 0:
        return

    ratio = value / avg

    ins.add(
        "info",
        f"Kombinasi hari dan jam dengan transaksi terbanyak "
        f"adalah {day} pukul {hour:02d}.00, dengan rata-rata "
        f"{format_number(value, 1)} transaksi pada jam tersebut. "
        f"Jumlah ini {core.format_ratio(ratio)} dibandingkan "
        f"rata-rata transaksi pada seluruh kombinasi hari "
        f"dan jam ({format_number(avg, 1)} transaksi).",
        "heat",
    )


def _night(ins, data, view):
    """Memeriksa transaksi setelah tengah malam dan di luar jam operasional."""

    total = data["total"]

    if not total or not data.get("scoped", True):
        return

    late = data["late"]
    early = data.get("early", 0)

    late_share = late / total * 100
    early_share = early / total * 100

    if late_share >= THRESHOLDS["late_share_notable"]:
        ins.add(
            "watch"
            if late_share >= THRESHOLDS["late_share_high"]
            else "info",
            f"Ada {format_number(late)} transaksi ({format_percentage(late_share)} dari "
            f"seluruh transaksi) yang tercatat pada pukul "
            "00.00–01.59.",
            "late",
        )

        ins.act(
            "week",
            "Pastikan staf tetap tersedia dan bahan operasional "
            "mencukupi sampai waktu tutup. Perhatikan juga tanggal "
            "pada laporan: transaksi pukul 00.00–01.59 dicatat "
            "mengikuti tanggal setelah tengah malam. "
            "Contohnya, transaksi pada Minggu pukul 00.30 "
            "tercatat sebagai transaksi hari Minggu, bukan Sabtu.",
            "late",
            "Pola Waktu",
        )

    if early > 0:
        ins.add(
            "watch"
            if early_share >= THRESHOLDS["off_hours_share_watch"]
            else "info",
            f"Ada {format_number(early)} transaksi ({format_percentage(early_share)} dari "
            f"seluruh transaksi) yang tercatat pada pukul "
            "02.00–09.59. Jika cabang belum beroperasi pada "
            "rentang waktu tersebut, transaksi ini perlu "
            "diperiksa. Kemungkinan penyebabnya antara lain "
            "transaksi uji, kesalahan input, atau jam perangkat "
            "kasir yang tidak sesuai.",
            "off_hours",
        )

        ins.act(
            "week",
            "Periksa transaksi yang tercatat pada pukul "
            "02.00–09.59. Cocokkan waktu transaksi dengan "
            "catatan operasional dan pastikan jam perangkat "
            "kasir sudah benar. Konfirmasi kepada kasir jika "
            "terdapat transaksi uji atau kesalahan input.",
            "off_hours",
            "Pola Waktu",
        )


def build(view, data) -> Insights:
    ins = Insights(scope=core.build_scope_caption(view))

    names = data["names"]

    scope = GABUNGAN if view.gabungan else view.branch

    if scope not in data["avg_day"].columns:
        scope = names[0]

    _days(
        ins,
        data["avg_day"],
        scope,
        view,
    )

    _peaks(
        ins,
        data,
        data["hour_pct"],
        names,
        scope,
        view,
    )

    _heat(
        ins,
        data,
        names,
        scope,
    )

    _night(
        ins,
        data,
        view,
    )

    ins.note(
        "Rata-rata transaksi untuk setiap hari dihitung berdasarkan "
        "jumlah kemunculan hari tersebut dalam periode analisis. "
        "Dengan demikian, perbandingan Senin hingga Minggu "
        "menggunakan rata-rata transaksi per hari, bukan total "
        "transaksi selama periode."
    )

    return ins