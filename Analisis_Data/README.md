# Analisis Data Stok dan Penjualan SW Game

Notebook ini menganalisis data operasional F&B dan stok bahan baku SW Game untuk periode **1 Agustus sampai 31 Oktober 2026**, mencakup dua cabang: **Bedugul** dan **Nangka**. Data diambil langsung dari database PostgreSQL (Neon) hasil migrasi dari pencatatan manual di spreadsheet.

Hasil analisis disimpan ke database sebagai _snapshot_ agar dapat dibaca oleh aplikasi Dashboard dan dibandingkan antarperiode. Panduan membaca hasil tersebut ada di [PANDUAN_HASIL_ANALISIS.md](PANDUAN_HASIL_ANALISIS.md).

---

## Latar Belakang

SW Game mencatat pesanan F&B dan stok bahan baku secara manual tanpa pemotongan stok otomatis. Akibatnya:

- Stok opname memakan waktu hingga 3 jam setiap kali dilakukan.
- Selisih antara stok fisik dan stok sistem sering terjadi.
- Selisih tersebut diduga menjadi penyebab potongan gaji staf sebesar Rp50.000 sampai Rp200.000 per bulan.
- Pencatatan manual berisiko membuat pesanan terlewat pada jam ramai.

Analisis ini menjadi dasar fitur Data Science pada aplikasi, yaitu **rekonsiliasi stok opname** dan **deteksi selisih stok**.

---

## Pertanyaan Bisnis

| No  | Pertanyaan                                                              | Fokus                                                       |
| --- | ----------------------------------------------------------------------- | ----------------------------------------------------------- |
| 1   | Bagaimana performa penjualan dan revenue F&B pada masing-masing cabang? | Revenue, jumlah transaksi, kontribusi cabang                |
| 2   | Menu apa yang memiliki performa penjualan tertinggi dan terendah?       | Porsi terjual, revenue per menu, menu tanpa transaksi       |
| 3   | Bagaimana pola transaksi berdasarkan hari dan jam operasional?          | Distribusi transaksi per hari dan per jam                   |
| 4   | Bagaimana pola pemakaian dan kebutuhan bahan baku?                      | Pemakaian dari resep (BOM), cakupan stok, kekurangan 7 hari |
| 5   | Seberapa besar perbedaan stok sistem dan stok fisik hasil stock opname? | Jumlah item berselisih, nilai rupiah selisih, arah selisih  |

---

## Sumber Data

Notebook membaca **12 tabel** dari skema `public` pada database sumber:

| Kelompok       | Tabel                                                    |
| -------------- | -------------------------------------------------------- |
| Penjualan      | `Branch`, `Sale`, `SaleItem`                             |
| Menu dan resep | `Menu`, `RecipeItem` (BOM), `Ingredient`                 |
| Stok           | `StockIn`, `StockInItem`, `StockReject`, `StockMovement` |
| Stock opname   | `StockOpname`, `StockOpnameItem`                         |

Jumlah data pada saat analisis dijalankan:

- Tabel terbesar: `StockMovement` (21.863 baris), `SaleItem` (16.131 baris), `Sale` (7.521 baris).
- Tabel master: `Menu` (126 baris), `RecipeItem` (142 baris), `Ingredient` (98 baris).

---

## Struktur Proyek

Notebook mengambil file `pipeline_analysis.py` dengan path relatif dari folder `Analisis_Data`, yaitu `../Dashboard_Analisis/src/pipeline/`. Struktur berikut sudah sesuai dengan path tersebut:

```
Cleaning/                               ← root repository
├── .vscode/
├── Analisis_Data/                      ← folder kerja (jalankan Jupyter dari sini)
│   ├── .venv/                          ← virtual environment (dibuat saat instalasi)
│   ├── .env                            ← dibuat dari .env.example
│   ├── .env.example                    ← contoh konfigurasi environment
│   ├── analisis-data-sw-game.ipynb     ← notebook analisis
│   └── requirements.txt                ← daftar library Python
├── Cleaning/
├── Dashboard_Analisis/
│   └── src/
│       └── pipeline/
│           └── pipeline_analysis.py    ← dipanggil notebook
├── Database/
├── ETL/
└── .gitignore
```

> **Catatan:** `pipeline_analysis.py` berisi fungsi pembersihan, perhitungan, dan validasi yang dipanggil notebook. File ini **tidak termasuk** dalam unggahan ini dan harus tersedia di `Dashboard_Analisis/src/pipeline/` agar notebook dapat berjalan.

---

## Prasyarat

- Python **3.11** atau lebih baru (disarankan)
- Akses ke database PostgreSQL (Neon) sumber dan, jika dipisah, database analisis
- Jupyter (sudah termasuk dalam `requirements.txt`)

---

## Instalasi

### 1. Buat virtual environment

