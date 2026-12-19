# SW Forecasting

Memprediksi kebutuhan bahan baku **7 hari ke depan** untuk tiap cabang SW Game (CBG1 dan CBG2), lalu menghitung **rekomendasi belanja** per bahan. Hasilnya disimpan ke Neon (schema `forecasting`) supaya bisa dibaca dashboard.

Ada dua cara menjalankannya, dengan hasil yang sama:

- **Notebook** (`forecasting-stok-sw-game.ipynb`): menjelaskan dan membuktikan tiap keputusan, dipakai sebagai dokumentasi dan bahan laporan.
- **Pipeline** (`pipeline.py`): isi notebook yang sama tanpa penjelasan dan tampilan tabel, dipakai untuk menjalankan ulang secara rutin.

## Isi folder

```
Forecasting/
├── forecasting-stok-sw-game.ipynb   # notebook lengkap (Bagian 1 sampai 7)
├── pipeline.py                      # pipeline: tarik data, hitung, simpan ke Neon
├── setup_schema.sql                 # SQL pembuat schema dan tabel forecasting (dijalankan sekali)
├── requirements.txt                 # daftar library Python
├── .env.example                     # contoh isi .env (tanpa password)
├── .env                             # URL database asli (tidak ikut GitHub)
├── .gitignore                       # daftar file yang tidak ikut GitHub
├── README.md                        # dokumen ini
├── data/                            # cache notebook, dibuat otomatis (tidak ikut GitHub)
└── .venv/                           # virtual environment lokal (tidak ikut GitHub)
```

`.env`, `data/`, dan `.venv/` hanya ada di komputer masing-masing. Pastikan ketiganya tercantum di `.gitignore`.

## Persiapan

