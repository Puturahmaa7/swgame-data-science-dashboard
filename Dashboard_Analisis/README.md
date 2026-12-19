# SW Game | Business Analytics Dashboard

Dashboard analitik berbasis **Streamlit** untuk memantau performa bisnis F&B SW Game di dua cabang (**Bedugul** dan **Nangka**): penjualan, performa menu, pola waktu transaksi, bahan baku, selisih stock opname, dan perencanaan stok.

Dashboard tidak menghitung apa pun langsung dari data mentah saat halaman dibuka. Data operasional dibaca oleh sebuah **pipeline** (pembersihan, validasi, analisis), hasilnya disimpan sebagai _snapshot_ di database analisis, lalu dashboard hanya menampilkan snapshot tersebut.

Link: https://sw-game-business-analytics-dashboard.streamlit.app/

## Fitur

- **9 halaman analisis** dengan filter cabang, periode, dan riwayat analisis.
- **Insight otomatis** berbentuk kalimat ringkas di setiap halaman.
- **Pembaruan data dari dashboard**: tombol _Perbarui data_ menjalankan pipeline dan menyimpan hasilnya sebagai analisis baru. Analisis lama tidak ditimpa.
- **Deteksi data baru**: saat dashboard dibuka, perubahan pada data sumber dicek, lalu pengguna ditanya apakah ingin menjalankan analisis baru.
- **Validasi data**: pipeline menjalankan pemeriksaan kualitas data. Jika ada pemeriksaan wajib yang gagal, snapshot tidak disimpan.
- **Panduan dan Glosarium** (BOM, HPP, status stok, dan lainnya) tersedia langsung di dashboard.
- **Riwayat analisis**: setiap snapshot bisa dipilih ulang dan dibandingkan.

## Halaman

| Halaman          | Isi                                                                                          |
| ---------------- | -------------------------------------------------------------------------------------------- |
| Ringkasan        | Gambaran umum performa per cabang dan insight utama                                          |
| Penjualan        | Pendapatan, jumlah transaksi, rata-rata per transaksi dan per hari, rincian status transaksi |
| Performa Menu    | Menu teratas dan terendah berdasarkan pendapatan dan porsi, menu aktif tanpa transaksi       |
| Pola Waktu       | Transaksi per hari dan per jam, jam puncak, peta panas                                       |
| Bahan Baku       | Pemakaian bahan, nilai persediaan, status stok, estimasi kebutuhan 7 hari                    |
| Selisih Opname   | Perbandingan stok sistem dan stok fisik, item dengan selisih terbesar                        |
| Perencanaan Stok | Indikasi kebutuhan bahan 7 hari ke depan (bukan purchase order)                              |
| Kualitas Data    | Hasil pemeriksaan validasi dari pipeline (LULUS, PERINGATAN, atau GAGAL)                     |
| Riwayat Analisis | Daftar seluruh snapshot analisis yang tersimpan                                              |

## Arsitektur

```
┌──────────────────┐    baca saja     ┌───────────────────┐   simpan snapshot   ┌─────────────────────┐
│ Database sumber  │ ───────────────▶ │ Pipeline analisis │ ──────────────────▶ │ Database analisis   │
│ (schema public)  │ (READ ONLY)      │ clean → validate  │   (JSONB)           │ (schema analytics)  │
└──────────────────┘                  │ → analyze         │                     └──────────┬──────────┘
                                      └───────────────────┘                                │ baca
                                                                                           ▼
                                                                                ┌─────────────────────┐
                                                                                │ Dashboard Streamlit │
                                                                                └─────────────────────┘
```

- **Database sumber** hanya dibaca (`SET TRANSACTION READ ONLY`). Dashboard tidak pernah menulis ke sana.
- **Database analisis** menyimpan hasil analisis (`AnalysisRun`), riwayat proses pipeline (`pipeline_run`), dan log audit (`audit_log`) di schema `analytics`.
- Kedua koneksi boleh menunjuk ke database yang sama. Jika `ANALYSIS_DATABASE_URL` kosong, dashboard memakai `SOURCE_DATABASE_URL`.

## Teknologi

- Python 3.11+
- Streamlit, pandas, NumPy
- SQLAlchemy 2 dengan driver psycopg 3 (PostgreSQL)
- Altair untuk grafik
- python-dotenv untuk konfigurasi

