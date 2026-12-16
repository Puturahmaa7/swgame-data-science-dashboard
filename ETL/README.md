# SW Game Bali – ETL

Repository ini berisi proses **Extract, Transform, Load (ETL)** untuk mengolah data operasional SW Game Bali dan menyimpannya ke database PostgreSQL.

Proses ETL mencakup inisialisasi database, pengisian master data, import transaksi penjualan dari Excel, pencatatan mutasi stok, dan import data stock opname untuk kedua cabang SW Game Bali.

## 1. Struktur Folder

```text
ETL/
├── node_modules/
├── prisma/
│   ├── migrations/
│   │   └── ...
│   └── schema.prisma
│
├── src/
│   ├── import/
│   │   ├── import-sales.ts
│   │   └── sales-excel-parser.ts
│   │
│   ├── output/
│   │   └── stock-opname-dryrun.csv
│   │
│   └── seed/
│       ├── seed.ts
│       ├── seed-stock-opname.ts
│       ├── seed-wa.ts
│       ├── stok-opname.txt
│       ├── AiLog.csv
│       ├── OrderDraft.csv
│       └── WaMessage.csv
│
├── .env
├── .env.example
├── package.json
├── package-lock.json
└── README.md
```

### Deskripsi Folder dan File

| Folder/File    | Keterangan                                                                                |
| -------------- | ----------------------------------------------------------------------------------------- |
| `prisma/`      | Konfigurasi Prisma, database schema, dan migration.                                       |
| `src/import/`  | Proses parsing dan import transaksi penjualan dari Excel.                                 |
| `src/output/`  | Menyimpan hasil output pemeriksaan ETL, termasuk dry run stock opname.                    |
| `src/seed/`    | Script untuk mengisi master data, stok awal, stok masuk, stock opname, dan data WhatsApp. |
| `.env`         | Menyimpan konfigurasi koneksi database.                                                   |
| `.env.example` | Template konfigurasi environment.                                                         |
| `package.json` | Konfigurasi project dan dependencies.                                                     |

## 2. Teknologi yang Digunakan

- Node.js
- TypeScript
- Prisma ORM
- PostgreSQL
- ExcelJS
- bcryptjs
- csv-parse
- tsx

## 3. Persiapan Environment

### Prerequisites

Pastikan perangkat sudah memiliki:

- Node.js dan npm.
- PostgreSQL database.
- Akses koneksi ke database tujuan.

### Instalasi Dependencies

Jalankan perintah berikut dari root folder `ETL`:

```bash
npm install
```

Semua perintah pada dokumen ini dijalankan dari root folder `ETL`.

### Konfigurasi Environment

Buat file `.env` berdasarkan `.env.example`.

Contoh konfigurasi:

```env
DATABASE_URL="postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"
```

Sesuaikan `USER`, `PASSWORD`, `HOST`, dan `DATABASE` dengan kredensial database PostgreSQL yang digunakan.

`DATABASE_URL` digunakan oleh Prisma untuk mengakses database.

**Catatan:** Jangan mengunggah file `.env` yang berisi kredensial database ke repository publik.

## 4. Inisialisasi Database

### 4.1. Generate Prisma Client

```bash
npx prisma generate
```

Perintah ini menghasilkan Prisma Client berdasarkan `schema.prisma` agar script ETL dapat berinteraksi dengan database.

### 4.2. Menjalankan Migration

```bash
npx prisma migrate deploy
```

Migration digunakan untuk membuat struktur tabel, enum, index, dan relasi sesuai dengan database schema yang telah disiapkan.

### 4.3. Membuka Database dengan Prisma Studio

```bash
npx prisma studio
```

Prisma Studio dapat digunakan untuk memeriksa tabel dan data yang sudah tersimpan di database.

## 5. Proses ETL

Proses ETL dijalankan secara bertahap agar data master dan relasi database sudah tersedia sebelum transaksi dan mutasi stok dimasukkan.

### 5.1. Seed Master Data

File:

```text
src/seed/seed.ts
```

Jalankan:

```bash
npx tsx src/seed/seed.ts
```

Script ini digunakan untuk menginisialisasi data master SW Game Bali, meliputi:

- Data cabang CBG1 (Cabang 1 Bedugul).
- Data cabang CBG2 (Cabang 2 Nangka).
- Akun owner dan karyawan masing-masing cabang.
- Master bahan baku (Ingredient).
- Master menu (Menu).
- Komposisi bahan setiap menu (RecipeItem).
- Data stok masuk.
- Harga pokok bahan baku (unit cost).
- Stok minimum setiap cabang.
- Perhitungan ulang current stock berdasarkan StockMovement.

Seed ini juga membangun resep untuk menu agar penjualan dapat menghasilkan mutasi stok bahan baku.

