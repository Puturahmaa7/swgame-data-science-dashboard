"""Halaman Forecasting Stok 7 Hari.

Hanya membaca tabel forecasting.* di Neon memakai role read-only
(DASHBOARD_DATABASE_URL). Tidak ada perhitungan model di sini.
"""
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

st.set_page_config(page_title="Forecasting Stok", page_icon="📦", layout="wide")

# .env lokal ada di folder Dashboard/ (satu tingkat di atas pages/)
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

ZONA = "Asia/Makassar"  # WITA, sama dengan data penjualan
TTL_DETIK = 300  # cache 5 menit supaya Neon tidak dipanggil di setiap klik
STATUS_BELI = "Beli"
NAMA_CABANG = {"CBG1": "Cabang 1 (Bedugul)", "CBG2": "Cabang 2 (Nangka)"}


def nama_cabang(kode):
    return NAMA_CABANG.get(kode, kode)


# ----------------------------------------------------------------------------
# Koneksi dan query
# ----------------------------------------------------------------------------
def _ambil_url():
    """Streamlit Cloud: st.secrets. Lokal: .env."""
    try:
        if "DASHBOARD_DATABASE_URL" in st.secrets:
            return st.secrets["DASHBOARD_DATABASE_URL"]
    except Exception:
        pass
    return os.getenv("DASHBOARD_DATABASE_URL")


@st.cache_resource
def _engine():
    url = _ambil_url()
    if not url:
        return None
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args={"connect_timeout": 20},  # Neon bisa perlu waktu bangun
    )


def _query(sql, params=None):
    eng = _engine()
    if eng is None:
        raise RuntimeError("DASHBOARD_DATABASE_URL belum diisi")
    with eng.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params or {})


def _angka(df, kolom):
    for k in kolom:
        if k in df.columns:
            df[k] = pd.to_numeric(df[k], errors="coerce")
    return df


@st.cache_data(ttl=TTL_DETIK)
def muat_item(run_id):
    df = _query(
        """
        SELECT branch, ingredient_id, ingredient_name, base_unit, model_used,
               target_start, target_end, forecast_qty, safety_stock,
               current_stock, buy_qty, status
        FROM forecasting.forecast_item
        WHERE run_id = CAST(:r AS uuid)
        """,
        {"r": run_id},
    )
    return _angka(df, ["forecast_qty", "safety_stock", "current_stock", "buy_qty"])


@st.cache_data(ttl=TTL_DETIK)
def muat_daftar_run():
    """Daftar run terbaru beserta periode prediksinya (untuk filter periode)."""
    return _query(
        """
        SELECT r.run_id::text AS run_id, r.run_at, r.data_end,
               MIN(i.target_start) AS mulai, MAX(i.target_end) AS akhir
        FROM forecasting.forecast_run r
        JOIN forecasting.forecast_item i ON i.run_id = r.run_id
        GROUP BY r.run_id, r.run_at, r.data_end
        ORDER BY r.run_at DESC
        LIMIT 30
        """
    )


@st.cache_data(ttl=TTL_DETIK)
def muat_snapshot(run_id, tipe):
    return _query(
        """
        SELECT branch, payload
        FROM forecasting.forecast_snapshot
        WHERE run_id = CAST(:r AS uuid) AND snapshot_type = :t
        """,
        {"r": run_id, "t": tipe},
    )


# ----------------------------------------------------------------------------
# Pembantu tampilan
# ----------------------------------------------------------------------------
def rp(x):
    """Angka dengan titik ribuan gaya Indonesia."""
    if pd.isna(x):
        return "-"
    return f"{x:,.0f}".replace(",", ".")


def tanggal(x):
    return pd.to_datetime(x).strftime("%d %b %Y")


def _payload_ke_tabel(payload):
    """Ubah payload JSON snapshot menjadi DataFrame (bentuk payload dicoba beberapa cara)."""
    if isinstance(payload, str):
        payload = json.loads(payload)
    if isinstance(payload, list):
        return pd.json_normalize(payload)
    if isinstance(payload, dict):
        for v in payload.values():  # {"data": [ {...}, {...} ]}
            if isinstance(v, list) and v and isinstance(v[0], dict):
                return pd.json_normalize(v)
        try:  # {"bahan": {"2026-11-01": 3, ...}, ...}
            return pd.DataFrame(payload)
        except Exception:
            return pd.json_normalize(payload)
    return pd.DataFrame()


def _cari_kolom(df, kata):
    for k in df.columns:
        if any(s in str(k).lower() for s in kata):
            return k
    return None


