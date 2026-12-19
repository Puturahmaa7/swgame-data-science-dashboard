from __future__ import annotations
import pandas as pd
from src.data import formatting
from src.insights import core
from src.insights.core import (
    THRESHOLDS,
    Insights,
    escape_markdown,
    format_number,
    join_with_and,
)

CHECK_NOTES = {
    "Pemakaian movement SALE vs BOM": (
        "{n} bahan memiliki jumlah pemakaian stok yang berbeda antara "
        "catatan pengurangan stok dari penjualan dan perhitungan berdasarkan resep (BOM). "
        "Akibatnya, perkiraan pemakaian bahan dan lama stok dapat berbeda dari kondisi sebenarnya.",
        "Periksa resep (BOM) dan catatan pengurangan stok di kasir untuk bahan yang bermasalah. "
        "Sesuaikan resep atau pengaturan pengurangan stok jika ditemukan ketidaksesuaian. "
        "Sebelum diperbaiki, gunakan informasi pemakaian dan cakupan stok bahan tersebut dengan hati-hati.",
    ),
}


def quality(view) -> Insights:
    ins = Insights(
        scope="Pemeriksaan kualitas data mencakup seluruh cabang dalam analisis yang dipilih."
    )

    checks = view.meta.get("validasi") or []

    if not checks:
        ins.add(
            "watch",
            "Rincian hasil pemeriksaan kualitas data tidak tersedia pada analisis ini.",
            "headline",
        )

        ins.act(
            "week",
            "Klik Perbarui Data untuk menjalankan analisis menggunakan pipeline "
            "yang menyimpan rincian hasil pemeriksaan kualitas data.",
            "headline",
            "Kualitas Data",
        )

        return ins

    failed = [
        c for c in checks
        if c.get("pelanggaran", 0) > 0
    ]

    mandatory = [
        c for c in failed
        if c.get("wajib")
    ]

    source = view.meta.get("sumberData", {})
    transactions = format_number(source.get("jumlahTransaksiPeriode"))

    if mandatory:
        ins.add(
            "risk",
            f"{format_number(len(mandatory))} pemeriksaan wajib menemukan masalah, "
            f"yaitu {join_with_and(escape_markdown(c['cek']) for c in mandatory[:3])}. "
            "Hasil analisis ini belum layak digunakan sebagai dasar keputusan "
            "sebelum masalah tersebut diperbaiki.",
            "headline",
        )

        ins.act(
            "today",
            "Periksa dan perbaiki data sumber yang menyebabkan pemeriksaan wajib gagal. "
            "Setelah diperbaiki, klik Perbarui Data untuk menjalankan analisis kembali. "
            "Jangan gunakan hasil analisis ini untuk mengambil keputusan sebelum masalah selesai.",
            "headline",
            "Kualitas Data",
        )

    elif failed:
        ins.add(
            "watch",
            f"{format_number(len(failed))} dari {format_number(len(checks))} pemeriksaan menemukan masalah. "
            "Seluruh masalah berasal dari pemeriksaan yang tidak wajib, "
            "sehingga proses analisis tetap dapat diselesaikan. "
            "Namun, hasil pemeriksaan tersebut tetap perlu ditinjau.",
            "headline",
        )

    else:
        mandatory_count = sum(
            1 for c in checks if c.get("wajib")
        )

        ins.add(
            "good",
            f"Seluruh {format_number(len(checks))} pemeriksaan kualitas data berhasil dilewati, "
            f"termasuk {format_number(mandatory_count)} pemeriksaan wajib. "
            f"Hasil analisis yang mencakup {transactions} transaksi "
            "dapat digunakan dengan tetap memperhatikan keterbatasan data lainnya.",
            "headline",
        )

        ins.act(
            "month",
            "Pertahankan pemeriksaan kualitas data yang sama setiap kali "
            "analisis diperbarui agar masalah dapat diketahui lebih awal.",
            "headline",
            "Kualitas Data",
        )

    for c in sorted(
        failed,
        key=lambda c: (
            not c.get("wajib"),
            -c["pelanggaran"],
        ),
    ):
        if c.get("wajib"):
            continue

        check_name = c["cek"]
        count = format_number(c["pelanggaran"])

        for key, (impact, action) in CHECK_NOTES.items():
            if key in check_name:
                ins.add(
                    "watch",
                    impact.format(n=count),
                    "check",
                )

                ins.act(
                    "week",
                    action,
                    "check",
                    "Kualitas Data",
                )
                break

        else:
            ins.add(
                "watch",
                f"Pemeriksaan **{escape_markdown(check_name)}** menemukan "
                f"{count} data yang tidak sesuai dengan aturan pemeriksaan.",
                "check",
            )

            ins.act(
                "week",
                f"Periksa data yang terlibat dalam pemeriksaan "
                f"**{escape_markdown(check_name)}**. Cari penyebab ketidaksesuaian "
                "dan pastikan apakah masalah berasal dari kesalahan pencatatan "
                "atau memang merupakan kondisi yang valid pada data sumber.",
                "check",
                "Kualitas Data",
            )

    no_hpp = int(source.get("bahanTanpaHpp") or 0)

    if no_hpp:
        ins.add(
            "info",
            f"Ada {format_number(no_hpp)} bahan yang belum memiliki harga pokok (HPP). "
            "Akibatnya, perhitungan nilai rupiah untuk pemakaian bahan, "
            "barang reject, kekurangan stok, dan selisih stok opname "
            "belum mencakup seluruh bahan. Nilai yang ditampilkan "
            "bisa lebih rendah daripada kondisi sebenarnya.",
            "no_hpp",
        )

        ins.act(
            "week",
            "Lengkapi pencatatan stok masuk untuk bahan yang belum memiliki HPP. "
            "Pastikan jumlah barang dan harga belinya dicatat agar "
            "perhitungan nilai rupiah pada dashboard lebih lengkap.",
            "no_hpp",
            "Kualitas Data",
        )

    after = int(
        source.get("hppDikecualikanSetelahPeriode") or 0
    )

    if after:
        ins.add(
            "info",
            f"Ada {format_number(after)} catatan stok masuk setelah tanggal akhir periode analisis. "
            "Catatan tersebut tidak digunakan dalam perhitungan HPP agar "
            "harga pokok bahan dihitung berdasarkan data dalam periode yang sesuai.",
            "hpp_after",
        )

    latest = source.get("tanggalTransaksiTerbaru")

    if latest:
        gap = (
            core.current_wita_time()
            .tz_localize(None)
            .normalize()
            - pd.Timestamp(latest)
        ).days

        if gap >= 3:
            ins.add(
                "watch",
                f"Transaksi terakhir yang tercatat dalam database berasal dari "
                f"{formatting.tgl(latest)}, yaitu {format_number(gap)} hari yang lalu. "
                "Jika cabang masih beroperasi setelah tanggal tersebut, "
                "kemungkinan ada transaksi terbaru yang belum masuk ke database.",
                "freshness",
            )

            ins.act(
                "today",
                "Periksa apakah transaksi dari sistem kasir kedua cabang "
                "sudah tersinkronisasi ke database. Setelah transaksi terbaru "
                "masuk, klik Perbarui Data.",
                "freshness",
                "Kualitas Data",
            )

    ins.note(
        "Pemeriksaan wajib yang menemukan masalah akan menghentikan proses analisis "
        "sehingga hasilnya tidak disimpan. Karena itu, analisis yang tersimpan "
        "dan ditampilkan di sini sudah melewati seluruh pemeriksaan wajib."
    )

    return ins