Stok awal (`INITIAL`) tidak diisi pada tahap ini, melainkan oleh `seed-stock-opname.ts --apply` (lihat 5.3).

### 5.2. Import Transaksi Penjualan

Folder:

```text
src/import/
```

File utama:

```text
import-sales.ts
sales-excel-parser.ts
```

`import-sales.ts` bertugas membaca dan menyimpan transaksi penjualan dari file Excel yang telah melalui proses cleaning.

`sales-excel-parser.ts` bertugas melakukan parsing data worksheet, termasuk informasi transaksi, detail menu, pembayaran, status transaksi, dan barang yang ditolak.

Data yang diproses meliputi:

- Sale
- SaleItem
- StockReject
- StockMovement
- ImportBatch
- ImportRecord
- User dan UserBranch (pegawai yang belum terdaftar dibuat sebagai akun nonaktif)
- Menu (menu pada daftar `MISSING_MENUS` dibuat jika belum ada)

#### Format File Excel

Nama file diawali `SW_1` atau `SW_2`. Satu sheet mewakili satu hari operasional.

| Posisi                 | Isi                                           |
| ---------------------- | --------------------------------------------- |
| `A1`                   | Tanggal operasional, contoh `1 Oktober 2026`. |
| Baris 4 dan seterusnya | Data transaksi.                               |
| `B`                    | Nama pegawai.                                 |
| `C`                    | Nomor billing.                                |
| `D`                    | Ruangan.                                      |
| `E`                    | Pesanan.                                      |
| `F`                    | Jumlah.                                       |
| `G`                    | Waktu pemesanan (WITA).                       |
| `H`                    | Harga (total per baris, bukan harga satuan).  |
| `J`                    | Pembayaran QRIS.                              |
| `K`                    | Pembayaran Cash.                              |
| `L`                    | Catatan.                                      |
| `M`                    | Keterangan status.                            |
| `O`–`Q`                | Reject: nama menu, jumlah, dan catatan.       |

Aturan parsing:

- Satu blok baris berurutan dihitung sebagai satu transaksi, dan satu baris sebagai satu item.
- Antartransaksi dipisahkan baris yang kosong pada seluruh kolom `A` sampai `M`.
- Nilai pada kolom `A` dan `I` tidak dibaca.
- Sheet tanpa tanggal yang valid di `A1` dilewati.
- Satu transaksi hanya boleh memakai satu metode pembayaran.
- Status yang dikenali: `LUNAS`, `BELUM LUNAS`, `BON PEGAWAI` / `BON`, `FREE`, `FREE OWNER`.
- Jika status kosong dan pembayaran mencukupi total, status menjadi `LUNAS`.
- Ruangan yang dikenali: `REG`, `REG PS5`, `VIP`, `VVIP`, `VVIP+`, `LOBBY`, `PEGAWAI`.
- Jika pegawai, billing, atau ruangan berbeda dalam satu blok, parser hanya memberi peringatan dan memakai nilai pertama.

#### Dry Run

Sebelum menyimpan data ke database, jalankan dry run untuk memeriksa hasil parsing dan validasi transaksi.

```bash
npx tsx src/import/import-sales.ts "../Output/SW_1_AGUSTUS_CLEAN.xlsx" --dry-run
```

Sesuaikan path dengan lokasi file hasil cleaning. Dry run digunakan untuk memeriksa hasil import tanpa menulis data ke database.

#### Import ke Database

Jika hasil pemeriksaan sudah sesuai, jalankan:

```bash
npx tsx src/import/import-sales.ts "../Output/SW_1_AGUSTUS_CLEAN.xlsx"
```

Untuk cabang 2:

```bash
npx tsx src/import/import-sales.ts "../Output/SW_2_AGUSTUS_CLEAN.xlsx" --branch=CBG2
```

Kode cabang juga dapat dideteksi otomatis dari nama file dengan pola `SW_1_...` atau `SW_2_...`.

#### Opsi Import

| Opsi            | Fungsi                                                                                                                                                              |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `--dry-run`     | Memeriksa hasil import tanpa menyimpan data.                                                                                                                        |
| `--branch=CBG1` | Menentukan cabang secara manual.                                                                                                                                    |
| `--force`       | Memproses ulang file yang sebelumnya berstatus COMPLETED. Transaksi yang sudah tersimpan tidak dibuat ulang, sedangkan mutasi yang belum tercatat dapat dilengkapi. |

Import menggunakan mekanisme identifikasi sumber data agar transaksi dengan isi yang sama tidak dibuat berulang kali.

> **Hati-hati:** jika transaksi yang sudah masuk diubah di Excel lalu diimpor ulang, transaksi tersebut dianggap baru. Data lama tetap ada sehingga penjualan tercatat ganda. Hapus data lama beserta mutasi stok dan `ImportRecord`-nya, atau mulai dari database bersih.