def _harian_long(df):
    """Kembalikan tabel panjang (tanggal, bahan, qty) atau None kalau bentuknya tak dikenali."""
    if df is None or df.empty:
        return None
    k_bahan = _cari_kolom(df, ["ingredient_name", "nama", "bahan", "ingredient"])
    k_tgl = _cari_kolom(df, ["tanggal", "date", "tgl"])
    k_qty = _cari_kolom(df, ["tebakan", "prediksi", "forecast", "pred", "qty", "nilai", "yhat"])
    if k_bahan and k_tgl and k_qty:  # bentuk panjang
        out = df[[k_tgl, k_bahan, k_qty]].copy()
        out.columns = ["tanggal", "bahan", "qty"]
        out["tanggal"] = pd.to_datetime(out["tanggal"], errors="coerce")
        out["qty"] = pd.to_numeric(out["qty"], errors="coerce")
        return out.dropna(subset=["tanggal"])
    if k_bahan:  # bentuk lebar: satu kolom per tanggal
        kol_tgl = []
        for k in df.columns:
            if k == k_bahan:
                continue
            if pd.notna(pd.to_datetime(str(k), errors="coerce")):
                kol_tgl.append(k)
        if len(kol_tgl) >= 2:
            out = df.melt(id_vars=[k_bahan], value_vars=kol_tgl,
                          var_name="tanggal", value_name="qty")
            out = out.rename(columns={k_bahan: "bahan"})
            out["tanggal"] = pd.to_datetime(out["tanggal"], errors="coerce")
            out["qty"] = pd.to_numeric(out["qty"], errors="coerce")
            return out.dropna(subset=["tanggal"])
    return None


# ----------------------------------------------------------------------------
# Muat data dan filter periode
# ----------------------------------------------------------------------------
st.title("📦 Forecasting Stok 7 Hari")

try:
    runs = muat_daftar_run()
except Exception as e:
    st.error(
        "Tidak bisa membaca database. Cek DASHBOARD_DATABASE_URL "
        f"(.env untuk lokal, Secrets untuk Streamlit Cloud). Jenis error: {type(e).__name__}"
    )
    st.stop()

if runs.empty:
    st.warning("Belum ada hasil forecast di database. Jalankan pipeline.py dulu.")
    st.stop()

label = [f"{tanggal(m)} – {tanggal(k)}" for m, k in zip(runs["mulai"], runs["akhir"])]
for i, teks in enumerate(label):  # periode kembar (run ulang): bedakan dengan waktu hitung
    if label.count(teks) > 1:
        waktu = pd.to_datetime(runs["run_at"].iloc[i])
        waktu = waktu.tz_convert(ZONA) if waktu.tzinfo else waktu
        label[i] = f"{teks} (dihitung {waktu.strftime('%d/%m %H:%M')})"

pilihan = st.selectbox("Periode prediksi", range(len(runs)), format_func=lambda i: label[i])
run = runs.iloc[pilihan]
run_id = run["run_id"]

try:
    item = muat_item(run_id)
except Exception as e:
    st.error(f"Gagal membaca hasil forecast. Jenis error: {type(e).__name__}")
    st.stop()

if item.empty:
    st.warning("Periode ini tidak punya baris hasil.")
    st.stop()

mulai = pd.to_datetime(run["mulai"])
akhir = pd.to_datetime(run["akhir"])
st.caption(
    f"Periode prediksi **{tanggal(mulai)} – {tanggal(akhir)}** · "
    f"Data penjualan sampai **{tanggal(run['data_end'])}**"
)

cabang_list = sorted(item["branch"].dropna().unique())

# ----------------------------------------------------------------------------
# Ringkasan per cabang
# ----------------------------------------------------------------------------
kolom = st.columns(len(cabang_list))
for kol, cbg in zip(kolom, cabang_list):
    d = item[item["branch"] == cbg]
    beli = d[d["status"] == STATUS_BELI]
    with kol.container(border=True):
        st.metric(f"{nama_cabang(cbg)}: bahan perlu dibeli", f"{len(beli)} dari {len(d)}")
        per_unit = beli.groupby("base_unit")["buy_qty"].sum()
        st.caption(
            "Total beli: " + (" · ".join(f"{rp(v)} {u}" for u, v in per_unit.items()) or "-")
        )

tab_belanja, tab_harian = st.tabs(["Daftar belanja", "Prediksi harian"])

