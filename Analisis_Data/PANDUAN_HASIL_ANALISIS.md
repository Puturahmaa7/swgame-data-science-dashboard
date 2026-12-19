# Panduan Penggunaan Hasil Analisis SW Game

Panduan ini menjelaskan cara membaca, mengambil, dan memakai hasil analisis yang disimpan oleh notebook `analisis-data-sw-game.ipynb`. Panduan ditujukan untuk Owner, tim operasional, dan pengembang aplikasi Dashboard.

Untuk cara menjalankan notebook, lihat [README.md](README.md).

---

## 1. Di Mana Hasil Disimpan

Setiap kali notebook dijalankan sampai selesai, satu snapshot baru ditulis ke tabel `AnalysisRun` pada schema `analytics` (atau schema lain sesuai `ANALYSIS_SCHEMA`).

| Kolom         | Isi                                                                                                        |
| ------------- | ---------------------------------------------------------------------------------------------------------- |
| `id`          | Nomor urut analisis. Gunakan kolom ini untuk merujuk satu snapshot tertentu.                               |
| `createdAt`   | Waktu pembuatan dalam UTC. Untuk waktu WITA, gunakan `AT TIME ZONE 'Asia/Makassar'`.                       |
| `periodStart` | Awal periode analisis.                                                                                     |
| `periodEnd`   | Akhir periode analisis.                                                                                    |
| `result`      | Seluruh hasil dalam format JSONB.                                                                          |
| `label`       | Label snapshot dari `ANALYSIS_LABEL`.                                                                      |
| `dataVersion` | Sidik jari (fingerprint) data. Dua snapshot dengan `dataVersion` yang sama berasal dari data yang identik. |

Setiap snapshot bersifat **permanen**. Menjalankan notebook lagi akan menambah baris baru, tidak menimpa yang lama.

---

## 2. Cek Snapshot Terbaru

Untuk melihat lima snapshot terakhir:

```sql
SELECT id,
       "createdAt" AT TIME ZONE 'Asia/Makassar' AS "dibuatWITA",
       "periodStart",
       "periodEnd",
       label,
       "dataVersion"
FROM analytics."AnalysisRun"
ORDER BY "createdAt" DESC
LIMIT 5;
```

Untuk melihat status pipeline terakhir dan apakah ada run yang gagal:

```sql
SELECT run_id, status, kind, message, analysis_id, started_at, finished_at
FROM analytics.pipeline_run
ORDER BY started_at DESC
LIMIT 10;
```

Nilai `status` yang mungkin:

| Status    | Arti                                                                                |
| --------- | ----------------------------------------------------------------------------------- |
| `RUNNING` | Pipeline sedang berjalan. Seharusnya hanya ada satu run `RUNNING` dalam satu waktu. |
| `SUCCESS` | Analisis selesai dan tersimpan.                                                     |
| `FAILED`  | Analisis gagal. Lihat kolom `kind` (`VALIDASI` atau `ERROR`) dan `message`.         |

---

## 3. Struktur Isi `result`

Lihat kunci tingkat atas dari sebuah snapshot:

```sql
SELECT jsonb_object_keys(result)
FROM analytics."AnalysisRun"
WHERE id = 1;
```

Bagian yang sudah dikonfirmasi dari kode notebook:

| Jalur (path)                              | Isi                                                                                                                             |
| ----------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `pertanyaan1_performaPenjualan.perCabang` | Revenue dan transaksi per cabang. Kunci `Gabungan` berisi total kedua cabang.                                                   |
| `pertanyaan5_selisihOpname.ringkasan`     | Ringkasan selisih opname per cabang, termasuk `diffItemCount`.                                                                  |
| `meta.sumberData.jumlahTransaksiPeriode`  | Jumlah transaksi dalam periode.                                                                                                 |
| `meta.sumberData.probe`                   | Jumlah baris dan checksum tabel sumber saat analisis dijalankan. Berguna untuk memastikan data sumber sudah berubah atau belum. |
| `detail.sales`                            | Detail transaksi.                                                                                                               |
| `detail.saleItems`                        | Detail item per transaksi.                                                                                                      |
| `detail.usage`                            | Pemakaian bahan per cabang dan bahan.                                                                                           |
| `detail.stockIn`                          | Riwayat stok masuk.                                                                                                             |
| `detail.reject`                           | Riwayat reject bahan.                                                                                                           |
| `detail.opnameItems`                      | Detail item stock opname.                                                                                                       |
| `detail.ingredient`                       | Data bahan.                                                                                                                     |
| `detail.menu`                             | Data menu.                                                                                                                      |