### 5.3. Import Stock Opname

File:

```text
src/seed/seed-stock-opname.ts
src/seed/stok-opname.txt
```

Script ini digunakan untuk mengimpor data stok awal dan laporan stock opname dari kedua cabang.

Data sumber disimpan dalam file `stok-opname.txt`, yang berisi:

- Stok awal per cabang.
- Tanggal stock opname.
- Periode stock opname.
- Nama pegawai.
- Stok aktual setiap bahan baku.

#### Dry Run

Jalankan terlebih dahulu:

```bash
npx tsx src/seed/seed-stock-opname.ts --branch-map="1:CBG1,2:CBG2"
```

Dry run akan menghitung saldo stok berdasarkan riwayat mutasi dan membandingkannya dengan stok aktual.

Hasil pemeriksaan juga disimpan pada:

```text
src/output/stock-opname-dryrun.csv
```

#### Apply

Jika hasil dry run sudah diperiksa dan sesuai, jalankan:

```bash
npx tsx src/seed/seed-stock-opname.ts --branch-map="1:CBG1,2:CBG2" --apply
```

Proses apply akan menyimpan:

1. StockMovement dengan tipe INITIAL untuk stok awal.
2. Data StockOpname.
3. Data StockOpnameItem.
4. StockMovement dengan tipe ADJUSTMENT untuk penyesuaian stok.
5. Perhitungan ulang Ingredient.currentStock berdasarkan ledger.

#### Opsi Stock Opname

| Opsi                              | Fungsi                                                                                                                                                                                                                     |
| --------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `--apply`                         | Menyimpan hasil stock opname ke database.                                                                                                                                                                                  |
| `--branch-map`                    | Memetakan nomor cabang pada file ke kode cabang database.                                                                                                                                                                  |
| `--file=src/seed/stok-opname.txt` | Menentukan file sumber stock opname (path dari root `ETL`).                                                                                                                                                                |
| `--no-adjust`                     | Menyimpan data opname tanpa membuat mutasi penyesuaian stok.                                                                                                                                                               |
| `--replace`                       | Menghapus data opname SEED sebelumnya beserta adjustment seed, kemudian membuat ulang.                                                                                                                                     |
| `--force`                         | **Jangan digunakan untuk saat ini.** Seharusnya hanya melewati blocker ketidaksesuaian item, tetapi logika di kode terbalik sehingga blocker lain (termasuk import FAILED, PARTIAL, atau PROCESSING) yang justru dilewati. |
| `--no-carry`                      | Tidak menggunakan selisih opname sebelumnya sebagai saldo pembuka periode berikutnya.                                                                                                                                      |
| `--user=username`                 | Menentukan akun pembuat data. Default menggunakan owner aktif pertama.                                                                                                                                                     |

**Penting:** Jalankan import seluruh transaksi Excel terlebih dahulu sebelum menjalankan seed stock opname. Perhitungan stock opname membutuhkan riwayat mutasi stok yang sudah tersedia di database.

### 5.4. Seed Data WhatsApp

File:

```text
src/seed/seed-wa.ts
```

File sumber:

```text
src/seed/WaMessage.csv
src/seed/OrderDraft.csv
src/seed/AiLog.csv
```

Script ini digunakan untuk mengimpor data pendukung WhatsApp dan AI, meliputi:

- WaMessage
- OrderDraft
- AiLog

Jalankan:

```bash
npx tsx src/seed/seed-wa.ts
```

Seed ini digunakan untuk memasukkan data dummy WhatsApp dan AI yang telah disiapkan dalam format CSV.

## 6. Alur Eksekusi ETL

Urutan proses ETL yang disarankan:

```text
Persiapan Environment
        |
        v
Generate Prisma Client
        |
        v
Database Migration
        |
        v
Seed Master Data
        |
        v
Dry Run Import Transaksi
        |
        v
Import Transaksi Excel
        |
        v
Dry Run Stock Opname
        |
        v
Apply Stock Opname
        |
        v
Seed Data WhatsApp (Opsional)
        |
        v
Verifikasi Database
```

## 7. Mekanisme Pencatatan Stok

Seluruh perubahan stok dicatat melalui tabel `StockMovement` sebagai ledger mutasi stok.

Jenis mutasi yang digunakan:

| Movement Type | Keterangan                                             |
| ------------- | ------------------------------------------------------ |
| `INITIAL`     | Stok awal bahan baku.                                  |
| `STOCK_IN`    | Penambahan stok dari pembelian atau stok masuk.        |
| `SALE`        | Pengurangan stok berdasarkan penjualan dan resep menu. |
| `REJECT`      | Pengurangan stok akibat barang atau menu yang ditolak. |
| `ADJUSTMENT`  | Penyesuaian stok berdasarkan hasil stock opname.       |