# ----------------------------------------------------------------------------
# Tab 1: Daftar belanja
# ----------------------------------------------------------------------------
with tab_belanja:
    c1, c2, c3 = st.columns([1, 2, 2])
    pilih_cabang = c1.selectbox(
        "Cabang", ["Semua"] + cabang_list, key="b_cabang",
        format_func=lambda c: c if c == "Semua" else nama_cabang(c),
    )
    semua_status = sorted(item["status"].dropna().unique())
    pilih_status = c2.multiselect(
        "Status",
        semua_status,
        default=[STATUS_BELI] if STATUS_BELI in semua_status else semua_status,
    )
    cari = c3.text_input("Cari bahan", placeholder="ketik sebagian nama bahan")

    d = item.copy()
    if pilih_cabang != "Semua":
        d = d[d["branch"] == pilih_cabang]
    if pilih_status:
        d = d[d["status"].isin(pilih_status)]
    if cari:
        d = d[d["ingredient_name"].str.contains(cari, case=False, na=False)]
    d = d.sort_values(["branch", "buy_qty"], ascending=[True, False])

    tampil = d[["branch", "ingredient_name", "base_unit", "forecast_qty",
                "safety_stock", "current_stock", "buy_qty", "status"]].rename(
        columns={
            "branch": "Cabang",
            "ingredient_name": "Bahan",
            "base_unit": "Satuan",
            "forecast_qty": "Prediksi 7 hari",
            "safety_stock": "Stok pengaman",
            "current_stock": "Stok saat ini",
            "buy_qty": "Jumlah beli",
            "status": "Status",
        }
    )
    tampil["Cabang"] = tampil["Cabang"].map(nama_cabang)
    st.dataframe(
        tampil,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Prediksi 7 hari": st.column_config.NumberColumn(format="%.1f"),
            "Stok pengaman": st.column_config.NumberColumn(format="%.1f"),
            "Stok saat ini": st.column_config.NumberColumn(format="%.1f"),
            "Jumlah beli": st.column_config.NumberColumn(format="%.0f"),
        },
    )
    st.caption(
        f"{len(tampil)} baris. Stok saat ini dihitung dari riwayat pergerakan stok; "
        "stok negatif dianggap 0. Jumlah beli sudah dibulatkan ke kelipatan satuan."
    )
    st.download_button(
        "Unduh tabel (CSV)",
        tampil.to_csv(index=False).encode("utf-8"),
        file_name=f"daftar_belanja_{mulai.date()}.csv",
        mime="text/csv",
    )

# ----------------------------------------------------------------------------
# Tab 2: Prediksi harian
# ----------------------------------------------------------------------------
with tab_harian:
    try:
        snap = muat_snapshot(run_id, "tebakan_harian")
    except Exception as e:
        snap = pd.DataFrame()
        st.error(f"Gagal membaca prediksi harian. Jenis error: {type(e).__name__}")

    if snap.empty:
        st.info("Prediksi harian belum tersedia untuk run ini.")
    else:
        cab = st.selectbox("Cabang", cabang_list, key="h_cabang", format_func=nama_cabang)
        baris = snap[snap["branch"] == cab]
        if baris.empty:
            st.info(f"Tidak ada prediksi harian untuk {nama_cabang(cab)}.")
        else:
            payload = baris.iloc[0]["payload"]
            try:
                mentah = _payload_ke_tabel(payload)
                long = _harian_long(mentah)
            except Exception:
                mentah, long = None, None

            if long is None or long.empty:
                st.warning(
                    "Bentuk data prediksi harian belum dikenali oleh halaman ini, "
                    "jadi ditampilkan apa adanya."
                )
                with st.expander("Isi payload"):
                    st.json(payload if not isinstance(payload, str) else json.loads(payload))
            else:
                bahan = sorted(long["bahan"].dropna().unique())
                pilih = st.selectbox("Bahan", bahan)
                satu = long[long["bahan"] == pilih].sort_values("tanggal")
                grafik = satu.assign(
                    Hari=satu["tanggal"].dt.strftime("%a %d/%m")
                ).set_index("Hari")["qty"]
                st.bar_chart(grafik)
                lebar = (
                    long.assign(Tanggal=long["tanggal"].dt.strftime("%d/%m"))
                    .pivot_table(index="bahan", columns="Tanggal", values="qty", aggfunc="sum")
                )
                lebar = lebar[sorted(lebar.columns, key=lambda s: (s[3:], s[:2]))]
                lebar["Total"] = lebar.sum(axis=1)
                st.write("Semua bahan:")
                st.dataframe(lebar.round(1), use_container_width=True)
