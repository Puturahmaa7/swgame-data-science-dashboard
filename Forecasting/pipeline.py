"""
Pipeline forecasting stok bahan baku SW Game (7 hari ke depan per cabang).

Isi file ini dipindahkan dari notebook forecasting-stok-sw-game.ipynb (Bagian 3 sampai 7),
tanpa penjelasan dan tampilan tabel. Rumus, ambang, dan urutan langkahnya sama dengan notebook.

Cara menjalankan (dari folder Forecasting/):
    python pipeline.py                  # hitung, lalu simpan ke Neon (schema forecasting)
    python pipeline.py --dry-run        # hitung dan periksa saja, tidak menulis ke Neon
    python pipeline.py --paksa-run-baru # buat run baru walau run dengan isi identik sudah ada

Kebutuhan .env:
    SOURCE_DATABASE_URL    role baca saja untuk data transaksi (schema public)
    ANALYSIS_DATABASE_URL  role yang boleh menulis ke schema forecasting

Beda dengan notebook:
    - Tidak ada cache parquet. Data selalu ditarik dari Neon (sekitar 21 ribu baris SALE, ringan),
      jadi tidak ada risiko cache basi dan folder data/ tidak diperlukan.
    - Hasil antar langkah dioper lewat memori, bukan lewat file data/*.parquet.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
import warnings
import os

import numpy as np
import pandas as pd
from dotenv import find_dotenv, load_dotenv
from sqlalchemy import create_engine, text
from statsmodels.tsa.holtwinters import ExponentialSmoothing, SimpleExpSmoothing

# ======================================================================================
# Parameter (semua angka yang bisa disetel ada di bagian ini)
# ======================================================================================
ZONA_DB = "UTC"                 # zona waktu tempat occurredAt disimpan
ZONA_LOKAL = "Asia/Makassar"    # WITA, zona waktu Bali

# Bagian 4.6: faktor susut dari REJECT
MIN_KEJADIAN_REJECT = 3         # faktor dipakai hanya jika minimal sekian kejadian
MAKS_FAKTOR_SUSUT = 0.10        # batas atas faktor yang dipakai (10%)

# Bagian 4.4 dan 5.1: kelompok deret dan model
HORIZON = 7                     # jumlah hari yang ditebak
PERIODE = 7                     # panjang pola musiman (seminggu)
MIN_LATIH = 35                  # data latih minimal pada backtest (hari)
JENDELA_WMA = 14                # jumlah hari terakhir yang dipakai WMA
BATAS_NOL_TERATUR = 20          # persen hari nol: di bawah ini = Teratur
BATAS_NOL_PUTUS = 50            # persen hari nol: di atas ini = Putus-putus
TOLERANSI_SERI = 0.05           # selisih WAPE yang dianggap seri (pilih model paling sederhana)

# Bagian 6.1: rekomendasi belanja
TARGET_KECUKUPAN = 0.90         # peluang stok cukup yang diinginkan
MAKS_CADANGAN_PUTUS = 1.0       # batas cadangan Putus-putus (kelipatan pemakaian mingguan rata-rata)
PAKAI_MINSTOCK = True           # True = stok akhir minggu tidak boleh di bawah minStock
PENGAMAN_GABUNG = "maks"        # "maks" atau "jumlah"
STOK_SUMBER = "hitung"          # "hitung" (dari StockMovement) atau "currentStock"
TOLERANSI_STOK = 0.5            # selisih stok hitungan vs currentStock yang dianggap sama
KELIPATAN_BELI = {"PCS": 1, "GRAM": 100}   # pembulatan ke atas; satuan lain dibulatkan ke 1
BATAS_RASIO_ATAS = 2.0          # tebakan lebih dari 2x pemakaian minggu lalu -> perlu dicek
BATAS_RASIO_BAWAH = 0.5         # tebakan kurang dari 0,5x pemakaian minggu lalu -> perlu dicek

SKEMA = "forecasting"
KUNCI = ["cabang", "ingredientId"]
HARI_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
KANDIDAT_URUT = ["Naif musiman", "WMA", "SES", "Holt-Winters"]   # dari yang paling sederhana
KANDIDAT = {
    "Teratur": KANDIDAT_URUT,
    "Cukup sering nol": KANDIDAT_URUT,
    "Putus-putus": KANDIDAT_URUT[:3],
}
URUT_JENIS = ["Teratur", "Cukup sering nol", "Putus-putus"]

assert 0 < TARGET_KECUKUPAN < 1, "TARGET_KECUKUPAN harus di antara 0 dan 1"
assert STOK_SUMBER in ("hitung", "currentStock"), "STOK_SUMBER tidak dikenal"
assert PENGAMAN_GABUNG in ("maks", "jumlah"), "PENGAMAN_GABUNG tidak dikenal"


def log(*args):
    print(*args, flush=True)


# ======================================================================================
# Bagian 2 dan 3: koneksi dan pengambilan data
# ======================================================================================
def buat_koneksi():
    load_dotenv(find_dotenv(usecwd=True), override=True)
    src_url = os.getenv("SOURCE_DATABASE_URL")
    dst_url = os.getenv("ANALYSIS_DATABASE_URL")
    if not src_url:
        sys.exit("SOURCE_DATABASE_URL tidak ditemukan, cek file .env")
    if not dst_url:
        sys.exit("ANALYSIS_DATABASE_URL tidak ditemukan, cek file .env")
    return (create_engine(src_url, pool_pre_ping=True),
            create_engine(dst_url, pool_pre_ping=True))


def tarik_data(src):
    """Menarik data sumber dari Neon. Nama tabel memakai kutip ganda karena dibuat oleh Prisma."""
    with src.connect() as conn:
        mov = pd.read_sql(text('SELECT * FROM "StockMovement" WHERE "type" = :tipe'),
                          conn, params={"tipe": "SALE"})
        rej = pd.read_sql(text('SELECT * FROM "StockMovement" WHERE "type" = :tipe'),
                          conn, params={"tipe": "REJECT"})
        gerak = pd.read_sql(text('SELECT * FROM "StockMovement"'), conn)
        ing = pd.read_sql(text('SELECT * FROM "Ingredient"'), conn)
        cab = pd.read_sql(text('SELECT * FROM "Branch"'), conn)
        terakhir = conn.execute(text('SELECT MAX("occurredAt") FROM "StockMovement"')).scalar()
    log(f"Data ditarik: SALE {len(mov):,} | REJECT {len(rej):,} | semua tipe {len(gerak):,} "
        f"| bahan {len(ing)} | cabang {len(cab)}")
    return mov, rej, gerak, ing, cab, terakhir


# ======================================================================================
# Bagian 4: data harian dan faktor susut
# ======================================================================================
def siapkan_harian(mov, ing, cab, terakhir_db):
    jual = mov.copy()
    jual["qty"] = pd.to_numeric(jual["qty"]).astype(float)

    waktu = pd.to_datetime(jual["occurredAt"])
    if waktu.dt.tz is None:
        waktu = waktu.dt.tz_localize(ZONA_DB)
    jual["waktu_lokal"] = waktu.dt.tz_convert(ZONA_LOKAL)
    # Tanggal penjualan = tanggal kalender WITA (sama dengan businessDate sistem)
    jual["tanggal"] = jual["waktu_lokal"].dt.tz_localize(None).dt.normalize()

    # Hari yang belum lengkap tidak ikut dihitung. Kelengkapan dinilai dari DATA
    # (catatan stok terakhir di semua tipe), bukan dari jam laptop.
    ts = pd.Timestamp(terakhir_db)
    if ts.tzinfo is None:
        ts = ts.tz_localize(ZONA_DB)
    data_sampai = ts.tz_convert(ZONA_LOKAL).tz_localize(None)
    hari_lengkap_terakhir = (data_sampai + pd.Timedelta(seconds=1)).normalize() - pd.Timedelta(days=1)
    belum_lengkap = int((jual["tanggal"] > hari_lengkap_terakhir).sum())
    jual = jual[jual["tanggal"] <= hari_lengkap_terakhir].copy()
    assert len(jual) > 0, "Tidak ada data penjualan yang lengkap"
    log(f"Data tercatat sampai (WITA): {data_sampai} | hari lengkap terakhir: {hari_lengkap_terakhir.date()} "
        f"| baris dibuang karena hari belum lengkap: {belum_lengkap}")

    jual["pemakaian"] = -jual["qty"]
    harian_ada = jual.groupby(["branchId", "ingredientId", "tanggal"], as_index=False)["pemakaian"].sum()
    total_awal = jual["pemakaian"].sum()
    assert np.isclose(total_awal, harian_ada["pemakaian"].sum()), "Total pemakaian berubah setelah agregasi"
    assert harian_ada["pemakaian"].min() > 0, "Ada pemakaian harian yang tidak positif"

    kalender = pd.DataFrame({"tanggal": pd.date_range(jual["tanggal"].min(), jual["tanggal"].max(), freq="D")})
    meta = (ing.rename(columns={"id": "ingredientId", "name": "bahan", "baseUnit": "satuan"})
               [["branchId", "ingredientId", "bahan", "satuan"]].drop_duplicates())
    meta["satuan"] = meta["satuan"].astype(str)

    harian = meta.merge(kalender, how="cross").merge(
        harian_ada, on=["branchId", "ingredientId", "tanggal"], how="left")
    harian["pemakaian"] = harian["pemakaian"].fillna(0.0)
    harian = harian.merge(cab.rename(columns={"id": "branchId", "code": "cabang"})[["branchId", "cabang"]],
                          on="branchId", how="left")
    harian = harian[["cabang", "branchId", "ingredientId", "bahan", "satuan", "tanggal", "pemakaian"]]
    harian = harian.sort_values(["cabang", "ingredientId", "tanggal"]).reset_index(drop=True)

    assert np.isclose(harian["pemakaian"].sum(), total_awal), "Ada pemakaian yang tidak masuk kerangka"
    assert harian["cabang"].notna().all(), "Ada cabang yang tidak terpetakan"
    log(f"Deret (cabang x bahan): {harian.groupby(KUNCI).ngroups} | hari: {len(kalender)} "
        f"| {kalender['tanggal'].min().date()} sampai {kalender['tanggal'].max().date()}")
    return harian


def hitung_susut(rej, harian):
    rej = rej.copy()
    rej["qty"] = pd.to_numeric(rej["qty"]).astype(float)
    rej["jumlah_buang"] = -rej["qty"]

    buang = (rej.groupby(["branchId", "ingredientId"])
                .agg(jumlah_buang=("jumlah_buang", "sum"), kejadian=("jumlah_buang", "size"))
                .reset_index())
    pakai = (harian.groupby(["cabang", "branchId", "ingredientId", "bahan", "satuan"], as_index=False)["pemakaian"]
                   .sum().rename(columns={"pemakaian": "total_pemakaian"}))

    susut = pakai.merge(buang, on=["branchId", "ingredientId"], how="left")
    susut[["jumlah_buang", "kejadian"]] = susut[["jumlah_buang", "kejadian"]].fillna(0)
    susut["kejadian"] = susut["kejadian"].astype(int)
    susut["faktor_susut"] = np.where(
        susut["total_pemakaian"] > 0, susut["jumlah_buang"] / susut["total_pemakaian"], 0.0)
    susut["faktor_pakai"] = np.where(
        susut["kejadian"] >= MIN_KEJADIAN_REJECT,
        susut["faktor_susut"].clip(upper=MAKS_FAKTOR_SUSUT), 0.0)

    assert np.isclose(susut["jumlah_buang"].sum(), rej["jumlah_buang"].sum()), "Ada buangan yang tidak ikut tergabung"
    log(f"Faktor susut: {int((susut['faktor_pakai'] > 0).sum())} bahan memakai faktor "
        f"(minimal {MIN_KEJADIAN_REJECT} kejadian)")
    return susut


# ======================================================================================
# Bagian 5: model, backtest, pemilihan model, tebakan final
# ======================================================================================
BOBOT_WMA = np.arange(1, JENDELA_WMA + 1, dtype=float)   # hari terbaru berbobot terbesar


def naif_musiman(y, n=HORIZON):
    return np.array([y[len(y) - PERIODE + (i % PERIODE)] for i in range(n)], dtype=float)


def wma(y, n=HORIZON):
    rata = np.dot(y[-JENDELA_WMA:], BOBOT_WMA) / BOBOT_WMA.sum()
    return np.full(n, rata)


def ses(y, n=HORIZON):
    return np.asarray(SimpleExpSmoothing(y, initialization_method="estimated").fit().forecast(n))


def holt_winters(y, n=HORIZON):
    model = ExponentialSmoothing(y, trend=None, seasonal="add", seasonal_periods=PERIODE,
                                 initialization_method="estimated")
    return np.asarray(model.fit().forecast(n))


MODEL = {"Naif musiman": naif_musiman, "WMA": wma, "SES": ses, "Holt-Winters": holt_winters}
CATATAN = {}


def reset_catatan():
    for m in MODEL:
        CATATAN[m] = {"gagal": 0, "peringatan": 0, "hari_dipotong": 0}


def tebak(nama, y, n=HORIZON):
    """Menjalankan satu model dengan pengaman: gagal -> naif musiman, minus -> 0."""
    try:
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            hasil = np.asarray(MODEL[nama](y, n), dtype=float)
        CATATAN[nama]["peringatan"] += len(w)
        if hasil.shape != (n,) or not np.isfinite(hasil).all():
            raise ValueError("hasil tidak valid")
    except Exception:
        CATATAN[nama]["gagal"] += 1
        hasil = naif_musiman(y, n)
    CATATAN[nama]["hari_dipotong"] += int((hasil < 0).sum())
    return np.clip(hasil, 0, None)


def kelompokkan(df):
    """Kelompok deret berdasarkan persen hari bernilai nol (aturan 4.4)."""
    r = (df.groupby(["cabang", "ingredientId", "bahan", "satuan"])["pemakaian"]
           .agg(hari="size", hari_aktif=lambda x: int((x > 0).sum())).reset_index())
    r["persen_nol"] = (100 * (1 - r["hari_aktif"] / r["hari"])).round(1)

    def tentukan(x):
        if x["hari_aktif"] == 0:
            return "Tanpa penjualan"
        if x["persen_nol"] > BATAS_NOL_PUTUS:
            return "Putus-putus"
        if x["persen_nol"] >= BATAS_NOL_TERATUR:
            return "Cukup sering nol"
        return "Teratur"

    r["jenis"] = r.apply(tentukan, axis=1)
    return r


def modelkan(harian):
    """Backtest bergulir, pilih model per kelompok, lalu tebakan final 7 hari."""
    riwayat = harian.copy()
    hari = pd.DatetimeIndex(sorted(riwayat["tanggal"].unique()))
    assert (hari == pd.date_range(hari.min(), hari.max(), freq="D")).all(), "Ada tanggal yang bolong"
    assert len(riwayat) == riwayat.groupby(KUNCI).ngroups * len(hari), "Ada deret yang tidak lengkap"
    assert len(hari) >= MIN_LATIH + HORIZON, (
        f"Data hanya {len(hari)} hari; butuh minimal {MIN_LATIH + HORIZON} hari untuk backtest")

    deret = kelompokkan(riwayat)
    info = deret.set_index(KUNCI)
    wide = riwayat.pivot(index="tanggal", columns=KUNCI, values="pemakaian").sort_index()
    seri = {k: wide[k].to_numpy(dtype=float) for k in wide.columns}
    tgl_akhir = hari.max()
    periode = pd.date_range(tgl_akhir + pd.Timedelta(days=1), periods=HORIZON, freq="D")
    log(f"Periode tebakan: {periode[0].date()} ({HARI_ID[periode[0].day_of_week]}) sampai "
        f"{periode[-1].date()} ({HARI_ID[periode[-1].day_of_week]})")
    log("Jumlah deret per kelompok:", deret["jenis"].value_counts().to_dict())

    # ---- Backtest bergulir (lipatan dihitung mundur dari akhir data) ----
    sisa_hari = (len(hari) - MIN_LATIH) % HORIZON
    latih_awal = MIN_LATIH + sisa_hari
    n_lipatan = (len(hari) - latih_awal) // HORIZON

    reset_catatan()
    baris = []
    for k in range(n_lipatan):
        n_latih = latih_awal + k * HORIZON
        tgl_uji = hari[n_latih:n_latih + HORIZON]
        assert hari[n_latih - 1] < tgl_uji[0], "Data latih melewati periode uji"
        for kunci, y_semua in seri.items():
            jenis_deret = info.loc[kunci, "jenis"]
            if jenis_deret not in KANDIDAT:
                continue
            y_latih = y_semua[:n_latih]
            y_uji = y_semua[n_latih:n_latih + HORIZON]
            for nama in KANDIDAT[jenis_deret]:
                t = tebak(nama, y_latih)
                for i in range(HORIZON):
                    baris.append((kunci[0], kunci[1], jenis_deret, nama, k + 1, i + 1,
                                  tgl_uji[i], y_uji[i], t[i]))
        log(f"Backtest lipatan {k + 1}/{n_lipatan} selesai")
    bt = pd.DataFrame(baris, columns=["cabang", "ingredientId", "jenis", "model", "lipatan",
                                      "hari_ke", "tanggal", "aktual", "tebakan"])
    assert tgl_uji[-1] == hari[-1], "Pekan terakhir tidak ikut diuji"

    # ---- Evaluasi per kelompok (5.4) ----
    kunci_deret = ["cabang", "ingredientId", "jenis", "model"]
    mingguan = bt.groupby(kunci_deret + ["lipatan"], as_index=False).agg(
        aktual=("aktual", "sum"), tebakan=("tebakan", "sum"))
    mingguan["selisih"] = mingguan["tebakan"] - mingguan["aktual"]
    per_deret = mingguan.groupby(kunci_deret, as_index=False).agg(
        aktual=("aktual", "sum"), galat_abs=("selisih", lambda x: x.abs().sum()))
    per_deret = per_deret[per_deret["aktual"] > 0].copy()
    per_deret["wape"] = per_deret["galat_abs"] / per_deret["aktual"]
    ringkasan = (per_deret.groupby(["jenis", "model"])
                 .agg(jumlah_deret=("wape", "size"), wape_median=("wape", "median"),
                      wape_rata=("wape", "mean")).reset_index())

    # ---- Pilih model per kelompok (5.5) ----
    pilihan = []
    for jenis_k in URUT_JENIS:
        sub = ringkasan[ringkasan["jenis"] == jenis_k]
        if sub.empty:
            continue
        skor = sub.set_index("model")["wape_median"].astype(float)
        terbaik = skor.min()
        layak = [m for m in KANDIDAT_URUT if m in skor.index and skor[m] <= terbaik * (1 + TOLERANSI_SERI)]
        dipilih = layak[0]
        skor_naif = skor["Naif musiman"]
        if dipilih != "Naif musiman" and not skor[dipilih] < skor_naif:
            dipilih = "Naif musiman"
        if dipilih == "Naif musiman":
            penantang = skor.idxmin()
            alasan = ("Naif musiman paling baik" if penantang == "Naif musiman"
                      else f"{penantang} terbaik tetapi hanya unggul {100 * (skor_naif - terbaik) / skor_naif:.1f}% "
                           f"(kurang dari 5%), jadi yang paling sederhana dipilih")
        else:
            alasan = f"Unggul {100 * (skor_naif - skor[dipilih]) / skor_naif:.1f}% dari naif musiman"
        pilihan.append({"jenis": jenis_k, "model": dipilih,
                        "wape_model_%": round(100 * skor[dipilih], 1),
                        "wape_naif_%": round(100 * skor_naif, 1), "alasan": alasan})
    pilihan.append({"jenis": "Tanpa penjualan", "model": "Nol", "wape_model_%": np.nan,
                    "wape_naif_%": np.nan, "alasan": "Tidak pernah terjual dalam seluruh data"})
    pilihan = pd.DataFrame(pilihan)
    model_per_jenis = dict(zip(pilihan["jenis"], pilihan["model"]))
    log("Model terpilih:", {j: m for j, m in model_per_jenis.items()})

    # ---- Tebakan final 7 hari (5.6) ----
    reset_catatan()
    hasil = []
    for kunci, y_semua in seri.items():
        jenis_deret = info.loc[kunci, "jenis"]
        nama = model_per_jenis.get(jenis_deret, "Naif musiman")
        t = np.zeros(HORIZON) if nama == "Nol" else tebak(nama, y_semua)
        for i, tgl in enumerate(periode):
            hasil.append((kunci[0], kunci[1], jenis_deret, nama, tgl, t[i]))
    prediksi = pd.DataFrame(hasil, columns=["cabang", "ingredientId", "jenis", "model", "tanggal", "prediksi"])
    prediksi = prediksi.merge(deret[["cabang", "ingredientId", "bahan", "satuan"]], on=KUNCI)
    prediksi = prediksi[["cabang", "ingredientId", "bahan", "satuan", "jenis", "model", "tanggal", "prediksi"]]

    assert len(prediksi) == len(seri) * HORIZON, "Jumlah baris tebakan tidak sesuai"
    assert prediksi["prediksi"].notna().all(), "Ada tebakan kosong"
    assert (prediksi["prediksi"] >= 0).all(), "Ada tebakan minus"
    assert (prediksi.loc[prediksi["jenis"] == "Tanpa penjualan", "prediksi"] == 0).all()
    gagal = {m: c["gagal"] for m, c in CATATAN.items() if c["gagal"]}
    if gagal:
        log("Catatan: model gagal lalu diganti naif musiman:", gagal)

    return {"riwayat": riwayat, "hari": hari, "bt": bt, "ringkasan": ringkasan, "pilihan": pilihan,
            "model_per_jenis": model_per_jenis, "prediksi": prediksi, "periode": periode,
            "n_lipatan": n_lipatan}


# ======================================================================================
# Bagian 6: rekomendasi belanja
# ======================================================================================
def hitung_rekomendasi(m, susut, ing, gerak):
    prd, bt6, riwayat, periode = m["prediksi"], m["bt"], m["riwayat"], m["periode"]
    model_jenis = m["model_per_jenis"]
    tgl_akhir = m["hari"].max()
    n_deret = prd.groupby(KUNCI).ngroups
    horizon = int(prd["tanggal"].nunique())

    assert prd["tanggal"].min() == tgl_akhir + pd.Timedelta(days=1), "Tebakan tidak dimulai sehari setelah data terakhir"
    assert prd.groupby(KUNCI).size().eq(horizon).all(), "Ada deret yang tidak punya tebakan lengkap"
    assert ing["id"].is_unique, "id bahan tidak unik"
    assert susut.groupby(KUNCI).ngroups == n_deret, "Faktor susut tidak lengkap"

    # Tebakan total per deret + pembanding minggu lalu
    kebutuhan = (prd.groupby(["cabang", "ingredientId", "bahan", "satuan", "jenis", "model"], as_index=False)["prediksi"]
                    .sum().rename(columns={"prediksi": "tebakan_7hari"}))
    pakai_lalu = (riwayat[riwayat["tanggal"] > tgl_akhir - pd.Timedelta(days=horizon)]
                  .groupby(KUNCI)["pemakaian"].sum().rename("pakai_7hari_terakhir").reset_index())
    kebutuhan = kebutuhan.merge(pakai_lalu, on=KUNCI, how="left", validate="one_to_one")
    kebutuhan["rasio"] = np.where(kebutuhan["pakai_7hari_terakhir"] > 0,
                                  kebutuhan["tebakan_7hari"] / kebutuhan["pakai_7hari_terakhir"], np.nan)

    # ---- 6.2 Stok pengaman dari galat backtest ----
    bt6 = bt6.copy()
    bt6["model_dipilih"] = bt6["jenis"].map(model_jenis)
    bt_pilih = bt6[bt6["model"] == bt6["model_dipilih"]]
    mg = (bt_pilih.groupby(KUNCI + ["jenis", "lipatan"], as_index=False)
                  .agg(aktual=("aktual", "sum"), tebakan=("tebakan", "sum")))
    mg["kurang"] = mg["aktual"] - mg["tebakan"]            # positif = tebakan kurang dari kenyataan
    mg["rata_minggu"] = mg.groupby(KUNCI)["aktual"].transform("mean")
    mg = mg[mg["rata_minggu"] > 0].copy()
    mg["kurang_rel"] = mg["kurang"] / mg["rata_minggu"]

    baris = []
    for j, g in mg.groupby("jenis"):
        q = float(np.quantile(g["kurang_rel"], TARGET_KECUKUPAN, method="higher"))
        baris.append({"jenis": j, "model": model_jenis[j], "deret": g.groupby(KUNCI).ngroups,
                      "pengamatan": len(g),
                      "minggu_kurang_%": round(100 * (g["kurang"] > 0).mean(), 1),
                      "cadangan_mentah": max(q, 0.0),
                      "cakupan_%": round(100 * (g["kurang_rel"] <= q).mean(), 1)})
    pengaman = pd.DataFrame(baris)
    pengaman["cadangan_dipakai"] = np.where(
        pengaman["jenis"] == "Putus-putus",
        pengaman["cadangan_mentah"].clip(upper=MAKS_CADANGAN_PUTUS), pengaman["cadangan_mentah"])

    rata_deret = mg.groupby(KUNCI)["rata_minggu"].first().rename("rata_pakai_minggu_bt").reset_index()
    kebutuhan = kebutuhan.merge(rata_deret, on=KUNCI, how="left", validate="one_to_one")
    kebutuhan["rata_pakai_minggu_bt"] = kebutuhan["rata_pakai_minggu_bt"].fillna(0.0)
    peta_dipakai = dict(zip(pengaman["jenis"], pengaman["cadangan_dipakai"]))
    peta_mentah = dict(zip(pengaman["jenis"], pengaman["cadangan_mentah"]))
    kebutuhan["cadangan_rel"] = kebutuhan["jenis"].map(peta_dipakai).fillna(0.0)
    kebutuhan["cadangan"] = kebutuhan["cadangan_rel"] * kebutuhan["rata_pakai_minggu_bt"]
    kebutuhan["cadangan_dibatasi"] = (
        (kebutuhan["jenis"] == "Putus-putus")
        & (kebutuhan["jenis"].map(peta_mentah).fillna(0.0) > MAKS_CADANGAN_PUTUS)
        & (kebutuhan["rata_pakai_minggu_bt"] > 0))
    assert (kebutuhan["cadangan"] >= 0).all(), "Ada cadangan minus"

    # ---- 6.3 Stok saat ini ----
    g = gerak.copy()
    g["qty"] = pd.to_numeric(g["qty"]).astype(float)
    waktu_g = pd.to_datetime(g["occurredAt"])
    if waktu_g.dt.tz is None:
        waktu_g = waktu_g.dt.tz_localize(ZONA_DB)
    # Akhir hari data terakhir (WITA) dinyatakan dalam zona waktu database
    batas_stok = pd.Timestamp(tgl_akhir + pd.Timedelta(days=1)).tz_localize(ZONA_LOKAL).tz_convert(ZONA_DB)
    stok_hitung = (g[waktu_g < batas_stok].groupby("ingredientId")["qty"].sum()
                   .rename("stok_hitung").reset_index())
    st = ing.rename(columns={"id": "ingredientId"})[["ingredientId", "currentStock", "minStock"]].copy()
    for kol in ["currentStock", "minStock"]:
        st[kol] = pd.to_numeric(st[kol]).astype(float)
    st = st.merge(stok_hitung, on="ingredientId", how="left")
    st["stok_hitung"] = st["stok_hitung"].fillna(0.0)
    st["selisih"] = st["currentStock"] - st["stok_hitung"]
    st["beda"] = st["selisih"].abs() > TOLERANSI_STOK

    kebutuhan = kebutuhan.merge(st, on="ingredientId", how="left", validate="many_to_one")
    assert kebutuhan[["currentStock", "minStock", "stok_hitung"]].notna().all().all(), "Ada bahan tanpa data stok"
    kebutuhan["stok_awal_mentah"] = (kebutuhan["stok_hitung"] if STOK_SUMBER == "hitung"
                                     else kebutuhan["currentStock"])
    kebutuhan["stok_negatif"] = kebutuhan["stok_awal_mentah"] < 0
    kebutuhan["stok_awal"] = kebutuhan["stok_awal_mentah"].clip(lower=0)

    # ---- 6.4 Faktor susut ----
    kebutuhan = kebutuhan.merge(
        susut[KUNCI + ["faktor_susut", "faktor_pakai", "kejadian"]].rename(columns={"kejadian": "kejadian_buang"}),
        on=KUNCI, how="left", validate="one_to_one")
    kebutuhan["faktor_pakai"] = kebutuhan["faktor_pakai"].fillna(0.0)
    kebutuhan["tambahan_susut"] = kebutuhan["tebakan_7hari"] * kebutuhan["faktor_pakai"]
    assert kebutuhan["faktor_pakai"].between(0, MAKS_FAKTOR_SUSUT + 1e-12).all(), "Faktor susut di luar batas"
    assert (kebutuhan["tambahan_susut"] >= 0).all(), "Ada tambahan susut minus"

    # ---- 6.5 Jumlah yang harus dibeli ----
    k = kebutuhan
    k["stok_minimum"] = k["minStock"] if PAKAI_MINSTOCK else 0.0
    if PENGAMAN_GABUNG == "maks":
        k["penyangga"] = np.maximum(k["cadangan"], k["stok_minimum"])
    else:
        k["penyangga"] = k["cadangan"] + k["stok_minimum"]
    k["kebutuhan_total"] = k["tebakan_7hari"] + k["tambahan_susut"] + k["penyangga"]
    k["jumlah_beli_mentah"] = (k["kebutuhan_total"] - k["stok_awal"]).clip(lower=0)
    k["kelipatan"] = k["satuan"].map(KELIPATAN_BELI).fillna(1).astype(float)
    k["jumlah_beli"] = np.ceil(np.round(k["jumlah_beli_mentah"] / k["kelipatan"], 6)) * k["kelipatan"]

    tanpa_jual = k["jenis"] == "Tanpa penjualan"
    k.loc[tanpa_jual, ["jumlah_beli_mentah", "jumlah_beli"]] = 0.0
    k["perkiraan_stok_akhir"] = k["stok_awal"] + k["jumlah_beli"] - k["tebakan_7hari"] - k["tambahan_susut"]
    k["stok_cukup_hari"] = np.where(k["tebakan_7hari"] > 0, k["stok_awal"] / (k["tebakan_7hari"] / horizon), np.nan)
    k["status"] = np.select([tanpa_jual, k["jumlah_beli"] > 0],
                            ["Tidak dibeli (tanpa penjualan)", "Beli"], default="Stok cukup")

    assert len(k) == n_deret and k.groupby(KUNCI).ngroups == n_deret, "Jumlah deret berubah"
    assert k[["jumlah_beli", "kebutuhan_total", "stok_awal"]].notna().all().all(), "Ada angka kosong"
    assert (k["jumlah_beli"] >= 0).all(), "Ada jumlah beli minus"
    assert (k["jumlah_beli"] >= k["jumlah_beli_mentah"] - 1e-9).all(), "Pembulatan menurunkan jumlah"
    assert ((k["jumlah_beli"] - k["jumlah_beli_mentah"]) < k["kelipatan"] + 1e-9).all(), "Pembulatan terlalu besar"
    assert (k.loc[tanpa_jual, "jumlah_beli"] == 0).all(), "Bahan tanpa penjualan ikut dibeli"
    sudah_cukup = (k["stok_awal"] >= k["kebutuhan_total"]) & ~tanpa_jual
    assert (k.loc[sudah_cukup, "jumlah_beli"] == 0).all(), "Stok sudah cukup tetapi tetap dibeli"

    # ---- 6.6 Penandaan ----
    def gabung_alasan(tabel):
        return tabel.apply(lambda r: "; ".join(r.index[r.to_numpy(dtype=bool)]), axis=1)

    perlu = pd.DataFrame(index=k.index)
    perlu["Tebakan melenceng dari minggu lalu"] = (k["rasio"] > BATAS_RASIO_ATAS) | (k["rasio"] < BATAS_RASIO_BAWAH)
    perlu["Stok negatif"] = k["stok_negatif"]
    perlu["Stok hitungan beda dari currentStock"] = k["beda"]
    info_tanda = pd.DataFrame(index=k.index)
    info_tanda["Kelompok Putus-putus (tebakan indikatif)"] = k["jenis"] == "Putus-putus"
    info_tanda["Cadangan dibatasi"] = k["cadangan_dibatasi"]
    info_tanda["Tanpa penjualan (tidak dibeli)"] = tanpa_jual
    k["alasan_cek"] = gabung_alasan(perlu)
    k["perlu_cek"] = k["alasan_cek"] != ""
    k["catatan_info"] = gabung_alasan(info_tanda)

    # ---- 6.7 Tabel hasil ----
    kolom_hasil = [
        "cabang", "ingredientId", "bahan", "satuan", "jenis", "model",
        "tebakan_7hari", "tambahan_susut", "cadangan", "kebutuhan_total",
        "stok_minimum", "penyangga", "stok_awal", "jumlah_beli_mentah", "jumlah_beli",
        "perkiraan_stok_akhir", "stok_cukup_hari", "status", "perlu_cek", "alasan_cek", "catatan_info",
        "pakai_7hari_terakhir", "rasio", "faktor_pakai", "cadangan_rel", "stok_hitung", "currentStock",
    ]
    hasil_beli = k[kolom_hasil].copy()
    hasil_beli["target_kecukupan"] = TARGET_KECUKUPAN
    hasil_beli["tanggal_mulai"] = periode[0]
    hasil_beli["tanggal_selesai"] = periode[-1]
    hasil_beli = hasil_beli.sort_values(["cabang", "ingredientId"]).reset_index(drop=True)
    pengaman = pengaman.assign(target_kecukupan=TARGET_KECUKUPAN, maks_cadangan_putus=MAKS_CADANGAN_PUTUS)

    log(f"Bahan perlu dicek: {int(k['perlu_cek'].sum())} dari {len(k)} "
        f"| stok negatif (dianggap 0): {int(k['stok_negatif'].sum())} "
        f"| stok hitungan beda dari currentStock: {int(k['beda'].sum())}")
    return hasil_beli, pengaman


# ======================================================================================
# Bagian 7: menyusun tabel dan menulis ke Neon
# ======================================================================================
KOLOM_TUJUAN = {
    "forecast_run": {
        "run_id": "uuid", "run_at": "timestamp", "data_start": "date", "data_end": "date",
        "horizon_days": "integer", "model_note": "text",
    },
    "forecast_item": {
        "item_id": "bigint", "run_id": "uuid", "branch": "text", "ingredient_id": "integer",
        "ingredient_name": "text", "base_unit": "text", "model_used": "text",
        "target_start": "date", "target_end": "date", "forecast_qty": "numeric",
        "safety_stock": "numeric", "current_stock": "numeric", "buy_qty": "numeric", "status": "text",
    },
    "forecast_backtest": {
        "run_id": "uuid", "branch": "text", "ingredient_id": "integer", "model": "text",
        "mae": "numeric", "rmse": "numeric", "wape": "numeric", "bias": "numeric",
    },
    "forecast_snapshot": {
        "snapshot_id": "bigint", "run_id": "uuid", "snapshot_type": "text",
        "branch": "text", "payload": "jsonb",
    },
}


def bersih(x):
    """Mengubah nilai pandas dan numpy menjadi tipe biasa. NaN dan NaT menjadi None."""
    if isinstance(x, dict):
        return {str(k): bersih(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [bersih(v) for v in x]
    if x is None or x is pd.NaT or x is pd.NA:
        return None
    if isinstance(x, pd.Timestamp):
        return x.date()
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return float(x) if np.isfinite(x) else None
    return x


def json_aman(obj):
    """JSON yang valid: tanpa NaN, tanggal menjadi teks YYYY-MM-DD."""
    return json.dumps(bersih(obj), ensure_ascii=False, allow_nan=False, default=lambda d: d.isoformat())


def hitung_sidik(tabel, target_, mulai_, selesai_):
    r = tabel.sort_values(KUNCI)
    isi = "|".join(
        f"{c}:{i}:{round(float(t), 3) + 0.0:.3f}:{round(float(b), 3) + 0.0:.3f}:{s}"
        for c, i, t, b, s in zip(r["cabang"], r["ingredientId"], r["tebakan_7hari"], r["jumlah_beli"], r["status"]))
    return hashlib.sha256(f"{target_:.4f}|{mulai_}|{selesai_}|{isi}".encode("utf-8")).hexdigest()[:12]


def susun_tabel(m, hb, pengaman, data_start, data_end):
    prd, bt, rng, mdl = m["prediksi"], m["bt"], m["ringkasan"], m["pilihan"]
    n_lipatan = m["n_lipatan"]
    mulai = hb["tanggal_mulai"].iloc[0].date()
    selesai = hb["tanggal_selesai"].iloc[0].date()
    horizon = int(prd["tanggal"].nunique())
    target = float(hb["target_kecukupan"].iloc[0])
    n_deret = prd.groupby(KUNCI).ngroups

    # ---- Pemeriksaan kelengkapan (belum ada yang ditulis) ----
    assert not hb.duplicated(KUNCI).any(), "Ada deret ganda di rekomendasi_belanja"
    assert len(hb) == n_deret, "Jumlah deret rekomendasi berbeda dari tebakan"
    assert pd.Timestamp(mulai) == pd.Timestamp(data_end) + pd.Timedelta(days=1), "Tebakan tidak dimulai sehari setelah data terakhir"
    assert (pd.Timestamp(selesai) - pd.Timestamp(mulai)).days + 1 == horizon, "Panjang periode berbeda dari jumlah hari tebakan"
    assert set(hb["status"]) <= {"Beli", "Stok cukup", "Tidak dibeli (tanpa penjualan)"}, "Ada status yang tidak dikenal"
    assert (hb["jenis"].map(m["model_per_jenis"]) == hb["model"]).all(), "Model di rekomendasi berbeda dari model terpilih"

    parameter = {
        "MIN_KEJADIAN_REJECT": MIN_KEJADIAN_REJECT, "MAKS_FAKTOR_SUSUT": MAKS_FAKTOR_SUSUT,
        "MIN_LATIH": MIN_LATIH, "JENDELA_WMA": JENDELA_WMA, "TOLERANSI_SERI": TOLERANSI_SERI,
        "MAKS_CADANGAN_PUTUS": MAKS_CADANGAN_PUTUS, "PAKAI_MINSTOCK": PAKAI_MINSTOCK,
        "PENGAMAN_GABUNG": PENGAMAN_GABUNG, "STOK_SUMBER": STOK_SUMBER,
        "TOLERANSI_STOK": TOLERANSI_STOK, "KELIPATAN_BELI": KELIPATAN_BELI,
        "TARGET_KECUKUPAN": target, "HORIZON": horizon,
    }
    sidik = hitung_sidik(hb, target, mulai, selesai)
    catatan_run = (f"TARGET_KECUKUPAN={target:.2f}; model per kelompok: "
                   + ", ".join(f"{j}={mm}" for j, mm in m["model_per_jenis"].items())
                   + f"; {n_lipatan} lipatan backtest; sidik={sidik}")

    run = {"data_start": data_start, "data_end": data_end, "horizon_days": horizon, "model_note": catatan_run}

    item = pd.DataFrame({
        "branch": hb["cabang"],
        "ingredient_id": hb["ingredientId"].astype(int),
        "ingredient_name": hb["bahan"],
        "base_unit": hb["satuan"],
        "model_used": hb["model"],
        "target_start": hb["tanggal_mulai"].dt.date,
        "target_end": hb["tanggal_selesai"].dt.date,
        "forecast_qty": hb["tebakan_7hari"].astype(float).round(4),
        "safety_stock": hb["penyangga"].astype(float).round(4),
        "current_stock": hb["stok_awal"].astype(float).round(4),
        "buy_qty": hb["jumlah_beli"].astype(float).round(4),
        "status": hb["status"],
    }).reset_index(drop=True)

    # ---- forecast_backtest (rumus sama dengan 5.4) ----
    kunci_bt = ["cabang", "ingredientId", "jenis", "model"]
    mg = (bt.groupby(kunci_bt + ["lipatan"], as_index=False)
            .agg(aktual=("aktual", "sum"), tebakan=("tebakan", "sum")))
    mg["selisih"] = mg["tebakan"] - mg["aktual"]
    mg["abs_selisih"] = mg["selisih"].abs()
    mg["kuadrat"] = mg["selisih"] ** 2
    nilai = (mg.groupby(kunci_bt, as_index=False)
               .agg(aktual=("aktual", "sum"), selisih=("selisih", "sum"), abs_selisih=("abs_selisih", "sum"),
                    mae=("abs_selisih", "mean"), mse=("kuadrat", "mean")))
    n_kombinasi = len(nilai)
    n_tak_dinilai = int((nilai["aktual"] <= 0).sum())
    nilai = nilai[nilai["aktual"] > 0].copy()
    nilai["rmse"] = np.sqrt(nilai["mse"])
    nilai["wape"] = nilai["abs_selisih"] / nilai["aktual"]
    nilai["bias"] = nilai["selisih"] / nilai["aktual"]
    backtest = pd.DataFrame({
        "branch": nilai["cabang"], "ingredient_id": nilai["ingredientId"].astype(int), "model": nilai["model"],
        "mae": nilai["mae"].round(6), "rmse": nilai["rmse"].round(6),
        "wape": nilai["wape"].round(6), "bias": nilai["bias"].round(6),
    }).sort_values(["branch", "ingredient_id", "model"]).reset_index(drop=True)

    # Median WAPE per kelompok dan model harus sama dengan ringkasan 5.4
    med = nilai.groupby(["jenis", "model"])["wape"].median().rename("wape_median_baru").reset_index()
    banding = med.merge(rng[["jenis", "model", "wape_median"]], on=["jenis", "model"], how="outer", indicator=True)
    sama = (banding["_merge"] == "both") & np.isclose(banding["wape_median_baru"], banding["wape_median"], atol=1e-9)
    assert sama.all(), "WAPE median per kelompok berbeda dari ringkasan backtest"

    # ---- forecast_snapshot ----
    kolom_detail = [c for c in hb.columns if c not in ("tanggal_mulai", "tanggal_selesai")]
    cabang_list = sorted(hb["cabang"].unique())
    isi = [
        ("parameter", None, {"parameter": parameter, "data_start": data_start, "data_end": data_end,
                             "target_start": mulai, "target_end": selesai, "horizon_days": horizon,
                             "jumlah_deret": n_deret, "lipatan_backtest": n_lipatan, "sidik": sidik}),
        ("model_terpilih", None, mdl.to_dict("records")),
        ("stok_pengaman", None, pengaman.to_dict("records")),
    ]
    for cb in cabang_list:
        isi.append(("rekomendasi_detail", cb, hb[hb["cabang"] == cb][kolom_detail].to_dict("records")))
    for cb in cabang_list:
        harian_cab = (prd[prd["cabang"] == cb].sort_values(["ingredientId", "tanggal"])
                      [["ingredientId", "bahan", "tanggal", "prediksi"]]
                      .assign(prediksi=lambda d: d["prediksi"].astype(float).round(4)))
        isi.append(("tebakan_harian", cb, harian_cab.to_dict("records")))
    snapshot = pd.DataFrame({"snapshot_type": [s[0] for s in isi], "branch": [s[1] for s in isi],
                             "payload": [json_aman(s[2]) for s in isi]})

    # ---- Pemeriksaan sebelum menulis ----
    assert len(item) == len(hb) == n_deret, "Jumlah baris item tidak sama dengan jumlah deret"
    assert not item.duplicated(["branch", "ingredient_id"]).any(), "Ada baris item ganda"
    assert item.notna().all().all(), "Ada nilai kosong di forecast_item"
    assert len(backtest) == n_kombinasi - n_tak_dinilai, "Jumlah baris backtest tidak sesuai"
    assert not backtest.duplicated(["branch", "ingredient_id", "model"]).any(), "Ada baris backtest ganda"
    assert np.isfinite(backtest[["mae", "rmse", "wape", "bias"]].to_numpy(dtype=float)).all(), \
        "Ada nilai kosong atau tak hingga di forecast_backtest"
    assert set(zip(backtest["branch"], backtest["ingredient_id"])) <= set(zip(item["branch"], item["ingredient_id"])), \
        "Ada deret backtest yang tidak ada di forecast_item"
    assert len(snapshot) == 3 + 2 * len(cabang_list)
    assert all(json.loads(p) is not None for p in snapshot["payload"]), "Payload snapshot bukan JSON yang valid"

    return {"run": run, "item": item, "backtest": backtest, "snapshot": snapshot, "sidik": sidik,
            "data_start": data_start, "data_end": data_end, "mulai": mulai, "selesai": selesai,
            "horizon": horizon, "total_beli": float(item["buy_qty"].sum()),
            "beli_per_cabang": item.groupby("branch")["buy_qty"].sum().to_dict()}


def cek_struktur_tujuan(dst):
    """7.1: pastikan tabel tujuan ada dan tipe kolomnya sesuai."""
    q = text("SELECT table_name, column_name, data_type FROM information_schema.columns "
             "WHERE table_schema = :skema AND table_name = ANY(:tabel)")
    with dst.connect() as conn:
        kolom_db = pd.read_sql(q, conn, params={"skema": SKEMA, "tabel": list(KOLOM_TUJUAN)})
    tipe_db = {(r.table_name, r.column_name): r.data_type for r in kolom_db.itertuples()}
    masalah = []
    for tabel, kolom in KOLOM_TUJUAN.items():
        for nama, tipe in kolom.items():
            ada = tipe_db.get((tabel, nama))
            if ada is None:
                masalah.append(f"{tabel}.{nama} (tidak ada)")
            elif not ada.startswith(tipe):
                masalah.append(f"{tabel}.{nama} (tipe {ada}, diharapkan {tipe})")
    if masalah:
        raise RuntimeError("Struktur tabel tujuan berbeda dari yang diharapkan: " + "; ".join(masalah))
    log("Struktur tabel tujuan cocok.")


def tulis_ke_neon(dst, t, paksa_run_baru=False):
    """7.4: satu transaksi. Commit jika semua cocok, rollback jika ada error. Mengembalikan (run_id, status)."""
    item, backtest, snapshot = t["item"], t["backtest"], t["snapshot"]
    sql_hitung = text(f"""
        SELECT (SELECT COUNT(*) FROM {SKEMA}.forecast_run)      AS n_run,
               (SELECT COUNT(*) FROM {SKEMA}.forecast_item)     AS n_item,
               (SELECT COUNT(*) FROM {SKEMA}.forecast_backtest) AS n_backtest,
               (SELECT COUNT(*) FROM {SKEMA}.forecast_snapshot) AS n_snapshot""")
    sql_hitung_run = text(f"""
        SELECT (SELECT COUNT(*) FROM {SKEMA}.forecast_item WHERE run_id = CAST(:r AS uuid))                AS n_item,
               (SELECT COALESCE(SUM(buy_qty), 0) FROM {SKEMA}.forecast_item WHERE run_id = CAST(:r AS uuid)) AS total_beli,
               (SELECT COUNT(*) FROM {SKEMA}.forecast_backtest WHERE run_id = CAST(:r AS uuid))            AS n_backtest,
               (SELECT COUNT(*) FROM {SKEMA}.forecast_snapshot WHERE run_id = CAST(:r AS uuid))            AS n_snapshot""")
    sql_duplikat = text(f"""
        SELECT run_id, run_at FROM {SKEMA}.forecast_run
        WHERE data_start = :ds AND data_end = :de AND horizon_days = :h AND model_note LIKE :pola
        ORDER BY run_at, run_id""")
    sql_run = text(f"""
        INSERT INTO {SKEMA}.forecast_run (run_id, data_start, data_end, horizon_days, model_note)
        VALUES (CAST(:run_id AS uuid), :data_start, :data_end, :horizon_days, :model_note)""")
    sql_item = text(f"""
        INSERT INTO {SKEMA}.forecast_item
            (run_id, branch, ingredient_id, ingredient_name, base_unit, model_used,
             target_start, target_end, forecast_qty, safety_stock, current_stock, buy_qty, status)
        VALUES
            (CAST(:run_id AS uuid), :branch, :ingredient_id, :ingredient_name, :base_unit, :model_used,
             :target_start, :target_end, :forecast_qty, :safety_stock, :current_stock, :buy_qty, :status)""")
    sql_backtest = text(f"""
        INSERT INTO {SKEMA}.forecast_backtest (run_id, branch, ingredient_id, model, mae, rmse, wape, bias)
        VALUES (CAST(:run_id AS uuid), :branch, :ingredient_id, :model, :mae, :rmse, :wape, :bias)""")
    sql_snapshot = text(f"""
        INSERT INTO {SKEMA}.forecast_snapshot (run_id, snapshot_type, branch, payload)
        VALUES (CAST(:run_id AS uuid), :snapshot_type, :branch, CAST(:payload AS jsonb))""")

    def rekaman(tabel, run_id_):
        return [{**{k: bersih(v) for k, v in baris.items()}, "run_id": run_id_} for baris in tabel.to_dict("records")]

    pola = f"%sidik={t['sidik']}%"
    harapan = (1, len(item), len(backtest), len(snapshot))
    try:
        with dst.begin() as conn:
            sebelum = conn.execute(sql_hitung).one()
            ada_run = conn.execute(sql_duplikat, {"ds": t["data_start"], "de": t["data_end"],
                                                  "h": t["horizon"], "pola": pola}).all()
            if ada_run and not paksa_run_baru:
                run_id = str(ada_run[0].run_id)
                cek = conn.execute(sql_hitung_run, {"r": run_id}).one()
                lengkap = (cek.n_item == len(item) and cek.n_backtest == len(backtest)
                           and cek.n_snapshot == len(snapshot)
                           and np.isclose(float(cek.total_beli), t["total_beli"], rtol=0, atol=1e-6))
                if not lengkap:
                    log("PERHATIAN: run identik yang ada tidak lengkap. Jalankan lagi dengan --paksa-run-baru.")
                return run_id, "sudah ada"

            run_id = str(uuid.uuid4())
            conn.execute(sql_run, {"run_id": run_id, **{k: bersih(v) for k, v in t["run"].items()}})
            conn.execute(sql_item, rekaman(item, run_id))
            conn.execute(sql_backtest, rekaman(backtest, run_id))
            conn.execute(sql_snapshot, rekaman(snapshot, run_id))

            # Hitung ulang sebelum transaksi selesai. Jika tidak cocok, error ini membatalkan semuanya.
            sesudah = conn.execute(sql_hitung).one()
            cek = conn.execute(sql_hitung_run, {"r": run_id}).one()
            bertambah = (sesudah.n_run - sebelum.n_run, sesudah.n_item - sebelum.n_item,
                         sesudah.n_backtest - sebelum.n_backtest, sesudah.n_snapshot - sebelum.n_snapshot)
            if bertambah != harapan:
                raise RuntimeError(f"Baris yang bertambah {bertambah} berbeda dari yang diharapkan {harapan}")
            if (cek.n_item, cek.n_backtest, cek.n_snapshot) != harapan[1:]:
                raise RuntimeError("Jumlah baris run ini di database tidak sesuai")
            if not np.isclose(float(cek.total_beli), t["total_beli"], rtol=0, atol=1e-6):
                raise RuntimeError(f"Total buy_qty di database {cek.total_beli} berbeda dari {t['total_beli']}")
    except Exception:
        log("PENULISAN GAGAL. Transaksi dibatalkan, jadi tidak ada data setengah masuk.")
        raise
    return run_id, "baru"


def verifikasi_baca_ulang(dst, run_id, t):
    """7.5 (ringkas): baca ulang dari Neon dan cocokkan total beli per cabang."""
    with dst.connect() as conn:
        db = pd.read_sql(text(
            f"SELECT branch, SUM(buy_qty) AS total_beli FROM {SKEMA}.forecast_item "
            f"WHERE run_id = CAST(:r AS uuid) GROUP BY branch"), conn, params={"r": run_id})
    db_cab = {r.branch: float(r.total_beli) for r in db.itertuples()}
    cocok = (set(db_cab) == set(t["beli_per_cabang"])
             and all(np.isclose(db_cab[c], t["beli_per_cabang"][c], rtol=0, atol=1e-3) for c in db_cab))
    assert cocok, f"Total beli per cabang di database {db_cab} berbeda dari hitungan {t['beli_per_cabang']}"
    log("Baca ulang dari Neon cocok. Total beli per cabang:", {c: round(v, 3) for c, v in db_cab.items()})


# ======================================================================================
# Orkestrasi
# ======================================================================================
def hitung_forecast(mov, ing, cab, rej, gerak, terakhir_db):
    """Bagian 4 sampai 6: dari data mentah ke tabel rekomendasi belanja (tanpa menyentuh database)."""
    harian = siapkan_harian(mov, ing, cab, terakhir_db)
    susut = hitung_susut(rej, harian)
    m = modelkan(harian)
    hb, pengaman = hitung_rekomendasi(m, susut, ing, gerak)
    data_start = harian["tanggal"].min().date()
    data_end = harian["tanggal"].max().date()
    return m, hb, pengaman, data_start, data_end


def jalankan_forecast(dry_run=False, paksa_run_baru=False):
    src, dst = buat_koneksi()
    mov, rej, gerak, ing, cab, terakhir = tarik_data(src)
    m, hb, pengaman, data_start, data_end = hitung_forecast(mov, ing, cab, rej, gerak, terakhir)
    t = susun_tabel(m, hb, pengaman, data_start, data_end)

    log(f"Data: {data_start} sampai {data_end} | tebakan: {t['mulai']} sampai {t['selesai']} ({t['horizon']} hari)")
    log(f"Baris: item {len(t['item'])}, backtest {len(t['backtest'])}, snapshot {len(t['snapshot'])}")
    log("Status belanja per cabang:")
    log(pd.crosstab(t["item"]["branch"], t["item"]["status"], margins=True, margins_name="Total").to_string())
    log(f"Total buy_qty: {t['total_beli']:.3f} | per cabang: "
        + str({c: round(v, 3) for c, v in t['beli_per_cabang'].items()}))

    if dry_run:
        log("--dry-run: tidak ada yang ditulis ke Neon.")
        return None

    cek_struktur_tujuan(dst)
    run_id, status = tulis_ke_neon(dst, t, paksa_run_baru)
    if status == "baru":
        log(f"Run baru disimpan. run_id = {run_id}")
    else:
        log(f"Run identik sudah ada. run_id = {run_id}. Tidak ada yang ditulis.")
    verifikasi_baca_ulang(dst, run_id, t)
    return run_id


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Pipeline forecasting stok SW Game")
    ap.add_argument("--dry-run", action="store_true", help="hitung dan periksa saja, tidak menulis ke Neon")
    ap.add_argument("--paksa-run-baru", action="store_true",
                    help="buat run baru walau run dengan isi identik sudah ada")
    args = ap.parse_args()
    jalankan_forecast(dry_run=args.dry_run, paksa_run_baru=args.paksa_run_baru)