> Folder `.venv` sudah ada di `Analisis_Data`. Jika ingin memakainya, cukup aktifkan (langkah aktivasi di bawah) dan lewati langkah pembuatan. Buat ulang hanya jika `.venv` rusak.

Windows:

```bash
cd Analisis_Data
python -m venv .venv
.venv\Scripts\activate
```

macOS / Linux:

```bash
cd Analisis_Data
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Instal dependensi

```bash
pip install -r requirements.txt
```

Library utama yang digunakan:

| Library                         | Fungsi                               |
| ------------------------------- | ------------------------------------ |
| `pandas`, `numpy`               | Pengolahan dan perhitungan data      |
| `sqlalchemy`, `psycopg2-binary` | Koneksi dan query ke PostgreSQL      |
| `python-dotenv`                 | Membaca konfigurasi dari file `.env` |
| `matplotlib`                    | Visualisasi                          |
| `jupyterlab`, `ipykernel`       | Menjalankan notebook                 |

### 3. Siapkan file `.env`

Salin `.env.example` menjadi `.env` di folder `Analisis_Data` (folder yang sama dengan notebook), lalu isi nilainya:

Windows:

```bash
copy .env.example .env
```

macOS / Linux:

```bash
cp .env.example .env
```

---

## Konfigurasi Environment

| Variabel                | Wajib | Keterangan                                                                                                                                            |
| ----------------------- | :---: | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `SOURCE_DATABASE_URL`   |  Ya   | URL PostgreSQL untuk membaca data sumber. Format: `postgresql://USER:PASS@HOST:PORT/DB?sslmode=require`                                               |
| `ANALYSIS_DATABASE_URL` | Tidak | URL PostgreSQL untuk menyimpan hasil. Jika kosong, notebook memakai `SOURCE_DATABASE_URL`. Harus diawali `postgresql://` atau `postgresql+psycopg://` |
| `ANALYSIS_SCHEMA`       | Tidak | Nama schema tempat hasil disimpan. Default `analytics`. Hanya boleh huruf kecil, angka, dan garis bawah, maksimal 41 karakter                         |
| `ANALYSIS_LABEL`        | Tidak | Label untuk mengenali snapshot, misalnya `Analisis Okt 2026`. Dipotong maksimal 80 karakter                                                           |
| `DATA_VERSION`          | Tidak | Saat ini **tidak dibaca** oleh notebook. Versi data dihitung otomatis dari isi data (fingerprint) dan disimpan di kolom `dataVersion`                 |

> **Keamanan:** file `.env` berisi kredensial database. Tambahkan `.env` ke `.gitignore` dan jangan membagikannya.

---

## Cara Menjalankan

1. Aktifkan virtual environment, lalu jalankan Jupyter dari folder `Analisis_Data`:
   ```bash
   jupyter lab
   ```
2. Buka `analisis-data-sw-game.ipynb`.
3. Pilih menu **Run → Run All Cells**, atau jalankan sel satu per satu dari atas.
4. Pastikan sel terakhir menampilkan pesan berikut:
   ```
   Seluruh N pemeriksaan hasil ekspor lulus (analisis ID X).
   ```

> Notebook membaca `.env` dari **folder kerja aktif**, jadi jalankan Jupyter dari folder yang berisi `.env`.

---

## Alur Analisis

Notebook disusun dalam tahapan berikut:

1. **Menentukan pertanyaan bisnis.** Lima pertanyaan disusun dengan kerangka SMART (_Specific, Measurable, Achievable, Relevant, Time-bound_).
2. **Koneksi database.** Membaca URL dari `.env` dan menguji koneksi dengan `SELECT 1`.
3. **Data wrangling.**
   - _Gathering_: membaca 12 tabel ke dalam DataFrame.
   - _Assessing_: memeriksa tipe data, missing values, duplikasi, distribusi kategori, dan konsistensi nama menu dan bahan.
   - _Cleaning_: menghapus kolom yang seluruhnya kosong, memfilter data di luar periode, memperbaiki tipe tanggal, menghitung harga pokok per satuan dasar, dan menandai menu tanpa resep serta stok sistem nol atau negatif.
4. **Validasi sebelum EDA.** Memastikan data bersih konsisten dengan sumber, termasuk resep (BOM), cabang pada opname, dan zona waktu WITA.
5. **Exploratory Data Analysis (EDA).** Analisis per pertanyaan bisnis, dilengkapi tabel dan grafik.
6. **Visualisasi dan penjelasan.** Grafik per pertanyaan dengan insight tertulis.
7. **Validasi ketepatan hasil.** Empat jenis pemeriksaan:
   - Konsistensi antarhasil (misalnya revenue per cabang harus sama dengan total revenue menu).
   - Audit rumus pada DataFrame.
   - Hitung ulang angka utama dengan SQL langsung ke database sumber.
   - Kesesuaian hasil ekspor dengan data yang tersimpan.