Versi lengkap ada di `requirements.txt`.

## Struktur Proyek

```
Dashboard_Analisis/
├── dashboard.py              # Titik masuk aplikasi: konfigurasi halaman, navigasi, filter bar
├── pages/                    # Satu file per halaman dashboard
├── requirements.txt
├── .env.example              # Contoh konfigurasi koneksi database
├── .streamlit/
│   └── config.toml           # Tema dan pengaturan tampilan
└── src/
    ├── components/
    │   ├── assets/           # Logo dan teks glosarium
    │   └── ui/               # Komponen tampilan: sidebar, grafik, view tiap halaman, kotak insight
    ├── data/
    │   ├── analysis_config.py       # Pengaturan aplikasi (schema, timeout, jeda retry)
    │   ├── analysis_store.py        # Baca/tulis hasil analisis dan riwayat run
    │   ├── analytics_schema.sql     # DDL schema analytics
    │   ├── database_connection.py   # Pembuatan engine database
    │   ├── initialize_database.py   # Skrip penyiapan schema
    │   ├── streamlit_data.py        # Akses data untuk Streamlit (dengan cache)
    │   └── formatting.py            # Format angka, tanggal, dan waktu WITA
    ├── insights/             # Aturan pembuatan kalimat insight per domain
    └── pipeline/
        ├── pipeline_analysis.py     # Pipeline: bersihkan, validasi, analisis, simpan snapshot
        └── pipeline_runner.py       # Pembungkus untuk dashboard: cek perubahan data, jalankan, catat run
```

## Instalasi

### 1. Siapkan lingkungan

```bash
cd Dashboard_Analisis
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Atur koneksi database

Salin contoh konfigurasi lalu isi dengan URL database Anda:

```bash
cp .env.example .env      # Windows: copy .env.example .env
```

```env
# Database sumber: data operasional SW Game
SOURCE_DATABASE_URL="postgresql://USERNAME:PASSWORD@HOST:PORT/DATABASE?sslmode=require"

# Database analisis: hasil analisis dan riwayat pipeline
ANALYSIS_DATABASE_URL="postgresql://USERNAME:PASSWORD@HOST:PORT/DATABASE?sslmode=require"
```

Catatan:

- Untuk host selain `localhost`, koneksi otomatis memakai `sslmode=require` bila belum ditentukan.
- File `.env` sudah ada di `.gitignore`. Jangan di-commit.
- Opsional: `DEFAULT_WINDOW_MONTHS` (bawaan `3`) mengatur panjang periode analisis otomatis dalam bulan.

Sebagai alternatif `.env`, koneksi dan pengaturan juga bisa dibaca dari `.streamlit/secrets.toml` (misalnya saat deploy):

```toml
[db]
source_url = "postgresql://..."
analytics_url = "postgresql://..."

[analysis]
schema = "analytics"            # huruf kecil, angka, dan garis bawah
run_timeout_minutes = 15        # run yang melewati batas ini dianggap tidak aktif
retry_after_minutes = 30        # jeda sebelum menawarkan pembaruan lagi setelah run gagal
```

Nilai di `secrets.toml` diutamakan dibanding `.env`. File ini juga sudah di-ignore oleh Git.

### 3. Siapkan schema database analisis

Dashboard membuat schema dan tabel yang dibutuhkan secara otomatis saat pertama kali terhubung. Untuk menyiapkannya secara manual:

```bash
python -m src.data.initialize_database
```

### 4. Jalankan dashboard

```bash
streamlit run dashboard.py
```

Buka alamat yang tampil di terminal (biasanya `http://localhost:8501`).

Jika database analisis masih kosong, klik **Perbarui data** untuk menjalankan analisis pertama.

## Cara Kerja Pembaruan Data

1. Saat dashboard dibuka, ciri agregat data sumber (jumlah baris, ID terbesar, total nilai, dan sebagainya) dibandingkan dengan ciri saat analisis terakhir.
2. Jika ada perubahan, dashboard menawarkan **Jalankan analisis baru** atau **Gunakan analisis sebelumnya**.
3. Tombol **Perbarui data** bisa dipakai kapan saja. Periode yang tersedia:
   - **Otomatis**: 3 bulan kalender terakhir sampai tanggal transaksi terbaru.
   - **Satu bulan penuh**.
   - **Rentang tanggal** bebas, plus label opsional (maksimal 80 karakter).
