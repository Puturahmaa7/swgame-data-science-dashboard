# SW Game Bali | Data & Analytics

Repository ini berisi seluruh alur pengolahan data operasional **SW Game Bali** (cabang **Bedugul** dan **Nangka**): dari pembersihan catatan penjualan manual di Excel, pemuatan ke database PostgreSQL, analisis data, sampai dashboard untuk Owner dan tim operasional.

Link Dashboard Aalisis: https://sw-game-business-analytics-dashboard.streamlit.app/

## Latar Belakang

SW Game mencatat pesanan F&B dan stok bahan baku secara manual, tanpa pemotongan stok otomatis. Dampaknya:

- Stok opname memakan waktu hingga 3 jam setiap kali dilakukan.
- Selisih antara stok fisik dan stok sistem sering terjadi.
- Selisih tersebut diduga menjadi penyebab potongan gaji staf sebesar Rp50.000 sampai Rp200.000 per bulan.
- Pencatatan manual berisiko membuat pesanan terlewat pada jam ramai.

Repository ini menjadi dasar fitur **rekonsiliasi stok opname** dan **deteksi selisih stok**.

## Alur Data

```
┌────────────┐   ┌────────────┐   ┌──────────────────┐   ┌────────────────────┐   ┌──────────────────────┐
│  Cleaning  │──▶│    ETL     │──▶│    PostgreSQL    │──▶│   Analisis_Data    │──▶│  Dashboard_Analisis  │
│ RAW Excel  │   │ Prisma +   │   │  (schema public) │   │ Notebook + pipeline│   │  Streamlit           │
│ → CLEAN    │   │ TypeScript │   │                  │   │ → snapshot JSONB   │   │                      │
└────────────┘   └────────────┘   └──────────────────┘   └─────────┬──────────┘   └──────────▲───────────┘
                                                                   │  schema analytics       │
                                                                   └─────────────────────────┘
```

1. **Cleaning** merapikan file Excel harian (RAW) menjadi file CLEAN dan membuat log temuan yang perlu dicek manual.
2. **ETL** memuat master data, transaksi penjualan, mutasi stok, dan stock opname ke PostgreSQL.
3. **Analisis_Data** membaca data dari database, memvalidasi, menganalisis, lalu menyimpan hasilnya sebagai *snapshot* di schema `analytics`.
4. **Dashboard_Analisis** menampilkan snapshot tersebut dan bisa menjalankan analisis baru dari tombol *Perbarui data*.

## Isi Repository

| Folder | Fungsi | Teknologi | Dokumentasi |
| --- | --- | --- | --- |
| [`Cleaning/`](Cleaning) | Membersihkan file RAW transaksi harian SW 1 dan SW 2 menjadi file CLEAN, plus file LOG temuan | Python, openpyxl | [README](Cleaning/README.md) |
| [`ETL/`](ETL) | Inisialisasi database, seed master data, import penjualan dan stock opname | Node.js, TypeScript, Prisma | [README](ETL/README.md) |
| [`Analisis_Data/`](Analisis_Data) | Notebook analisis lima pertanyaan bisnis dan penyimpanan snapshot hasil | Python, pandas, Jupyter | [README](Analisis_Data/README.md), [Panduan hasil analisis](Analisis_Data/PANDUAN_HASIL_ANALISIS.md) |
| [`Dashboard_Analisis/`](Dashboard_Analisis) | Dashboard analitik 9 halaman dan pipeline analisis | Python, Streamlit, SQLAlchemy | [README](Dashboard_Analisis/README.md) |
| [`Database/`](Database) | Ekspor database: CSV per tabel, dump `.sql` dan `.dump`, serta kamus data | PostgreSQL | [data-dictionary.md](Database/data-dictionary.md) |

## Struktur Repository