8. **Ekspor ke database.** Menyimpan hasil sebagai snapshot JSON (lihat bagian berikutnya).

Notebook berhenti dengan pesan kesalahan jika ada pemeriksaan validasi yang gagal.

---

## Output yang Dihasilkan

Setiap kali notebook dijalankan, data berikut ditulis ke database pada schema `ANALYSIS_SCHEMA`:

| Tabel          | Isi                                                                                                      |
| -------------- | -------------------------------------------------------------------------------------------------------- |
| `AnalysisRun`  | Satu baris per run. Kolom `result` (JSONB) berisi seluruh hasil analisis, metadata, dan detail transaksi |
| `pipeline_run` | Riwayat eksekusi pipeline (status `RUNNING`, `SUCCESS`, atau `FAILED`)                                   |
| `audit_log`    | Jejak aktivitas, misalnya `RUN_START` dan `RUN_SUCCESS`                                                  |

Tabel dibuat otomatis jika belum ada. Panduan lengkap cara membaca dan memakai hasil tersedia di [PANDUAN_HASIL_ANALISIS.md](PANDUAN_HASIL_ANALISIS.md).

---

## Ringkasan Temuan Utama

| Pertanyaan | Temuan                                                                                                                     |
| ---------- | -------------------------------------------------------------------------------------------------------------------------- |
| 1          | Revenue F&B sebesar Rp145,70 juta dari 7.521 transaksi. Nangka menyumbang 57,44%, terutama dari jumlah transaksi (+31,3%). |
| 2          | MI TELOR, MI DOUBLE TELOR, dan AQUA menjadi penyumbang revenue terbesar. Terdapat 14 menu aktif tanpa transaksi.           |
| 3          | Minggu paling ramai (91,0 transaksi per hari) dan Rabu paling sepi (71,3). Nangka memuncak pukul 23.00.                    |
| 4          | Mi goreng, telur, dan kentang memiliki pemakaian terbesar. Di Bedugul, empat bahan berada di bawah stok minimum.           |
| 5          | 74,4% item opname berselisih, didominasi selisih kurang.                                                                   |

**Temuan utama:** masalah SW Game lebih terkait **akurasi pencatatan stok** daripada penjualan. Penjualan relatif stabil, tetapi stok sistem di Nangka belum dapat sepenuhnya dipercaya.

Rekomendasi lengkap ada di bagian _Kesimpulan dan Rekomendasi_ dalam notebook.

---

## Keterbatasan

- Data hanya mencakup **tiga bulan**, sehingga pola musiman dan tren jangka panjang belum dapat dipastikan.
- Pemakaian bahan dihitung dari **resep (BOM)**, bukan pemakaian riil. Stok sistem merupakan rekonstruksi dari ledger dan belum tentu sama dengan saldo fisik.
- Data transaksi tidak mencatat pesanan yang gagal atau tertunda, sehingga dampak pesanan terlewat belum dapat diukur langsung.
- Bon pegawai (665 transaksi) tercatat sebagai revenue, tetapi status pelunasannya belum terlihat.

---

## Pemecahan Masalah

| Pesan Error                                                     | Penyebab dan Solusi                                                                                                      |
| --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `SOURCE_DATABASE_URL tidak ditemukan di file .env`              | Nama variabel salah atau `.env` belum berisi nilai. Periksa penulisan dan pastikan tidak ada spasi di sekitar tanda `=`. |
| `File .env tidak ditemukan di: ...`                             | Jupyter dijalankan dari folder lain. Jalankan `jupyter lab` dari folder yang berisi `.env`.                              |
| `File tidak ditemukan: ...pipeline_analysis.py`                 | Struktur folder belum sesuai. Lihat bagian _Struktur Proyek_. Pastikan Jupyter dijalankan dari `Analisis_Data`.          |
| `URL database analisis harus menggunakan PostgreSQL.`           | URL tidak diawali `postgresql://`.                                                                                       |
| `Nama schema hanya boleh huruf kecil, angka, dan garis bawah.`  | Ubah `ANALYSIS_SCHEMA` sesuai aturan penamaan.                                                                           |
| `Periode pipeline tidak sama dengan periode analisis notebook.` | Periode di pipeline dan notebook tidak cocok. Periksa `PERIOD_START` dan `PERIOD_END`.                                   |
| `Tidak ada transaksi pada periode ...`                          | Data pada periode tersebut kosong. Periksa koneksi database sumber.                                                      |
| `AssertionError: Hasil ekspor tidak sama ...`                   | Data yang tersimpan berbeda dengan hasil notebook. Periksa tabel `pipeline_run` dan `audit_log`.                         |
| Path `..\Dashboard_Analisis\...` tidak ditemukan di macOS/Linux | Path memakai format Windows. Ubah menjadi `Path("../Dashboard_Analisis/src/pipeline/pipeline_analysis.py")`.             |