> Nama kunci untuk Pertanyaan 2, 3, dan 4 belum diverifikasi dari output notebook. Gunakan query `jsonb_object_keys` di atas untuk melihat nama kunci yang sebenarnya sebelum membuat query lanjutan.

---

## 4. Membaca Hasil per Pertanyaan

### Pertanyaan 1: Performa Penjualan dan Revenue

Ambil revenue total per cabang dari snapshot tertentu:

```sql
SELECT result #>> '{pertanyaan1_performaPenjualan,perCabang,Bedugul,totalRevenue}' AS revenue_bedugul,
       result #>> '{pertanyaan1_performaPenjualan,perCabang,Nangka,totalRevenue}'  AS revenue_nangka,
       result #>> '{pertanyaan1_performaPenjualan,perCabang,Gabungan,totalRevenue}' AS revenue_gabungan
FROM analytics."AnalysisRun"
WHERE id = 1;
```

**Cara membaca:**

- Kontribusi cabang dihitung terhadap total revenue gabungan.
- Bandingkan jumlah transaksi dan nilai rata-rata per transaksi untuk melihat apakah selisih revenue berasal dari **jumlah transaksi** atau dari **nilai per transaksi**. Pada periode ini, selisih Nangka terutama berasal dari jumlah transaksi.
- Revenue dihitung dari `Sale.total` dan sudah termasuk bon pegawai. Lihat catatan di bagian 7.

### Pertanyaan 2: Performa Menu

Hasil menu dengan revenue dan porsi terbesar serta terkecil berada di kunci `pertanyaan2...` pada `result`. Nama kunci lengkapnya belum diverifikasi, jadi jalankan `jsonb_object_keys` (bagian 3) untuk menemukannya. Setelah itu, lihat isinya dengan:

```sql
SELECT jsonb_pretty(result -> 'NAMA_KUNCI_DARI_JSONB_OBJECT_KEYS')
FROM analytics."AnalysisRun"
WHERE id = 1;
```

**Cara membaca:**

- Menu dengan porsi sangat kecil (1 sampai 4 porsi) perlu diverifikasi ketersediaan bahannya sebelum dinonaktifkan.
- Menu aktif tanpa transaksi sebaiknya dicek apakah memang tidak ditawarkan atau tidak tercatat.

### Pertanyaan 3: Pola Transaksi per Hari dan Jam

Hasil pola hari dan jam berada di kunci `pertanyaan3...` pada `result`. Cari nama kunci lengkapnya dengan `jsonb_object_keys`, lalu baca isinya dengan `jsonb_pretty`, seperti pada Pertanyaan 2.

**Cara membaca:**

- Gunakan **rata-rata transaksi per hari** (sudah dinormalisasi berdasarkan jumlah kemunculan tiap hari dalam periode), bukan total transaksi per hari. Dengan begitu, hari yang muncul lebih sering dalam periode tidak terlihat lebih ramai secara keliru.
- Jadwal persiapan bahan dan pegawai sebaiknya mengikuti jam puncak masing-masing cabang, karena polanya berbeda.

### Pertanyaan 4: Pemakaian dan Kebutuhan Bahan

Hasil berada di kunci `pertanyaan4...` pada `result` (cari nama lengkapnya dengan `jsonb_object_keys`). Pemakaian dihitung dari resep (BOM) dikali jumlah menu terjual.

**Cara membaca:**

- **Cakupan stok (hari)** = saldo stok saat ini dibagi rata-rata pemakaian harian. Angka di bawah 3 hari perlu perhatian.
- **Kekurangan 7 hari** adalah batas bawah. Artinya, jumlah minimal yang perlu dibeli untuk memenuhi kebutuhan 7 hari ke depan dikurangi saldo saat ini. Angka ini belum memperhitungkan lead time pemasok.
- Bahan dengan saldo **nol menurut sistem** belum tentu benar-benar habis. Lakukan hitung fisik sebelum membeli.
- Satuan dihitung terpisah (PCS atau GRAM). Jangan menjumlahkan jumlah antarbahan dengan satuan berbeda.

