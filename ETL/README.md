# SW Game ETL

ETL untuk memuat data master, stok masuk, transaksi penjualan, dan stok opname SW Game ke database PostgreSQL menggunakan Prisma.

| Kode | Cabang           |
| ---- | ---------------- |
| CBG1 | Cabang 1 Bedugul |
| CBG2 | Cabang 2 Nangka  |

## Struktur Folder

```
ETL/
├── prisma/
│   ├── migrations/
│   └── schema.prisma
├── src/
│   ├── import/
│   │   ├── import-sales.ts             # Import penjualan dan reject dari Excel
│   │   └── sales-excel-parser.ts       # Parser sheet Excel
│   ├── output/
│   │   └── stock-opname-dryrun.csv     # Hasil dry run stok opname
│   └── seed/
│       ├── seed.ts                     # Data master dan stok masuk
│       ├── seed-stock-opname.ts        # Stok awal, opname, dan penyesuaian
│       └── stok-opname.txt             # Laporan stok opname
├── .env
└── package.json
```

## Persiapan

Kebutuhan: Node.js dan PostgreSQL.

1. Pasang dependensi:

   ```bash
   npm install
   ```

2. Buat file `.env` di folder `ETL`:

   ```env
   DATABASE_URL="postgresql://USER:PASSWORD@localhost:5432/NAMA_DATABASE?schema=public"
   ```

3. Siapkan skema database dan Prisma Client:

   ```bash
   npx prisma migrate deploy
   npm run prisma:generate
   ```

Semua perintah dijalankan dari folder `ETL`.

## Urutan Menjalankan

Urutannya wajib: **seed → import penjualan → stok opname**.

### 1. Seed data master

```bash
npm run seed:seed
```

Mengisi:

- Cabang dan user (`owner`, `karyawan_cabang1`, `karyawan_cabang2`)
- Bahan, menu, dan resep per cabang
- Stok masuk Agustus sampai Oktober 2026 beserta `StockMovement`

Password awal user baru adalah `password123`. Ganti sebelum dipakai di luar lingkungan pengembangan.

Menjalankan ulang seed akan menimpa harga, kategori, dan alias menu dengan nilai di `seed.ts`.

### 2. Import penjualan

Periksa dulu tanpa menulis data:

```bash
npm run import:sales -- "Cleaning\Output\SW_1_AGUSTUS_CLEAN.xlsx" --dry-run
```

Pastikan header output memuat `[DRY RUN]` dan ringkasannya sesuai, lalu import:

```bash
npm run import:sales -- "Cleaning\Output\SW_1_AGUSTUS_CLEAN.xlsx"
```

> Path file dibaca relatif terhadap folder `ETL`. Sesuaikan dengan lokasi file Excel (misalnya diawali `..\`), atau gunakan path lengkap.

Ulangi kedua perintah untuk **setiap file Excel, setiap bulan, dan kedua cabang**.

- Kode cabang dibaca dari nama file: `SW_1_...` menjadi CBG1, `SW_2_...` menjadi CBG2.
- Data yang ditulis: `Sale`, `SaleItem`, `StockReject`, dan `StockMovement`.
- Menu yang ada di daftar `MISSING_MENUS` dibuat otomatis bila belum tersedia.
- Pegawai baru dibuat sebagai KASIR nonaktif.
- Setiap sheet diproses dalam satu transaksi. Sheet yang gagal di-rollback.

| Opsi            | Fungsi                                                                  |
| --------------- | ----------------------------------------------------------------------- |
| `--dry-run`     | Hanya memeriksa, tidak menulis                                          |
| `--force`       | Memproses ulang file berstatus `COMPLETED` untuk melengkapi mutasi stok |
| `--branch=CBG2` | Menentukan cabang secara manual                                         |

### 3. Stok opname

Sebelum menjalankan, seluruh penjualan kedua cabang harus sudah diimport sampai tanggal opname terakhir (31 Oktober 2026), tanpa file berstatus `PARTIAL`, `FAILED`, atau `PROCESSING`.

Dry run:

```bash
npm run seed:opname -- --branch-map="1:CBG1,2:CBG2"
```

Periksa output terminal dan file `stock-opname-dryrun.csv` (dibuat di folder `ETL`). Jika muncul `Siap --apply`, jalankan:

```bash
npm run seed:opname -- --branch-map="1:CBG1,2:CBG2" --apply
```

Yang ditulis saat apply:

1. `StockMovement` tipe `INITIAL` dari blok stok awal
2. `StockOpname` dan `StockOpnameItem`
3. `StockMovement` tipe `ADJUSTMENT` agar stok sistem sama dengan stok aktual
4. `Ingredient.currentStock` dari saldo ledger

| Opsi              | Fungsi                                                                   |
| ----------------- | ------------------------------------------------------------------------ |
| `--apply`         | Menulis ke database                                                      |
| `--replace`       | Menghapus opname hasil seed lama, lalu membuat ulang                     |
| `--no-adjust`     | Menyimpan opname tanpa `ADJUSTMENT`                                      |
| `--no-carry`      | Tidak membawa selisih ke periode berikutnya. Pakai bersama `--no-adjust` |
| `--file=path`     | File laporan lain (default `src/seed/stok-opname.txt`)                   |
| `--user=username` | User pembuat (default OWNER aktif pertama)                               |

> **Jangan gunakan `--force` pada stok opname.** Logika saat ini terbalik: blocker lain justru diabaikan.

Untuk menjalankan ulang opname yang sudah pernah di-apply:

```bash
npm run seed:opname -- --branch-map="1:CBG1,2:CBG2" --replace --apply
```

## Rumus Stok Opname

```
grossQty  = saldo awal + mutasi masuk selama periode
usedQty   = total mutasi keluar selama periode
systemQty = grossQty - usedQty
diff      = stok aktual - systemQty
```

Penentuan anomali tidak dilakukan oleh proses ini (`isAnomaly` diisi `false`, artinya belum dianalisis).

## Pemecahan Masalah

| Pesan / gejala                                       | Tindakan                                                                             |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------ |
| `ENOENT: no such file or directory`                  | Periksa path file Excel                                                              |
| `Cabang dengan code ... tidak ada`                   | Jalankan seed terlebih dahulu                                                        |
| `Nama menu berikut tidak ditemukan`                  | Tambahkan menu atau alias, atau `MENU_OVERRIDES`                                     |
| `Ruangan berikut tidak dikenali`                     | Tambahkan ke `ROOM_MAP`                                                              |
| `File ini sudah pernah diimpor`                      | Normal. Gunakan `--force` hanya jika mutasi perlu dilengkapi                         |
| `opname SEED sudah ada`                              | Gunakan `--replace`                                                                  |
| `ADJ ≠ DIFF`                                         | Transaksi dibatalkan. Periksa mutasi stok bahan tersebut                             |
| Opsi seperti `--dry-run` tidak terbaca di PowerShell | Gunakan Command Prompt, atau `npx tsx src/import/import-sales.ts "<file>" --dry-run` |
