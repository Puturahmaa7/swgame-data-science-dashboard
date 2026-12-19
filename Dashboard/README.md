# SW Game | Forecasting Dashboard

Dashboard berbasis **Streamlit** untuk melihat hasil forecast kebutuhan bahan baku SW Game di dua cabang (**Bedugul** dan **Nangka**): daftar belanja untuk 7 hari ke depan dan prediksi kebutuhan per hari.

Dashboard tidak menghitung model apa pun. Forecast dihitung oleh **pipeline** yang berjalan terpisah (`pipeline.py`) dan disimpan di database Neon, schema `forecasting`. Dashboard hanya membaca hasil tersebut memakai role **read-only**.

Tampilannya sengaja dibuat sama dengan dashboard `Dashboard_Analisis` (tema, sidebar, header, kartu, tabel, dan grafik).

## Fitur

- **2 halaman**: Daftar Belanja dan Prediksi Harian.
- **Filter periode prediksi**: memilih salah satu dari 30 hasil forecast (run) terbaru. Periode yang kembar karena run ulang dibedakan dengan waktu hitungnya.
- **Filter cabang**: Semua, Bedugul, atau Nangka. Berlaku untuk kedua halaman. Tombol _Reset_ mengembalikan ke periode terbaru dan semua cabang.
- **Kartu ringkasan**: jumlah bahan yang perlu dibeli, total jumlah beli per satuan, dan rincian per cabang.
- **Unduh CSV** untuk tabel daftar belanja.
- **Hanya membaca data**: tidak ada tombol yang menulis ke database atau menjalankan pipeline.
- **Cache 5 menit** agar Neon tidak dipanggil di setiap klik.

## Halaman

| Halaman         | Isi                                                                                                        |
| --------------- | ---------------------------------------------------------------------------------------------------------- |
| Daftar Belanja  | Prediksi 7 hari, stok pengaman, stok saat ini, dan jumlah beli per bahan; filter status dan cari nama bahan |
| Prediksi Harian | Grafik prediksi per hari untuk satu bahan (dibandingkan antar cabang) dan tabel prediksi semua bahan       |

## Arsitektur

```
┌───────────────────┐   simpan hasil   ┌──────────────────────┐    baca saja     ┌─────────────────────┐
│ Pipeline forecast │ ───────────────▶ │ Neon (PostgreSQL)    │ ───────────────▶ │ Dashboard Streamlit │
│ (pipeline.py)     │                  │ schema forecasting   │  (role read-only)│ (folder ini)        │
└───────────────────┘                  └──────────────────────┘                  └─────────────────────┘
```

Pipeline tidak termasuk dalam folder ini. Dashboard membaca tiga tabel:

| Tabel                            | Dipakai untuk                                                                               |
| -------------------------------- | ------------------------------------------------------------------------------------------- |
| `forecasting.forecast_run`       | Daftar run: waktu hitung (`run_at`) dan tanggal akhir data penjualan (`data_end`)           |
| `forecasting.forecast_item`      | Hasil per bahan dan cabang: prediksi, stok pengaman, stok saat ini, jumlah beli, dan status |
| `forecasting.forecast_snapshot`  | Prediksi harian (`snapshot_type = 'tebakan_harian'`), satu baris per cabang dalam bentuk JSON |

## Teknologi

- Python 3.11+
- Streamlit 1.68.0
- pandas
- SQLAlchemy 2 dengan driver psycopg2 (PostgreSQL)
- Altair untuk grafik
- python-dotenv untuk konfigurasi

Daftar paket ada di `requirements.txt`. Versi Streamlit dikunci sama dengan `Dashboard_Analisis` supaya tampilannya identik.

## Struktur Proyek

```
Dashboard/
├── app.py                    # Titik masuk: konfigurasi halaman, menu, header, filter, footer
├── pages/
│   ├── shopping_list.py      # Halaman Daftar Belanja
│   └── daily_forecast.py     # Halaman Prediksi Harian
├── forecast_data.py          # Koneksi database read-only, query, dan pembaca payload harian
├── style.py                  # CSS dan komponen tampilan: kartu, KPI, tabel, header, footer
├── charts.py                 # Grafik batang Altair
├── sidebar.py                # Logo dan menu samping
├── formatting.py             # Format angka, tanggal (WITA), dan nama cabang
├── assets/
│   └── logo.png
├── .streamlit/
│   └── config.toml           # Tema dan pengaturan tampilan
├── requirements.txt
├── env.example               # Contoh konfigurasi koneksi database
└── gitignore                 # Ganti nama menjadi .gitignore agar dipakai Git
```

## Instalasi

### 1. Siapkan lingkungan

```bash
cd Dashboard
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
cp env.example .env      # Windows: copy env.example .env
```

```env
DASHBOARD_DATABASE_URL="postgresql://dashboard_reader:PASSWORD@HOST/neondb?sslmode=require"
```

Catatan:

- Pakai URL dari role **read-only**, bukan role pemilik database.
- File `.env` jangan di-commit. Isi `.gitignore` (lihat file `gitignore`) sudah mengecualikan `.env` dan `.streamlit/secrets.toml`.
- Koneksi memakai batas waktu 20 detik karena Neon bisa perlu waktu untuk bangun. Jika halaman gagal dimuat sesekali, muat ulang.

Sebagai alternatif `.env`, URL bisa dibaca dari `.streamlit/secrets.toml`, dan nilainya diutamakan dibanding `.env`:

```toml
DASHBOARD_DATABASE_URL = "postgresql://dashboard_reader:PASSWORD@HOST/neondb?sslmode=require"
```

### 3. Jalankan dashboard

Jalankan dari dalam folder `Dashboard/`:

```bash
streamlit run app.py
```

Buka alamat yang tampil di terminal (biasanya `http://localhost:8501`).

Jika database belum berisi hasil forecast, dashboard menampilkan peringatan. Jalankan pipeline terlebih dulu.

## Deploy ke Streamlit Cloud

1. Arahkan _main file path_ ke `app.py` di folder `Dashboard/`.
2. Isi `DASHBOARD_DATABASE_URL` di menu **Secrets** (format TOML seperti di atas), bukan di repo.
3. Tema dibaca dari `.streamlit/config.toml` di folder kerja saat `streamlit run` dijalankan. Jika folder `Dashboard/` berada di subfolder repo, pastikan file ini juga ada di folder kerja aplikasi (biasanya root repo). Tanpa itu, dashboard tetap jalan, tetapi warna aksen widget (misalnya pilihan yang aktif) bisa berbeda dari dashboard analisis.

## Cara Membaca Hasilnya

**Daftar Belanja**

- Status `Beli` menandai bahan yang perlu dibeli. Tabel secara bawaan hanya menampilkan status ini; ubah filter **Status** untuk melihat bahan lain.
- **Stok saat ini** dihitung dari riwayat pergerakan stok, dan stok negatif dianggap 0.
- **Jumlah beli** sudah dibulatkan ke kelipatan satuan bahan.
- Tabel diurutkan per cabang, lalu jumlah beli terbesar lebih dulu. Hasil unduhan CSV memuat baris yang sedang tampil.

**Prediksi Harian**

- Pilih bahan untuk melihat prediksi tiap hari. Saat filter cabang = Semua, batang Bedugul dan Nangka ditampilkan berdampingan.
- Tabel di bawah grafik memuat semua bahan, kolom per hari, dan **Total** selama periode forecast.
- Bentuk payload snapshot yang dikenali: daftar baris (satu baris per tanggal dan bahan), objek yang membungkus daftar tersebut, atau tabel lebar (satu kolom per tanggal). Jika bentuknya tidak dikenali, halaman menampilkan isi payload apa adanya di bagian **Isi payload**.

## Catatan Penting

- Semua waktu ditampilkan dalam zona **WITA** (`Asia/Makassar`).
- Dashboard tidak pernah menulis ke database.
- Hasil yang tampil adalah hasil forecast terakhir yang tersimpan di database. Jika pipeline baru selesai, dashboard bisa butuh sampai 5 menit untuk menampilkannya karena cache.
- Nama cabang di tampilan: kode `CBG1` menjadi **Bedugul** dan `CBG2` menjadi **Nangka**. Kode lain ditampilkan apa adanya. Pemetaannya ada di `formatting.py`.

## Pemecahan Masalah

| Gejala                                                        | Yang perlu diperiksa                                                                                                 |
| ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| "Dashboard belum dapat terhubung ke database"                 | Pastikan `DASHBOARD_DATABASE_URL` benar (`.env` untuk lokal, Secrets untuk Streamlit Cloud) dan database bisa dijangkau |
| "Belum ada hasil forecast di database"                        | Jalankan pipeline agar tabel `forecasting.*` terisi                                                                  |
| "Periode ini tidak punya baris hasil"                         | Run tersebut tidak punya baris di `forecast_item`. Pilih periode lain                                                |
| "Prediksi harian belum tersedia untuk run ini"                | Run tersebut belum punya snapshot `tebakan_harian`. Pilih periode lain atau jalankan ulang pipeline                  |
| "Bentuk data prediksi harian belum dikenali"                  | Buka **Isi payload** untuk melihat bentuk datanya, lalu sesuaikan `parse_daily_payload` di `forecast_data.py`        |
| Cabang tertentu tidak muncul di filter                        | Periode yang dipilih tidak punya hasil untuk cabang itu                                                              |
| Hasil pipeline terbaru belum muncul                           | Tunggu sampai 5 menit (cache), atau muat ulang halaman                                                               |
| Tampilan tidak seperti dashboard analisis                     | Pastikan `streamlit run` dijalankan dari folder `Dashboard/` agar `.streamlit/config.toml` terbaca                   |