```
Cleaning/                               ← root repository
├── .vscode/
├── Analisis_Data/                      ← notebook analisis (jalankan Jupyter dari sini)
│   ├── analisis-data-sw-game.ipynb
│   ├── PANDUAN_HASIL_ANALISIS.md
│   ├── requirements.txt
│   └── .env.example
├── Cleaning/                           ← script pembersihan Excel
│   ├── sw_transform.py
│   ├── prices.json
│   └── Output/                         ← hasil CLEAN dan LOG (dibuat otomatis)
├── Dashboard_Analisis/                 ← aplikasi Streamlit
│   ├── dashboard.py
│   ├── pages/
│   └── src/pipeline/pipeline_analysis.py   ← juga dipanggil oleh notebook
├── Database/                           ← ekspor database (CSV, dump, kamus data)
├── ETL/                                ← Prisma, seed, dan import
│   ├── prisma/
│   ├── src/{import,seed,output}/
│   └── .env.example
└── .gitignore
```

> Notebook di `Analisis_Data` memanggil `../Dashboard_Analisis/src/pipeline/pipeline_analysis.py` dengan path relatif. Jangan mengubah nama atau posisi kedua folder tersebut tanpa menyesuaikan path di notebook.

## Prasyarat

- **Python 3.11+** (Cleaning cukup Python 3.8+)
- **Node.js** dan npm (untuk ETL)
- **PostgreSQL**, misalnya Neon, dengan akses koneksi ke database tujuan

## Urutan Menjalankan

Setiap langkah dijalankan dari foldernya masing-masing. Detail dan opsi lengkap ada di README tiap folder.

### 1. Cleaning: RAW Excel menjadi CLEAN

```bash
cd Cleaning
pip install openpyxl
python sw_transform.py SW_1_AGUSTUS.xlsx SW_1_AGUSTUS_CLEAN.xlsx
python sw_transform.py SW_2_AGUSTUS.xlsx SW_2_AGUSTUS_CLEAN.xlsx
```

Hasil ada di `Cleaning/Output/`. Buka file `_CLEAN_LOG.xlsx`, mulai dari prioritas **TINGGI**, lalu perbaiki manual di file CLEAN sebelum diimpor. Nama file harus berawalan `SW_1` atau `SW_2`.

### 2. ETL: muat data ke database

```bash
cd ETL
npm install
cp .env.example .env                  # isi DATABASE_URL
npx prisma generate
npx prisma migrate deploy
npx tsx src/seed/seed.ts              # master data

# Import penjualan, jalankan dry run dulu. Sesuaikan path ke file CLEAN.
npx tsx src/import/import-sales.ts "../Cleaning/Output/SW_1_AGUSTUS_CLEAN.xlsx" --dry-run
npx tsx src/import/import-sales.ts "../Cleaning/Output/SW_1_AGUSTUS_CLEAN.xlsx"

# Stock opname, wajib setelah semua penjualan terimpor
npx tsx src/seed/seed-stock-opname.ts --branch-map="1:CBG1,2:CBG2"           # dry run
npx tsx src/seed/seed-stock-opname.ts --branch-map="1:CBG1,2:CBG2" --apply
```

Urutannya penting: master data, lalu penjualan, lalu stock opname.

### 3. Analisis_Data: notebook (opsional)

```bash
cd Analisis_Data
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # isi SOURCE_DATABASE_URL
jupyter lab
```

Buka `analisis-data-sw-game.ipynb`, pilih **Run All Cells**, dan pastikan sel terakhir menampilkan pesan bahwa seluruh pemeriksaan hasil ekspor lulus.

### 4. Dashboard_Analisis: jalankan dashboard

```bash
cd Dashboard_Analisis
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                                  # isi SOURCE_DATABASE_URL dan ANALYSIS_DATABASE_URL
streamlit run dashboard.py
```

Jika database analisis masih kosong, klik **Perbarui data** untuk membuat analisis pertama. Dashboard menjalankan pipeline yang sama dengan notebook, jadi langkah 3 tidak wajib.

## Konfigurasi Environment

Setiap folder punya `.env` sendiri, dibuat dari `.env.example`. File `.env` tidak boleh di-commit.