1. Python 3.9 atau lebih baru.
2. Buat virtual environment, aktifkan, lalu install dependensi:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Windows (PowerShell)
   pip install -r requirements.txt
   ```

   Library yang dipakai pipeline: `numpy`, `pandas`, `statsmodels`, `sqlalchemy`, driver PostgreSQL (`psycopg2-binary`), dan `python-dotenv`. Khusus notebook ditambah `matplotlib`, `pyarrow` (untuk cache parquet), dan `ipykernel` (kernel Jupyter).

3. Salin `.env.example` menjadi `.env` di folder ini (atau di folder induknya), lalu isi dua URL:

   ```
   SOURCE_DATABASE_URL=postgresql://...
   ANALYSIS_DATABASE_URL=postgresql://...
   ```

   | Variabel                | Dipakai untuk                                     | Hak akses                                    |
   | ----------------------- | ------------------------------------------------- | -------------------------------------------- |
   | `SOURCE_DATABASE_URL`   | Mengambil data transaksi (schema `public`)        | Baca saja                                    |
   | `ANALYSIS_DATABASE_URL` | Menyimpan hasil forecast (schema `forecasting`)   | Baca dan tulis                               |

   **Jangan commit `.env` dan jangan mencetak isi URL**, karena output notebook ikut tersimpan. Dashboard memakai URL baca saja yang terpisah, bukan `ANALYSIS_DATABASE_URL`.

4. Siapkan schema `forecasting` di database analisis (cukup sekali): jalankan `setup_schema.sql` di SQL Editor Neon. Empat tabel yang harus ada: `forecast_run`, `forecast_item`, `forecast_backtest`, `forecast_snapshot`. Pipeline dan notebook memeriksa struktur ini sebelum menulis, dan berhenti dengan pesan jelas jika berbeda.

## Cara menjalankan

### Pipeline

Jalankan dari dalam folder `Forecasting/` supaya `.env` terbaca:

```bash
python pipeline.py --dry-run         # hitung dan periksa saja, tidak menulis ke Neon
python pipeline.py                   # hitung lalu simpan ke Neon
python pipeline.py --paksa-run-baru  # buat run baru walau isinya identik dengan run lama
```

Urutan yang disarankan: `--dry-run` dulu, cocokkan angka totalnya, baru jalankan tanpa opsi.

Tanda pipeline berhasil di akhir output:

- `Struktur tabel tujuan cocok.`
- `Run baru disimpan. run_id = ...` (atau `Run identik sudah ada` jika datanya belum berubah)
- `Baca ulang dari Neon cocok. Total beli per cabang: {...}`

### Notebook

Buka `forecasting-stok-sw-game.ipynb`, lalu **Run All** dari atas ke bawah. Jalankan sel secara berurutan.

Saklar `AMBIL_ULANG` di sel 3.3 bernilai awal `"otomatis"`: notebook membandingkan jumlah baris di cache dengan Neon dan menarik ulang sendiri jika ada data baru. Saat data baru masuk, cukup Run All tanpa mengubah kode.

| Nilai AMBIL_ULANG | Perilaku                                                                  |
| ----------------- | ------------------------------------------------------------------------- |
| `"otomatis"`      | Tarik ulang hanya jika Neon punya baris baru                              |
| `True`            | Selalu tarik ulang dari Neon                                              |
| `False`           | Selalu pakai cache, berhenti dengan pesan "cache basi" jika Neon berbeda  |

### Beda notebook dan pipeline

| Hal                  | Notebook                         | Pipeline                         |
| -------------------- | -------------------------------- | -------------------------------- |
| Pengambilan data     | Cache lokal di `data/`           | Selalu dari Neon, tanpa cache    |
| Hasil antar langkah  | File `data/*.parquet`            | Lewat memori                     |
| Penjelasan dan tabel | Ada                              | Tidak ada                        |
| Hasil di Neon        | Sama                             | Sama                             |

## Cara kerja forecasting

### 1. Data

- Yang dimodelkan hanya penjualan (`StockMovement` bertipe `SALE`), karena yang diprediksi adalah kebutuhan bahan akibat penjualan. `qty` penjualan bernilai negatif, jadi pemakaian = `-qty`.
- Tanggal memakai zona waktu **WITA** (`Asia/Makassar`), sama dengan `businessDate` sistem.
- Hari yang belum lengkap dibuang. Kelengkapan dinilai dari catatan stok terakhir di data, bukan dari jam komputer.
- Hari tanpa transaksi diisi **0**, sehingga tiap deret (cabang x bahan) punya tanggal yang lengkap.

### 2. Faktor susut (REJECT)

Bahan yang dibuang (rusak, busuk, kedaluwarsa) bukan permintaan pelanggan, jadi tidak ikut dimodelkan. Sebagai gantinya dihitung faktor susut per bahan = jumlah dibuang / total pemakaian. Faktor dipakai hanya jika ada minimal **3 kejadian**, dan dibatasi maksimal **10%**.

### 3. Kelompok deret

| Kelompok            | Aturan (persen hari bernilai 0) |
| ------------------- | ------------------------------- |
| `Teratur`           | di bawah 20%                    |
| `Cukup sering nol`  | 20% sampai 50%                  |
| `Putus-putus`       | di atas 50%                     |
| `Tanpa penjualan`   | tidak pernah terjual, tebakan 0 |

### 4. Model dan backtest

Model kandidat, dari yang paling sederhana: `Naif musiman`, `WMA` (14 hari terakhir), `SES`, `Holt-Winters`. Kelompok `Putus-putus` tidak memakai Holt-Winters.

Backtest bergulir: data latih awal minimal 35 hari, tiap lipatan menguji 7 hari berikutnya, dihitung mundur dari akhir data supaya lipatan terakhir menguji pekan terakhir. Model yang gagal atau menghasilkan nilai tidak valid diganti naif musiman, dan tebakan minus dipotong menjadi 0.

### 5. Pemilihan model per kelompok

Model dipilih per kelompok dari **median WAPE**. Jika selisihnya kurang dari 5% dari yang terbaik, dipilih yang paling sederhana. Model hanya dipakai jika benar-benar lebih baik dari naif musiman.

### 6. Rekomendasi belanja

Untuk tiap bahan:

```
kebutuhan_total = tebakan 7 hari + tambahan susut + penyangga
jumlah_beli     = pembulatan ke atas dari (kebutuhan_total - stok_awal), minimal 0
```

- **Penyangga** = yang lebih besar antara cadangan dan `minStock`. Cadangan dihitung dari galat backtest pada target kecukupan **90%**, dalam persen terhadap pemakaian mingguan rata-rata per kelompok. Untuk `Putus-putus`, cadangan dibatasi maksimal 1 kali pemakaian mingguan.
- **Stok awal** dihitung dari seluruh `StockMovement` sampai akhir hari data terakhir. Stok negatif dianggap 0 dan ditandai.
- **Pembulatan:** `PCS` ke 1, `GRAM` ke 100, satuan lain ke 1. Bahan `Tanpa penjualan` tidak dibeli.

| Status                           | Arti                               |
| -------------------------------- | ---------------------------------- |
| `Beli`                           | Jumlah beli lebih dari 0           |
| `Stok cukup`                     | Stok awal sudah memenuhi kebutuhan |
| `Tidak dibeli (tanpa penjualan)` | Bahan tidak pernah terjual         |

Bahan ditandai **perlu dicek** (`perlu_cek`) jika tebakannya lebih dari 2 kali atau kurang dari 0,5 kali pemakaian minggu lalu, jika stoknya negatif, atau jika stok hitungan berbeda dari `currentStock`. Kelompok `Putus-putus` hanya diberi catatan bahwa tebakannya indikatif (kasar).

## Hasil di Neon

Setiap run menulis ke empat tabel di schema `forecasting`, semuanya terhubung lewat `run_id`:

| Tabel               | Isi                                                                                                                                             |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| `forecast_run`      | `run_id`, `run_at`, `data_start`, `data_end`, `horizon_days`, `model_note` (berisi sidik isi run)                                                |
| `forecast_item`     | Per cabang dan bahan: `forecast_qty`, `safety_stock`, `current_stock`, `buy_qty`, `status`, `model_used`, `target_start`, `target_end`           |
| `forecast_backtest` | Per cabang, bahan, dan model: `mae`, `rmse`, `wape`, `bias`                                                                                     |
| `forecast_snapshot` | Detail dalam JSON: `parameter`, `model_terpilih`, `stok_pengaman`, serta `rekomendasi_detail` dan `tebakan_harian` per cabang                    |

Dashboard selalu memakai run terbaru:

```sql
SELECT * FROM forecasting.forecast_item
WHERE run_id = (SELECT run_id FROM forecasting.forecast_run ORDER BY run_at DESC LIMIT 1);
```

### Run identik tidak ditulis dua kali

Tiap run punya **sidik** (hash dari periode, target kecukupan, tebakan, jumlah beli, dan status per bahan) yang disimpan di `model_note`. Jika run dengan sidik yang sama sudah ada, tidak ada baris baru yang ditulis. Penulisan memakai satu transaksi: jika ada yang tidak cocok, semuanya dibatalkan, jadi tidak ada data setengah masuk.

## Hasil acuan

Angka berikut dari data Agustus sampai Oktober 2026. Saat data bertambah, angkanya ikut berubah.

| Hal                       | Nilai                                                                    |
| ------------------------- | ------------------------------------------------------------------------ |
| Deret                     | 98 (49 bahan per cabang)                                                 |
| Periode tebakan           | 1 sampai 7 November 2026                                                 |
| Model terpilih            | Teratur: SES, Cukup sering nol: WMA, Putus-putus: Naif musiman           |
| Baris backtest            | 279                                                                      |
| Total beli CBG1 / CBG2    | 6.306 / 10.813                                                           |
| Status CBG1               | 28 Beli, 16 Stok cukup, 5 Tidak dibeli                                   |
| Status CBG2               | 33 Beli, 6 Stok cukup, 10 Tidak dibeli                                   |

Kelompok `Putus-putus` memiliki WAPE median sekitar 91%, jadi tebakannya kasar dan sebaiknya dibaca sebagai indikasi.

## Alur kerja yang disarankan

1. Pastikan data terbaru sudah masuk ke database sumber.
2. Jalankan `python pipeline.py --dry-run` dan periksa ringkasan di terminal, terutama jumlah bahan yang perlu dicek dan stok negatif.
3. Jalankan `python pipeline.py` untuk menyimpan hasilnya.
4. Buka dashboard dan cocokkan angkanya dengan total beli di terminal.

Untuk pembaruan rutin, cukup jalankan pipeline sekali seminggu (misalnya awal minggu).

## Pengaturan di dalam script

Semua angka yang bisa disetel ada di bagian **Parameter** di bagian atas `pipeline.py` (dan di sel parameter notebook).

| Konstanta                     | Nilai awal            | Fungsi                                                          |
| ----------------------------- | --------------------- | --------------------------------------------------------------- |
| `HORIZON`                     | 7                     | Jumlah hari yang ditebak                                        |
| `MIN_LATIH`                   | 35                    | Data latih minimal pada backtest (hari)                         |
| `JENDELA_WMA`                 | 14                    | Jumlah hari terakhir yang dipakai WMA                           |
| `BATAS_NOL_TERATUR` / `BATAS_NOL_PUTUS` | 20 / 50     | Batas persen hari nol untuk kelompok deret                      |
| `TOLERANSI_SERI`              | 0,05                  | Selisih WAPE yang dianggap seri                                 |
| `MIN_KEJADIAN_REJECT`         | 3                     | Kejadian minimal agar faktor susut dipakai                      |
| `MAKS_FAKTOR_SUSUT`           | 0,10                  | Batas atas faktor susut                                         |
| `TARGET_KECUKUPAN`            | 0,90                  | Peluang stok cukup yang diinginkan                              |
| `MAKS_CADANGAN_PUTUS`         | 1,0                   | Batas cadangan `Putus-putus` (kali pemakaian mingguan)          |
| `PAKAI_MINSTOCK`              | `True`                | Stok akhir tidak boleh di bawah `minStock`                      |
| `PENGAMAN_GABUNG`             | `"maks"`              | `"maks"` atau `"jumlah"` untuk menggabung cadangan dan minStock |
| `STOK_SUMBER`                 | `"hitung"`            | `"hitung"` (dari `StockMovement`) atau `"currentStock"`         |
| `TOLERANSI_STOK`              | 0,5                   | Selisih stok hitungan vs `currentStock` yang dianggap sama      |
| `KELIPATAN_BELI`              | `PCS`: 1, `GRAM`: 100 | Pembulatan jumlah beli ke atas                                  |
| `BATAS_RASIO_ATAS` / `BAWAH`  | 2,0 / 0,5             | Batas penanda tebakan melenceng dari minggu lalu                |

> Mengubah parameter akan mengubah isi run, sehingga sidiknya berbeda dan pipeline menyimpannya sebagai **run baru**. Run lama tetap ada di Neon.