### Pertanyaan 5: Selisih Stok Sistem dan Fisik

Ringkasan per cabang berada di `pertanyaan5_selisihOpname.ringkasan`. Contoh query untuk membandingkan jumlah item berselisih:

```sql
SELECT result #>> '{pertanyaan5_selisihOpname,ringkasan,Bedugul,diffItemCount}' AS item_berselisih_bedugul,
       result #>> '{pertanyaan5_selisihOpname,ringkasan,Nangka,diffItemCount}'  AS item_berselisih_nangka
FROM analytics."AnalysisRun"
WHERE id = 1;
```

**Cara membaca:**

- **Selisih kurang** berarti stok fisik lebih sedikit dari stok sistem. Ini biasanya lebih berisiko karena menunjukkan barang keluar tanpa tercatat.
- **Selisih lebih** berarti stok fisik lebih banyak dari stok sistem. Ini sering menandakan stok masuk atau pemakaian yang belum tercatat.
- Persentase selisih hanya dihitung untuk bahan dengan stok sistem positif. Untuk bahan bersaldo nol, nilai rupiah selisih tetap dihitung.
- Pastikan tanda nilai selisih (`diff`) sesuai definisi di `pipeline_analysis.py` sebelum menafsirkan arah selisih.

---

## 5. Membandingkan Dua Snapshot

Gunakan kolom `periodStart`, `periodEnd`, dan `dataVersion` untuk memastikan dua snapshot benar-benar layak dibandingkan. Snapshot dengan periode berbeda tidak sebanding secara langsung.

Contoh membandingkan revenue gabungan dan jumlah item opname berselisih di beberapa snapshot:

```sql
SELECT id,
       "createdAt" AT TIME ZONE 'Asia/Makassar' AS "dibuatWITA",
       "periodStart",
       "periodEnd",
       result #>> '{pertanyaan1_performaPenjualan,perCabang,Gabungan,totalRevenue}' AS revenue_gabungan,
       result #>> '{pertanyaan5_selisihOpname,ringkasan,Nangka,diffItemCount}'      AS selisih_nangka
FROM analytics."AnalysisRun"
ORDER BY "createdAt" DESC
LIMIT 10;
```

---

## 6. Memakai Hasil di Python

Contoh membaca snapshot terbaru ke dalam pandas:

```python
import os
import json
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

engine = create_engine(
    os.getenv("ANALYSIS_DATABASE_URL") or os.getenv("SOURCE_DATABASE_URL")
)

df = pd.read_sql(
    text("""
        SELECT id, "periodStart", "periodEnd", result
        FROM analytics."AnalysisRun"
        ORDER BY "createdAt" DESC
        LIMIT 1
    """),
    engine,
)

result = df.loc[0, "result"]
if isinstance(result, str):
    result = json.loads(result)

perCabang = result["pertanyaan1_performaPenjualan"]["perCabang"]
revenue_df = pd.DataFrame(perCabang).T
print(revenue_df)
```

Untuk mengambil detail transaksi dari `detail.sales` menjadi DataFrame:

```python
sales_df = pd.json_normalize(result["detail"]["sales"])
print(sales_df.head())
```

**Tips:**

- Jika struktur JSON berbeda dari contoh, cetak `result.keys()` atau `result["pertanyaan1_performaPenjualan"].keys()` untuk melihat nama kunci sebenarnya.
- Simpan hasil ke CSV jika akan dibuka di Excel: `revenue_df.to_csv("revenue_per_cabang.csv")`.

---

## 7. Hal yang Perlu Diperhatikan Sebelum Mengambil Keputusan

**Revenue belum tentu kas masuk.** Bon pegawai sebesar Rp2,75 juta tercatat sebagai revenue, tetapi status pelunasannya belum terlihat dalam data. Saat melaporkan ke Owner, bedakan antara revenue dan kas yang benar-benar diterima.

**Stok sistem adalah rekonstruksi.** Stok sistem dihitung dari riwayat pencatatan, bukan dari hitungan fisik. Hasil Pertanyaan 4 dan 5 sebaiknya diverifikasi dengan hitung fisik sebelum digunakan untuk pembelian besar atau keputusan kepegawaian.