| Folder | Variabel | Keterangan |
| --- | --- | --- |
| `ETL` | `DATABASE_URL` | Koneksi PostgreSQL untuk Prisma |
| `Analisis_Data` | `SOURCE_DATABASE_URL` | Database sumber (wajib) |
| | `ANALYSIS_DATABASE_URL` | Database penyimpan hasil. Jika kosong, memakai database sumber |
| | `ANALYSIS_SCHEMA` | Schema hasil, bawaan `analytics` |
| | `ANALYSIS_LABEL` | Label snapshot, maksimal 80 karakter |
| `Dashboard_Analisis` | `SOURCE_DATABASE_URL` | Database sumber |
| | `ANALYSIS_DATABASE_URL` | Database analisis |

`DATABASE_URL` pada ETL, dan `SOURCE_DATABASE_URL` pada Analisis_Data dan Dashboard_Analisis, umumnya menunjuk ke database yang sama.

## Model Data Singkat

- **Schema `public`** diisi oleh ETL: `Branch`, `Sale`, `SaleItem`, `Menu`, `RecipeItem`, `Ingredient`, `StockIn`, `StockInItem`, `StockReject`, `StockMovement`, `StockOpname`, `StockOpnameItem`. Ini yang dibaca oleh analisis.
- **Schema `analytics`** diisi oleh pipeline analisis: `AnalysisRun` (snapshot hasil dalam JSONB), `pipeline_run` (riwayat eksekusi), dan `audit_log`.
- Stok dicatat sebagai ledger di `StockMovement` dengan tipe `INITIAL`, `STOCK_IN`, `SALE`, `REJECT`, dan `ADJUSTMENT`.
- Selisih opname: `diff = physicalQty - systemQty`. Nilai negatif berarti stok fisik kurang dari stok sistem.

## Ringkasan Temuan

Analisis periode **1 Agustus sampai 31 Oktober 2026** (7.521 transaksi, revenue Rp145,70 juta) menunjukkan bahwa masalah utama lebih terkait **akurasi pencatatan stok** daripada penjualan. Sebanyak 74,4% item opname berselisih, didominasi selisih kurang, sedangkan penjualan relatif stabil. Rincian dan rekomendasi ada di notebook dan di [panduan hasil analisis](Analisis_Data/PANDUAN_HASIL_ANALISIS.md).

## Catatan Penting

- **Jalankan dry run sebelum import.** Import penjualan dan opname mengubah database.
- **Jangan mengimpor ulang transaksi yang sudah diedit di Excel.** Transaksi tersebut dianggap baru dan penjualan tercatat ganda.
- **Menjalankan ulang `sw_transform.py` menimpa file CLEAN** dengan nama yang sama di `Output/`, termasuk koreksi manual. Simpan salinannya dulu.
- **Opsi `--force` pada `seed-stock-opname.ts` jangan dipakai** untuk saat ini, karena logikanya di kode terbalik (lihat README ETL).
- **Revenue bukan kas masuk.** Bon pegawai tercatat sebagai revenue, tetapi status pelunasannya belum terlihat di data.
- **Stok sistem adalah rekonstruksi dari ledger**, bukan hitungan fisik. Verifikasi dengan hitung fisik sebelum pembelian besar atau keputusan kepegawaian.
- **Data baru tiga bulan**, jadi pola musiman dan tren jangka panjang belum bisa disimpulkan.
- Semua waktu memakai zona **WITA** (`Asia/Makassar`).

## Keamanan dan Git

- File `.env` berisi kredensial database dan sudah diabaikan oleh `.gitignore` di root. Hanya `.env.example` yang ikut repository.
- `.streamlit/secrets.toml`, virtual environment, `node_modules`, dan salinan JSON snapshot pipeline juga diabaikan.
- File Excel RAW dan CLEAN berisi data transaksi dan nama pegawai. Pertimbangkan untuk tidak mengunggahnya ke repository publik. Baris opsional untuk mengabaikannya tersedia (dalam komentar) di `.gitignore`.
- Folder `Database/` berisi ekspor seluruh tabel, termasuk `User.csv`, `WaMessage.csv`, dan `AiLog.csv`. Periksa isinya (misalnya kata sandi ter-hash dan pesan WhatsApp) sebelum repository dibuat publik.
- Jangan membagikan kredensial database di repository publik.