4. Pipeline berjalan dalam lima tahap: memeriksa sumber data, membaca tabel sumber, menentukan periode, membersihkan + memvalidasi + menganalisis, lalu menyimpan hasil.
5. Hanya satu analisis yang boleh berjalan pada satu waktu. Run yang melewati `run_timeout_minutes` ditandai gagal. Jika sebuah run gagal, dashboard tetap menampilkan hasil sebelumnya.

Tabel sumber yang dibaca dari schema `public`: `Branch`, `Sale`, `SaleItem`, `Menu`, `RecipeItem`, `Ingredient`, `StockIn`, `StockInItem`, `StockReject`, `StockMovement`, `StockOpname`, `StockOpnameItem`.

## Menjalankan Pipeline dari Command Line

Pipeline juga bisa dijalankan tanpa dashboard:

```bash
python src/pipeline/pipeline_analysis.py                          # periode otomatis
python src/pipeline/pipeline_analysis.py --month 2026-11          # satu bulan penuh
python src/pipeline/pipeline_analysis.py --start 2026-09-01 --end 2026-11-30
python src/pipeline/pipeline_analysis.py --label "setelah opname"
python src/pipeline/pipeline_analysis.py --dry-run                # hitung tanpa menyimpan
python src/pipeline/pipeline_analysis.py --list                   # daftar snapshot tersimpan
python src/pipeline/pipeline_analysis.py --no-json                # jangan tulis salinan JSON
```

> **Perhatian:** mode CLI membuat koneksi tanpa mengatur schema, sehingga snapshot tersimpan di schema bawaan database (biasanya `public`), bukan `analytics`. Dashboard hanya membaca schema `analytics`, jadi hasil dari CLI tidak akan muncul di dashboard. Untuk hasil yang tampil di dashboard, gunakan tombol **Perbarui data**.

## Validasi Data

Pipeline memeriksa konsistensi data sebelum analisis, misalnya:

- `lineTotal` harus sama dengan `qty × unitPrice`
- tidak ada item penjualan dengan `qty ≤ 0`
- `Sale.total` harus sama dengan jumlah `lineTotal`
- tidak ada transaksi tanpa item
- selisih opname harus sama dengan `physicalQty − systemQty`

Status hasilnya:

| Status         | Arti                                                            |
| -------------- | --------------------------------------------------------------- |
| **LULUS**      | Semua pemeriksaan bersih                                        |
| **PERINGATAN** | Ada temuan pada pemeriksaan non-wajib. Hasil tetap bisa dipakai |
| **GAGAL**      | Ada temuan pada pemeriksaan wajib. Snapshot tidak disimpan      |

Rincian lengkap ditampilkan di halaman **Kualitas Data**.

## Catatan Penting

- Semua waktu memakai zona **WITA** (`Asia/Makassar`).
- Angka pendapatan adalah total nilai transaksi tanpa menyaring status (termasuk `BON_PEGAWAI`), jadi bukan kas yang sudah diterima. Lihat halaman Penjualan untuk rincian per status.
- Halaman Perencanaan Stok berisi perkiraan dari rata-rata pemakaian historis, **bukan purchase order**.
- Nilai bahan tanpa riwayat stok masuk tidak punya HPP, sehingga total rupiahnya adalah batas bawah.

## Pemecahan Masalah

| Gejala                                           | Yang perlu diperiksa                                                                                         |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------ |
| "Dashboard belum dapat terhubung ke database"    | Pastikan `SOURCE_DATABASE_URL` dan `ANALYSIS_DATABASE_URL` di `.env` benar dan database bisa dijangkau       |
| Tombol _Perbarui data_ nonaktif                  | Ada analisis lain yang sedang berjalan. Tunggu selesai, atau lewat dari `run_timeout_minutes`                |
| Validasi wajib gagal                             | Buka pesan galat untuk melihat pemeriksaan mana yang bermasalah, perbaiki data sumber, lalu jalankan ulang   |
| Tidak ada transaksi pada periode                 | Pilih periode yang memuat transaksi, atau gunakan periode otomatis                                           |
| Tawaran pembaruan tidak muncul setelah run gagal | Dashboard menunggu `retry_after_minutes` (bawaan 30 menit). Tombol _Perbarui data_ tetap bisa dipakai manual |