Saldo stok dihitung berdasarkan akumulasi mutasi stok pada masing-masing cabang dan bahan baku.

Pada proses stock opname:

- `grossQty` merupakan stok pembuka ditambah seluruh mutasi masuk.
- `usedQty` merupakan total mutasi keluar.
- `systemQty` merupakan stok sistem sebelum penyesuaian.
- `physicalQty` merupakan stok aktual berdasarkan laporan opname.
- `diff` merupakan selisih stok aktual dengan stok sistem.

Rumus:

```text
systemQty = grossQty - usedQty

diff = physicalQty - systemQty
```

Jika adjustment diterapkan, saldo ledger disesuaikan agar sama dengan stok aktual.

## 8. Verifikasi Hasil ETL

Setelah seluruh proses selesai, lakukan pemeriksaan terhadap database.

Beberapa tabel utama yang perlu diperiksa:

| Tabel           | Pemeriksaan                                  |
| --------------- | -------------------------------------------- |
| Branch          | Kelengkapan kedua cabang.                    |
| User            | Kelengkapan akun pengguna dan relasi cabang. |
| Ingredient      | Master bahan baku dan satuannya.             |
| Menu            | Master menu.                                 |
| RecipeItem      | Komposisi bahan setiap menu.                 |
| Sale            | Jumlah transaksi yang berhasil diimpor.      |
| SaleItem        | Detail menu dan kuantitas penjualan.         |
| StockIn         | Riwayat stok masuk.                          |
| StockMovement   | Kelengkapan mutasi stok.                     |
| StockOpname     | Riwayat periode stock opname.                |
| StockOpnameItem | Perbandingan stok sistem dan aktual.         |
| ImportBatch     | Status setiap proses import.                 |
| ImportRecord    | Catatan identifikasi data sumber.            |

Pastikan tidak ada transaksi duplikat, mutasi stok yang hilang, atau saldo stok yang tidak sesuai dengan hasil rekonsiliasi.

## 9. Troubleshooting

### Import Penjualan

| Pesan / Gejala                                 | Solusi                                                                                        |
| ---------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `Cannot find module 'D:/...'`                  | Di `import-sales.ts`, ubah path import parser menjadi `"./sales-excel-parser"`.               |
| `Kode cabang tidak terbaca`                    | Awali nama file dengan `SW_1` atau `SW_2`, atau gunakan `--branch`.                           |
| `Cabang dengan code ... tidak ada di database` | Jalankan `seed.ts`.                                                                           |
| `... masalah di Excel, tidak ada yang ditulis` | Perbaiki sheet dan baris yang disebutkan.                                                     |
| `Nama menu berikut tidak ditemukan`            | Tambahkan menu atau alias di `seed.ts` lalu jalankan ulang, atau petakan di `MENU_OVERRIDES`. |
| `Ruangan berikut tidak dikenali`               | Tambahkan pemetaan di `ROOM_MAP`.                                                             |
| `tidak ada resep / bahan` pada reject          | Tambahkan resep menu di `seed.ts` lalu jalankan ulang.                                        |
| `File ini sudah pernah diimpor`                | File sudah COMPLETED. Gunakan `--force` hanya untuk melengkapi mutasi stok.                   |
| Status batch `PARTIAL` atau `FAILED`           | Perbaiki penyebabnya lalu jalankan ulang dengan **nama file yang sama**.                      |

### Stock Opname

| Pesan / Gejala                                | Solusi                                               |
| --------------------------------------------- | ---------------------------------------------------- |
| `Belum ada ImportBatch COMPLETED`             | Selesaikan import penjualan cabang tersebut.         |
| `Sale terakhir ... < tanggal opname terakhir` | Import file penjualan yang belum masuk.              |
| `opname SEED sudah ada`                       | Gunakan `--replace` jika memang ingin membuat ulang. |
| `item tidak cocok`                            | Tambahkan pemetaan di `ALIAS_OVERRIDES`.             |

## 10. Catatan Penting

- Selalu gunakan file Excel yang sudah melalui proses cleaning.
- Pastikan nama menu dan bahan baku sudah sesuai dengan master data atau alias yang tersedia.
- Pastikan mapping cabang sudah benar sebelum menjalankan import.
- Jalankan dry run sebelum proses yang melakukan perubahan pada database.
- Import transaksi harus dilakukan sebelum import stock opname.
- Jangan menjalankan `--replace` tanpa memastikan konsekuensi penghapusan data opname seed sebelumnya.
- Simpan file sumber Excel dan laporan stock opname sebagai dokumentasi proses ETL.
- Jangan membagikan kredensial database dalam repository publik.