def history(rows, view) -> Insights:
    ins = Insights(
        scope="Informasi ini mencakup seluruh analisis yang pernah disimpan."
    )

    if not rows:
        ins.add(
            "info",
            "Belum ada hasil analisis yang tersimpan di database.",
            "headline",
        )

        ins.act(
            "today",
            "Klik Perbarui Data untuk menjalankan dan menyimpan analisis pertama.",
            "headline",
            "Riwayat Analisis",
        )

        return ins

    frame = (
        pd.DataFrame(rows)
        .sort_values("id", ascending=False)
        .reset_index(drop=True)
    )

    latest = frame.iloc[0]

    created = core.convert_to_wita(latest["createdAt"])
    hours = (
        core.current_wita_time() - created
    ).total_seconds() / 3600

    if hours < 1:
        age = "kurang dari 1 jam yang lalu"
    elif hours < 24:
        age = f"{format_number(hours)} jam yang lalu"
    else:
        age = f"{format_number(hours // 24)} hari yang lalu"

    ins.add(
        "info",
        f"Terdapat {format_number(len(frame))} hasil analisis yang tersimpan. "
        f"Analisis terbaru adalah **#{int(latest['id'])}**, dibuat {age}. "
        f"Analisis tersebut mencakup periode "
        f"{formatting.tgl(latest['periodStart'])} sampai "
        f"{formatting.tgl(latest['periodEnd'])}, dengan "
        f"{format_number(latest.get('jumlah_transaksi'))} transaksi.",
        "headline",
    )

    if view is not None and int(view.row["id"]) != int(latest["id"]):
        ins.add(
            "watch",
            f"Dashboard saat ini menampilkan analisis **#{int(view.row['id'])}**, "
            f"dibuat pada {formatting.waktu_wita(view.row['createdAt'])}. "
            f"Analisis tersebut bukan yang terbaru, yaitu **#{int(latest['id'])}**. "
            "Seluruh halaman dashboard mengikuti analisis yang sedang dipilih.",
            "not_latest",
        )

        ins.act(
            "today",
            "Pilih hasil analisis terbaru pada filter Riwayat Analisis "
            "jika ingin melihat hasil pembaruan data terakhir.",
            "not_latest",
            "Riwayat Analisis",
        )

    is_manual = (
        view is not None
        and int(view.row["id"]) == int(latest["id"])
        and "manual" in str(
            view.meta.get("pemilihanPeriode", "")
        )
    )

    gap = (
        core.current_wita_time()
        .tz_localize(None)
        .normalize()
        - pd.Timestamp(latest["periodEnd"])
    ).days

    if gap >= THRESHOLDS["stale_days"] and not is_manual:
        ins.add(
            "watch",
            f"Periode analisis terbaru berakhir pada "
            f"{formatting.tgl(latest['periodEnd'])}, yaitu {format_number(gap)} hari yang lalu. "
            "Transaksi setelah tanggal tersebut belum termasuk "
            "dalam hasil analisis ini.",
            "stale",
        )

        ins.act(
            "today",
            "Klik Perbarui Data untuk memasukkan transaksi terbaru "
            "ke dalam analisis.",
            "stale",
            "Riwayat Analisis",
        )

    if len(frame) >= 2:
        prev = frame.iloc[1]

        same_period = (
            str(latest["periodStart"])[:10]
            == str(prev["periodStart"])[:10]
            and str(latest["periodEnd"])[:10]
            == str(prev["periodEnd"])[:10]
        )

        changed = (
            latest.get("dataVersion")
            != prev.get("dataVersion")
        )

        a = latest.get("jumlah_transaksi")
        b = prev.get("jumlah_transaksi")

        if (
            same_period
            and changed
            and a is not None
            and b is not None
            and int(a) != int(b)
        ):
            diff = int(a) - int(b)

            ins.add(
                "watch",
                f"Jumlah transaksi pada periode yang sama berubah dari "
                f"{format_number(b)} transaksi pada analisis **#{int(prev['id'])}** "
                f"menjadi {format_number(a)} transaksi pada analisis **#{int(latest['id'])}**. "
                f"Perubahannya sebesar "
                f"{'+' if diff > 0 else ''}{format_number(diff)} transaksi. "
                "Artinya, ada perubahan pada data transaksi yang digunakan "
                "dalam kedua proses analisis tersebut.",
                "revision",
            )

            ins.act(
                "week",
                "Jika periode tersebut sudah ditutup, periksa riwayat perubahan "
                "transaksi pada sistem kasir atau tanyakan kepada admin "
                "mengapa jumlah transaksi berubah.",
                "revision",
                "Riwayat Analisis",
            )

    if "versi_pipeline" in frame.columns:
        newest = str(latest["versi_pipeline"])

        old = frame[
            frame["versi_pipeline"].astype(str) != newest
        ]

        if len(old):
            ins.add(
                "info",
                f"{format_number(len(old))} dari {format_number(len(frame))} hasil analisis "
                f"dibuat menggunakan versi pipeline yang berbeda dari "
                f"versi terbaru ({newest}). Jika salah satu analisis lama "
                "dipilih, beberapa halaman mungkin hanya menampilkan "
                "informasi umum karena struktur hasil analisisnya berbeda.",
                "old_pipeline",
            )

            ins.act(
                "month",
                f"Gunakan analisis yang dibuat dengan pipeline versi {newest} "
                "untuk mendapatkan tampilan dashboard yang lebih lengkap "
                "dan sesuai dengan struktur terbaru.",
                "old_pipeline",
                "Riwayat Analisis",
            )

    return ins