**Pemakaian berasal dari resep.** Jika takaran di resep (BOM) berbeda dari takaran nyata di dapur, pemakaian yang tercatat juga akan berbeda. Selisih kurang yang konsisten pada bahan tertentu sering menunjukkan takaran yang perlu diperiksa ulang.

**Potongan gaji belum bisa dikaitkan dengan staf.** Data saat ini belum dapat menunjukkan bahwa selisih stok berasal dari staf tertentu. Keputusan terkait potongan gaji sebaiknya menunggu hasil hitung fisik dan pencatatan yang lebih lengkap.

**Periode hanya tiga bulan.** Jangan menarik kesimpulan tentang musiman atau tren jangka panjang dari snapshot ini saja.

---

## 8. Dari Hasil ke Tindakan

Tabel berikut membantu menerjemahkan temuan menjadi langkah konkret. Rekomendasi lengkap ada di notebook.

| Yang ingin diketahui                        | Lihat bagian                                          | Tindakan yang disarankan                                                                              |
| ------------------------------------------- | ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| Bahan mana yang perlu segera dibeli         | Pertanyaan 4, kekurangan 7 hari dan cakupan stok      | Hitung fisik dahulu, terutama untuk bahan dengan saldo nol. Prioritaskan bahan di bawah stok minimum. |
| Bahan mana yang perlu dihitung lebih sering | Pertanyaan 4, ranking nilai pemakaian                 | Hitung sepuluh bahan teratas setiap minggu. Opname penuh cukup dilakukan sebulan sekali.              |
| Kapan staf perlu disiapkan                  | Pertanyaan 3, rata-rata per hari dan jam              | Sesuaikan jadwal dengan jam puncak masing-masing cabang.                                              |
| Menu mana yang perlu dievaluasi             | Pertanyaan 2                                          | Verifikasi ketersediaan bahan sebelum menonaktifkan menu dengan porsi kecil.                          |
| Apakah pencatatan stok bisa dipercaya       | Pertanyaan 5, persentase item berselisih              | Catat stok masuk dan reject pada hari kejadian. Tinjau selisih setiap minggu.                         |
| Apakah takaran resep perlu diperbaiki       | Pertanyaan 4 dan 5, bahan dengan selisih kurang besar | Cocokkan takaran BOM dengan porsi nyata di dapur.                                                     |

---

## 9. Mengintegrasikan ke Dashboard

Aplikasi Dashboard membaca snapshot dari `analytics."AnalysisRun"`. Untuk menampilkan hasil terbaru:

1. Ambil baris dengan `createdAt` terbaru, seperti pada bagian 2.
2. Parse kolom `result` sebagai JSON.
3. Gunakan jalur dari bagian 3 untuk setiap widget.

Untuk fitur **rekonsiliasi stok opname** dan **deteksi selisih**, gunakan `pertanyaan5_selisihOpname` dan `detail.opnameItems`. Untuk fitur **pengingat stok minimum**, gunakan data cakupan stok pada `pertanyaan4` dan `detail.ingredient`.

---

## 10. Pertanyaan yang Sering Muncul

**Apakah hasil lama akan berubah jika data sumber berubah?**
Tidak. Setiap snapshot disimpan apa adanya. Untuk memastikan data sumber sudah berubah sejak snapshot dibuat, bandingkan `dataVersion` atau `meta.sumberData.probe`.

**Notebook gagal di tengah jalan. Apakah ada data yang rusak?**
Tidak. Penulisan snapshot, status `pipeline_run`, dan `audit_log` dilakukan dalam satu transaksi. Jika terjadi kesalahan, transaksi dibatalkan dan tidak ada data setengah jadi. Notebook ini hanya menulis status `RUNNING` dan `SUCCESS`. Status `FAILED` biasanya berasal dari proses pipeline di aplikasi Dashboard. Jika notebook berhenti, periksa pesan error di sel yang gagal.

**Bisakah saya menghapus snapshot lama?**
Sebaiknya jangan. Snapshot lama berguna sebagai riwayat untuk membandingkan perkembangan antarperiode. Jika harus dihapus, lakukan dengan hati-hati dan catat di `audit_log`.

**Berapa banyak snapshot yang bisa disimpan?**
Tidak ada batas dari sisi notebook. Setiap snapshot berukuran cukup besar karena menyimpan detail transaksi, jadi pantau ukuran database secara berkala.
