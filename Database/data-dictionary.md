# Data Dictionary

Dokumen ini menjelaskan struktur tabel database sistem sesuai file CSV hasil ekspor.

> **Catatan data:** data pada tabel `AiLog`, `OrderDraft`, dan `WaMessage` adalah **data dummy hasil generate**.

## Daftar Tabel

| No  | Tabel           | Fungsi                                  | Jumlah Baris | Catatan Data           |
| --- | --------------- | --------------------------------------- | ------------ | ---------------------- |
| 1   | Branch          | Master cabang                           | 2            | -                      |
| 2   | User            | Akun pengguna dan peran                 | 904          | -                      |
| 3   | UserBranch      | Hak akses pengguna ke cabang            | 1.011        | -                      |
| 4   | Ingredient      | Master bahan baku dan stok per cabang   | 98           | -                      |
| 5   | Menu            | Master menu dan harga per cabang        | 126          | -                      |
| 6   | RecipeItem      | Resep (relasi Menu dan Ingredient)      | 142          | -                      |
| 7   | Sale            | Header transaksi penjualan              | 7.521        | -                      |
| 8   | SaleItem        | Detail item penjualan                   | 16.131       | -                      |
| 9   | WaMessage       | Pesan WhatsApp masuk dan klasifikasinya | 164          | Dummy (hasil generate) |
| 10  | OrderDraft      | Draf pesanan dari WhatsApp              | 100          | Dummy (hasil generate) |
| 11  | AiLog           | Log input dan output pemrosesan AI      | 325          | Dummy (hasil generate) |
| 12  | StockIn         | Header penerimaan stok                  | 122          | -                      |
| 13  | StockInItem     | Detail penerimaan stok                  | 572          | -                      |
| 14  | StockOpname     | Header stock opname                     | 12           | -                      |
| 15  | StockOpnameItem | Detail hasil stock opname               | 398          | -                      |
| 16  | StockReject     | Catatan bahan baku reject               | 113          | -                      |
| 17  | StockMovement   | Riwayat mutasi stok bahan baku          | 21.863       | -                      |

## Format CSV

- Setiap tabel diekspor ke satu file `<NamaTabel>.csv` dengan baris pertama berisi nama kolom.
- Sel kosong berarti NULL.
- Kolom array (`aliases`) dan JSON (`parsedJson`, `input`, `output`) disimpan sebagai teks JSON.
- `TIMESTAMP` disimpan dalam UTC (WITA = UTC+8). Pada mutasi `STOCK_IN` dan `REJECT`, `occurredAt` hanya menandai tanggal (pukul 00:00).
- `createdAt` pada data hasil ETL adalah waktu data dimasukkan, bukan waktu kejadian.

---

## 1. Tabel `Branch`

Menyimpan data master cabang.

| No  | Nama Kolom | Tipe Data        | Key    | Null  | Default             | Keterangan                                       |
| --- | ---------- | ---------------- | ------ | ----- | ------------------- | ------------------------------------------------ |
| 1   | id         | SERIAL (INTEGER) | PK     | Tidak | Auto increment      | ID unik cabang                                   |
| 2   | code       | TEXT             | UNIQUE | Tidak | -                   | Kode unik cabang                                 |
| 3   | name       | TEXT             | -      | Tidak | -                   | Nama cabang                                      |
| 4   | address    | TEXT             | -      | Ya    | -                   | Alamat cabang                                    |
| 5   | phone      | TEXT             | -      | Ya    | -                   | Nomor telepon cabang (kosong pada data saat ini) |
| 6   | isActive   | BOOLEAN          | -      | Tidak | `true`              | Status aktif cabang                              |
| 7   | createdAt  | TIMESTAMP        | -      | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                |
| 8   | updatedAt  | TIMESTAMP        | -      | Tidak | -                   | Waktu data terakhir diubah                       |

---

## 2. Tabel `User`

Menyimpan data akun pengguna sistem beserta peran (role) untuk hak akses.

Akun `owner`, `karyawan_cabang1`, dan `karyawan_cabang2` dibuat oleh seed. Akun lain (nonaktif) dibuat oleh ETL dari kolom Nama Pegawai pada Excel. Sebagian nilainya berupa label (misalnya `OTS`, `RANDOM`), sehingga belum tentu nama pegawai.

| No  | Nama Kolom   | Tipe Data        | Key    | Null  | Default             | Keterangan                                            |
| --- | ------------ | ---------------- | ------ | ----- | ------------------- | ----------------------------------------------------- |
| 1   | id           | SERIAL (INTEGER) | PK     | Tidak | Auto increment      | ID unik pengguna                                      |
| 2   | username     | TEXT             | UNIQUE | Tidak | -                   | Nama pengguna untuk login                             |
| 3   | name         | TEXT             | -      | Tidak | -                   | Nama pengguna, atau isi kolom Nama Pegawai dari Excel |
| 4   | passwordHash | TEXT             | -      | Tidak | -                   | Kata sandi yang sudah di-hash                         |
| 5   | role         | Role (ENUM)      | -      | Tidak | -                   | Peran pengguna: `OWNER` atau `KASIR`                  |
| 6   | isActive     | BOOLEAN          | -      | Tidak | `true`              | Status aktif akun                                     |
| 7   | createdAt    | TIMESTAMP        | -      | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                     |
| 8   | updatedAt    | TIMESTAMP        | -      | Tidak | -                   | Waktu data terakhir diubah                            |

---

## 3. Tabel `UserBranch`

Menyimpan hak akses pengguna ke cabang (relasi many-to-many antara `User` dan `Branch`).

| No  | Nama Kolom | Tipe Data        | Key                             | Null  | Default             | Keterangan                     |
| --- | ---------- | ---------------- | ------------------------------- | ----- | ------------------- | ------------------------------ |
| 1   | id         | SERIAL (INTEGER) | PK                              | Tidak | Auto increment      | ID unik relasi pengguna-cabang |
| 2   | userId     | INTEGER          | FK, UNIQUE (bersama `branchId`) | Tidak | -                   | Referensi ke `User.id`         |
| 3   | branchId   | INTEGER          | FK, UNIQUE (bersama `userId`)   | Tidak | -                   | Referensi ke `Branch.id`       |
| 4   | createdAt  | TIMESTAMP        | -                               | Tidak | `CURRENT_TIMESTAMP` | Waktu akses diberikan          |

**Foreign Key**

| Kolom    | Referensi  | ON DELETE | ON UPDATE |
| -------- | ---------- | --------- | --------- |
| userId   | User(id)   | CASCADE   | CASCADE   |
| branchId | Branch(id) | CASCADE   | CASCADE   |

---

## 4. Tabel `Ingredient`

Menyimpan data master bahan baku beserta stok per cabang.

| No  | Nama Kolom   | Tipe Data        | Key                         | Null  | Default             | Keterangan                                                                                |
| --- | ------------ | ---------------- | --------------------------- | ----- | ------------------- | ----------------------------------------------------------------------------------------- |
| 1   | id           | SERIAL (INTEGER) | PK                          | Tidak | Auto increment      | ID unik bahan baku                                                                        |
| 2   | branchId     | INTEGER          | FK                          | Tidak | -                   | Referensi ke `Branch.id`                                                                  |
| 3   | name         | TEXT             | UNIQUE (bersama `branchId`) | Tidak | -                   | Nama bahan baku                                                                           |
| 4   | baseUnit     | BaseUnit (ENUM)  | -                           | Tidak | -                   | Satuan dasar bahan baku (`PCS` atau `GRAM` pada data)                                     |
| 5   | currentStock | NUMERIC(18,3)    | -                           | Tidak | `0`                 | Saldo stok, sama dengan jumlah `StockMovement.qty` bahan tersebut. Dapat bernilai negatif |
| 6   | minStock     | NUMERIC(18,3)    | -                           | Tidak | `0`                 | Batas minimum stok                                                                        |
| 7   | aliases      | TEXT[]           | -                           | Ya    | Array kosong        | Nama lain bahan baku                                                                      |
| 8   | isActive     | BOOLEAN          | -                           | Tidak | `true`              | Status aktif bahan baku                                                                   |
| 9   | createdAt    | TIMESTAMP        | -                           | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                                                         |
| 10  | updatedAt    | TIMESTAMP        | -                           | Tidak | -                   | Waktu data terakhir diubah                                                                |

**Foreign Key**

| Kolom    | Referensi  | ON DELETE | ON UPDATE |
| -------- | ---------- | --------- | --------- |
| branchId | Branch(id) | RESTRICT  | CASCADE   |

---

## 5. Tabel `Menu`

Menyimpan data master menu beserta harga per cabang.

| No  | Nama Kolom  | Tipe Data        | Key                         | Null  | Default             | Keterangan                                                    |
| --- | ----------- | ---------------- | --------------------------- | ----- | ------------------- | ------------------------------------------------------------- |
| 1   | id          | SERIAL (INTEGER) | PK                          | Tidak | Auto increment      | ID unik menu                                                  |
| 2   | branchId    | INTEGER          | FK                          | Tidak | -                   | Referensi ke `Branch.id`                                      |
| 3   | name        | TEXT             | UNIQUE (bersama `branchId`) | Tidak | -                   | Nama menu                                                     |
| 4   | description | TEXT             | -                           | Ya    | -                   | Deskripsi menu                                                |
| 5   | price       | INTEGER          | -                           | Tidak | -                   | Harga menu (rupiah), dapat bernilai 0                         |
| 6   | category    | TEXT             | -                           | Tidak | `'Makanan'`         | Kategori menu: `Makanan`, `Minuman`, `Snack`, atau `Tambahan` |
| 7   | aliases     | TEXT[]           | -                           | Ya    | Array kosong        | Nama lain menu                                                |
| 8   | isActive    | BOOLEAN          | -                           | Tidak | `true`              | Status aktif menu                                             |
| 9   | createdAt   | TIMESTAMP        | -                           | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                             |
| 10  | updatedAt   | TIMESTAMP        | -                           | Tidak | -                   | Waktu data terakhir diubah                                    |

**Foreign Key**

| Kolom    | Referensi  | ON DELETE | ON UPDATE |
| -------- | ---------- | --------- | --------- |
| branchId | Branch(id) | RESTRICT  | CASCADE   |

---

## 6. Tabel `RecipeItem`

Menyimpan resep menu, yaitu bahan baku beserta jumlah yang dibutuhkan untuk setiap menu.

| No  | Nama Kolom   | Tipe Data        | Key                                            | Null  | Default        | Keterangan                       |
| --- | ------------ | ---------------- | ---------------------------------------------- | ----- | -------------- | -------------------------------- |
| 1   | id           | SERIAL (INTEGER) | PK                                             | Tidak | Auto increment | ID unik item resep               |
| 2   | branchId     | INTEGER          | FK (komposit)                                  | Tidak | -              | Cabang pemilik resep             |
| 3   | menuId       | INTEGER          | FK (komposit), UNIQUE (bersama `ingredientId`) | Tidak | -              | Referensi ke `Menu.id`           |
| 4   | ingredientId | INTEGER          | FK (komposit), UNIQUE (bersama `menuId`)       | Tidak | -              | Referensi ke `Ingredient.id`     |
| 5   | qty          | NUMERIC(18,3)    | -                                              | Tidak | -              | Jumlah bahan baku per porsi menu |

**Foreign Key**

| Kolom                  | Referensi                | ON DELETE | ON UPDATE |
| ---------------------- | ------------------------ | --------- | --------- |
| branchId, ingredientId | Ingredient(branchId, id) | RESTRICT  | CASCADE   |
| branchId, menuId       | Menu(branchId, id)       | CASCADE   | CASCADE   |

---

## 7. Tabel `Sale`

Menyimpan transaksi penjualan (header transaksi) per cabang, baik dari kasir maupun dari pesanan WhatsApp.

| No  | Nama Kolom    | Tipe Data            | Key | Null  | Default             | Keterangan                                                            |
| --- | ------------- | -------------------- | --- | ----- | ------------------- | --------------------------------------------------------------------- |
| 1   | id            | SERIAL (INTEGER)     | PK  | Tidak | Auto increment      | ID unik penjualan                                                     |
| 2   | branchId      | INTEGER              | FK  | Tidak | -                   | Referensi ke `Branch.id`                                              |
| 3   | source        | SaleSource (ENUM)    | -   | Tidak | `'KASIR'`           | Sumber transaksi (seluruh data bernilai `KASIR`)                      |
| 4   | customerName  | TEXT                 | -   | Ya    | -                   | Nama pelanggan (kosong pada data saat ini)                            |
| 5   | status        | SaleStatus (ENUM)    | -   | Ya    | -                   | Status transaksi (`LUNAS` atau `BON_PEGAWAI` pada data)               |
| 6   | paidAmount    | INTEGER              | -   | Tidak | `0`                 | Jumlah yang sudah dibayar (rupiah). Bernilai 0 untuk bon pegawai      |
| 7   | paymentMethod | PaymentMethod (ENUM) | -   | Ya    | -                   | Metode pembayaran: `CASH` atau `QRIS`. Kosong untuk bon pegawai       |
| 8   | room          | Room (ENUM)          | -   | Ya    | -                   | Ruangan: `REG`, `REG PS5`, `VIP`, `VVIP`, `VVIP+`, `LOBBY`, `PEGAWAI` |
| 9   | billingNo     | INTEGER              | -   | Ya    | -                   | Nomor billing. `-1` = LOBBY, `-2` = bon pegawai                       |
| 10  | note          | TEXT                 | -   | Ya    | -                   | Catatan transaksi (kosong pada data saat ini)                         |
| 11  | businessDate  | DATE                 | -   | Tidak | -                   | Tanggal operasional dari Excel (1 Agustus - 31 Oktober 2026)          |
| 12  | orderedAt     | TIMESTAMP            | -   | Tidak | -                   | Waktu pesanan dalam UTC (WITA dikurangi 8 jam)                        |
| 13  | total         | INTEGER              | -   | Tidak | -                   | Total transaksi (rupiah), sama dengan jumlah `SaleItem.lineTotal`     |
| 14  | createdById   | INTEGER              | FK  | Tidak | -                   | Referensi ke `User.id`                                                |
| 15  | createdAt     | TIMESTAMP            | -   | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                                     |
| 16  | updatedAt     | TIMESTAMP            | -   | Tidak | -                   | Waktu data terakhir diubah                                            |

**Foreign Key**

| Kolom       | Referensi  | ON DELETE | ON UPDATE |
| ----------- | ---------- | --------- | --------- |
| branchId    | Branch(id) | RESTRICT  | CASCADE   |
| createdById | User(id)   | RESTRICT  | CASCADE   |

---

## 8. Tabel `SaleItem`

Menyimpan rincian item (detail transaksi) dari setiap penjualan.

| No  | Nama Kolom | Tipe Data        | Key | Null  | Default        | Keterangan                           |
| --- | ---------- | ---------------- | --- | ----- | -------------- | ------------------------------------ |
| 1   | id         | SERIAL (INTEGER) | PK  | Tidak | Auto increment | ID unik item penjualan               |
| 2   | saleId     | INTEGER          | FK  | Tidak | -              | Referensi ke `Sale.id`               |
| 3   | menuId     | INTEGER          | FK  | Tidak | -              | Referensi ke `Menu.id`               |
| 4   | qty        | NUMERIC(18,3)    | -   | Tidak | -              | Jumlah menu yang dipesan             |
| 5   | unitPrice  | NUMERIC(18,2)    | -   | Tidak | -              | Harga satuan saat transaksi (rupiah) |
| 6   | lineTotal  | INTEGER          | -   | Tidak | -              | Total harga baris item (rupiah)      |

**Foreign Key**

| Kolom  | Referensi | ON DELETE | ON UPDATE |
| ------ | --------- | --------- | --------- |
| saleId | Sale(id)  | CASCADE   | CASCADE   |
| menuId | Menu(id)  | RESTRICT  | CASCADE   |

---

## 9. Tabel `WaMessage`

Menyimpan seluruh pesan WhatsApp yang masuk beserta hasil klasifikasi dan balasannya.

> **Data dummy:** seluruh isi tabel ini adalah data dummy hasil generate, bukan data pelanggan asli.

| No  | Nama Kolom   | Tipe Data            | Key    | Null  | Default             | Keterangan                                             |
| --- | ------------ | -------------------- | ------ | ----- | ------------------- | ------------------------------------------------------ |
| 1   | id           | SERIAL (INTEGER)     | PK     | Tidak | Auto increment      | ID unik pesan                                          |
| 2   | branchId     | INTEGER              | FK     | Tidak | -                   | Referensi ke `Branch.id`                               |
| 3   | waNumber     | TEXT                 | -      | Tidak | -                   | Nomor WhatsApp pengirim                                |
| 4   | waMessageId  | TEXT                 | UNIQUE | Ya    | -                   | ID pesan WhatsApp                                      |
| 5   | text         | TEXT                 | -      | Tidak | -                   | Isi pesan                                              |
| 6   | intent       | MessageIntent (ENUM) | -      | Tidak | -                   | Klasifikasi: `ORDER`, `QUESTION`, `COMPLAINT`, `OTHER` |
| 7   | aiStatus     | TEXT                 | -      | Tidak | `'OK'`              | Status pemrosesan AI (seluruh data `OK`)               |
| 8   | reply        | TEXT                 | -      | Ya    | -                   | Balasan ke pelanggan                                   |
| 9   | resolvedAt   | TIMESTAMP            | -      | Ya    | -                   | Waktu komplain ditangani (hanya untuk `COMPLAINT`)     |
| 10  | resolvedNote | TEXT                 | -      | Ya    | -                   | Catatan penanganan komplain                            |
| 11  | createdAt    | TIMESTAMP            | -      | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                      |
| 12  | updatedAt    | TIMESTAMP            | -      | Tidak | -                   | Waktu data terakhir diubah                             |

**Foreign Key**

| Kolom    | Referensi  | ON DELETE | ON UPDATE |
| -------- | ---------- | --------- | --------- |
| branchId | Branch(id) | RESTRICT  | CASCADE   |

---

## 10. Tabel `OrderDraft`

Menyimpan draf pesanan dari WhatsApp sebelum dikonfirmasi menjadi transaksi penjualan.

> **Data dummy:** seluruh isi tabel ini adalah data dummy hasil generate, bukan data pelanggan asli.

| No  | Nama Kolom  | Tipe Data          | Key        | Null  | Default             | Keterangan                                                                        |
| --- | ----------- | ------------------ | ---------- | ----- | ------------------- | --------------------------------------------------------------------------------- |
| 1   | id          | SERIAL (INTEGER)   | PK         | Tidak | Auto increment      | ID unik draf pesanan                                                              |
| 2   | branchId    | INTEGER            | FK         | Tidak | -                   | Referensi ke `Branch.id`                                                          |
| 3   | waNumber    | TEXT               | -          | Tidak | -                   | Nomor WhatsApp pengirim                                                           |
| 4   | waMessageId | TEXT               | UNIQUE     | Ya    | -                   | ID pesan WhatsApp                                                                 |
| 5   | rawText     | TEXT               | -          | Tidak | -                   | Isi pesan asli dari pelanggan                                                     |
| 6   | parsedJson  | JSONB              | -          | Ya    | -                   | Hasil penguraian pesan menjadi data pesanan                                       |
| 7   | reply       | TEXT               | -          | Ya    | -                   | Balasan yang dikirim ke pelanggan                                                 |
| 8   | aiStatus    | TEXT               | -          | Tidak | `'OK'`              | Status pemrosesan AI (seluruh data `OK`)                                          |
| 9   | status      | DraftStatus (ENUM) | -          | Tidak | `'PENDING'`         | Status draf (seluruh data `PENDING`)                                              |
| 10  | saleId      | INTEGER            | FK, UNIQUE | Ya    | -                   | Referensi ke `Sale.id` setelah draf menjadi penjualan (kosong pada data saat ini) |
| 11  | messageId   | INTEGER            | FK, UNIQUE | Ya    | -                   | Referensi ke `WaMessage.id`, pesan asal draf                                      |
| 12  | createdAt   | TIMESTAMP          | -          | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                                                 |
| 13  | updatedAt   | TIMESTAMP          | -          | Tidak | -                   | Waktu data terakhir diubah                                                        |

**Foreign Key**

| Kolom     | Referensi     | ON DELETE | ON UPDATE |
| --------- | ------------- | --------- | --------- |
| branchId  | Branch(id)    | RESTRICT  | CASCADE   |
| saleId    | Sale(id)      | SET NULL  | CASCADE   |
| messageId | WaMessage(id) | SET NULL  | CASCADE   |

**Struktur `parsedJson`**

```json
{
  "items": [
    { "menuId": 10, "name": "AQUA", "qty": 1, "price": 5000, "subtotal": 5000 }
  ],
  "note": null,
  "total": 5000
}
```

> **Perhatian:** `menuId` di dalam `parsedJson` belum sesuai dengan `Menu.id` pada data saat ini. ID yang benar adalah `menuId + 1` untuk cabang 1 dan `menuId + 2` untuk cabang 2. Gunakan `name` dan `branchId` untuk mencocokkan menu.

---

## 11. Tabel `AiLog`

Menyimpan log pemrosesan AI, yaitu input dan output pada setiap tahap.

> **Data dummy:** seluruh isi tabel ini adalah data dummy hasil generate, bukan data pelanggan asli.

| No  | Nama Kolom | Tipe Data        | Key | Null  | Default             | Keterangan                                                       |
| --- | ---------- | ---------------- | --- | ----- | ------------------- | ---------------------------------------------------------------- |
| 1   | id         | SERIAL (INTEGER) | PK  | Tidak | Auto increment      | ID unik log                                                      |
| 2   | branchId   | INTEGER          | FK  | Ya    | -                   | Referensi ke `Branch.id`                                         |
| 3   | kind       | TEXT             | -   | Tidak | -                   | Jenis proses: `classify_intent`, `parse_order`, `generate_reply` |
| 4   | input      | JSONB            | -   | Ya    | -                   | Data masukan, strukturnya bergantung pada `kind`                 |
| 5   | output     | JSONB            | -   | Ya    | -                   | Hasil proses, strukturnya bergantung pada `kind`                 |
| 6   | createdAt  | TIMESTAMP        | -   | Tidak | `CURRENT_TIMESTAMP` | Waktu log dibuat                                                 |

**Foreign Key**

| Kolom    | Referensi  | ON DELETE | ON UPDATE |
| -------- | ---------- | --------- | --------- |
| branchId | Branch(id) | SET NULL  | CASCADE   |

**Struktur `input` dan `output`**

| kind              | Kunci `input`                                | Kunci `output`                       |
| ----------------- | -------------------------------------------- | ------------------------------------ |
| `classify_intent` | `text`, `waNumber`, `waMessageId`            | `intent` (huruf kecil), `confidence` |
| `parse_order`     | `messageId`, `text`, `waMessageId`           | `items`, `note`, `total`             |
| `generate_reply`  | `messageId`, `intent`, `text`, `waMessageId` | `reply`                              |

---

## 12. Tabel `StockIn`

Menyimpan data penerimaan stok bahan baku (header barang masuk) per cabang.

| No  | Nama Kolom  | Tipe Data        | Key | Null  | Default             | Keterangan                                          |
| --- | ----------- | ---------------- | --- | ----- | ------------------- | --------------------------------------------------- |
| 1   | id          | SERIAL (INTEGER) | PK  | Tidak | Auto increment      | ID unik penerimaan stok                             |
| 2   | branchId    | INTEGER          | FK  | Tidak | -                   | Referensi ke `Branch.id`                            |
| 3   | supplier    | TEXT             | -   | Ya    | -                   | Nama pemasok (kosong pada data saat ini)            |
| 4   | note        | TEXT             | -   | Ya    | -                   | Catatan penerimaan stok (kosong pada data saat ini) |
| 5   | date        | DATE             | -   | Tidak | -                   | Tanggal stok diterima                               |
| 6   | createdById | INTEGER          | FK  | Tidak | -                   | Referensi ke `User.id`                              |
| 7   | createdAt   | TIMESTAMP        | -   | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                   |

**Foreign Key**

| Kolom       | Referensi  | ON DELETE | ON UPDATE |
| ----------- | ---------- | --------- | --------- |
| branchId    | Branch(id) | RESTRICT  | CASCADE   |
| createdById | User(id)   | RESTRICT  | CASCADE   |

---

## 13. Tabel `StockInItem`

Menyimpan rincian bahan baku yang diterima pada setiap penerimaan stok.

| No  | Nama Kolom   | Tipe Data        | Key | Null  | Default        | Keterangan                      |
| --- | ------------ | ---------------- | --- | ----- | -------------- | ------------------------------- |
| 1   | id           | SERIAL (INTEGER) | PK  | Tidak | Auto increment | ID unik item penerimaan stok    |
| 2   | stockInId    | INTEGER          | FK  | Tidak | -              | Referensi ke `StockIn.id`       |
| 3   | ingredientId | INTEGER          | FK  | Tidak | -              | Referensi ke `Ingredient.id`    |
| 4   | qty          | NUMERIC(18,3)    | -   | Tidak | -              | Jumlah bahan baku yang diterima |
| 5   | unitCost     | INTEGER          | -   | Ya    | -              | Harga beli per satuan (rupiah)  |

**Foreign Key**

| Kolom        | Referensi      | ON DELETE | ON UPDATE |
| ------------ | -------------- | --------- | --------- |
| stockInId    | StockIn(id)    | CASCADE   | CASCADE   |
| ingredientId | Ingredient(id) | RESTRICT  | CASCADE   |

---

## 14. Tabel `StockOpname`

Menyimpan data pelaksanaan stock opname (penghitungan fisik stok bahan baku) per cabang.

| No  | Nama Kolom     | Tipe Data        | Key | Null  | Default             | Keterangan                                                               |
| --- | -------------- | ---------------- | --- | ----- | ------------------- | ------------------------------------------------------------------------ |
| 1   | id             | SERIAL (INTEGER) | PK  | Tidak | Auto increment      | ID unik stock opname                                                     |
| 2   | branchId       | INTEGER          | FK  | Tidak | -                   | Referensi ke `Branch.id`                                                 |
| 3   | opnameDate     | DATE             | -   | Tidak | -                   | Tanggal penghitungan fisik stok                                          |
| 4   | periodStart    | DATE             | -   | Tidak | -                   | Tanggal awal periode analisis                                            |
| 5   | periodEnd      | DATE             | -   | Tidak | -                   | Tanggal akhir periode analisis                                           |
| 6   | staffName      | TEXT             | -   | Ya    | -                   | Nama staf yang melakukan opname                                          |
| 7   | note           | TEXT             | -   | Ya    | -                   | Catatan opname                                                           |
| 8   | analysisSource | TEXT             | -   | Tidak | `'IMPORT'`          | Sumber data analisis (seluruh data `SEED`, dari laporan opname historis) |
| 9   | createdById    | INTEGER          | FK  | Tidak | -                   | Referensi ke `User.id`                                                   |
| 10  | createdAt      | TIMESTAMP        | -   | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                                        |

**Foreign Key**

| Kolom       | Referensi  | ON DELETE | ON UPDATE |
| ----------- | ---------- | --------- | --------- |
| branchId    | Branch(id) | RESTRICT  | CASCADE   |
| createdById | User(id)   | RESTRICT  | CASCADE   |

---

## 15. Tabel `StockOpnameItem`

Menyimpan rincian hasil stock opname per bahan baku, yaitu perbandingan stok sistem dengan stok fisik.

| No  | Nama Kolom   | Tipe Data        | Key                                 | Null  | Default        | Keterangan                                               |
| --- | ------------ | ---------------- | ----------------------------------- | ----- | -------------- | -------------------------------------------------------- |
| 1   | id           | SERIAL (INTEGER) | PK                                  | Tidak | Auto increment | ID unik item stock opname                                |
| 2   | opnameId     | INTEGER          | FK, UNIQUE (bersama `ingredientId`) | Tidak | -              | Referensi ke `StockOpname.id`                            |
| 3   | ingredientId | INTEGER          | FK, UNIQUE (bersama `opnameId`)     | Tidak | -              | Referensi ke `Ingredient.id`                             |
| 4   | grossQty     | NUMERIC(18,3)    | -                                   | Tidak | -              | Jumlah bahan baku tersedia pada periode analisis         |
| 5   | usedQty      | NUMERIC(18,3)    | -                                   | Tidak | -              | Jumlah bahan baku terpakai pada periode analisis         |
| 6   | systemQty    | NUMERIC(18,3)    | -                                   | Tidak | -              | Stok menurut sistem: `grossQty - usedQty`                |
| 7   | physicalQty  | NUMERIC(18,3)    | -                                   | Tidak | -              | Stok hasil penghitungan fisik                            |
| 8   | diff         | NUMERIC(18,3)    | -                                   | Tidak | -              | Selisih: `physicalQty - systemQty`                       |
| 9   | isAnomaly    | BOOLEAN          | -                                   | Tidak | `false`        | Penanda anomali (seluruh data `false`, belum dianalisis) |
| 10  | explanation  | TEXT             | -                                   | Ya    | -              | Penjelasan penyebab selisih (kosong pada data saat ini)  |
| 11  | adjustedAt   | TIMESTAMP        | -                                   | Ya    | -              | Waktu penyesuaian stok dilakukan                         |

**Foreign Key**

| Kolom        | Referensi       | ON DELETE | ON UPDATE |
| ------------ | --------------- | --------- | --------- |
| opnameId     | StockOpname(id) | CASCADE   | CASCADE   |
| ingredientId | Ingredient(id)  | RESTRICT  | CASCADE   |

---

## 16. Tabel `StockReject`

Menyimpan catatan bahan baku yang ditolak, rusak, atau terbuang (reject) per cabang.

| No  | Nama Kolom   | Tipe Data           | Key | Null  | Default             | Keterangan                                               |
| --- | ------------ | ------------------- | --- | ----- | ------------------- | -------------------------------------------------------- |
| 1   | id           | SERIAL (INTEGER)    | PK  | Tidak | Auto increment      | ID unik catatan reject                                   |
| 2   | branchId     | INTEGER             | FK  | Tidak | -                   | Referensi ke `Branch.id`                                 |
| 3   | ingredientId | INTEGER             | FK  | Tidak | -                   | Referensi ke `Ingredient.id`                             |
| 4   | qty          | NUMERIC(18,3)       | -   | Tidak | -                   | Jumlah bahan baku yang di-reject                         |
| 5   | menuId       | INTEGER             | FK  | Ya    | -                   | Referensi ke `Menu.id`, menu terkait (jika ada)          |
| 6   | menuQty      | NUMERIC(18,3)       | -   | Ya    | -                   | Jumlah porsi menu yang di-reject (jika ada)              |
| 7   | reason       | RejectReason (ENUM) | -   | Tidak | -                   | Alasan reject: `RUSAK`, `BUSUK`, `KADALUARSA`, `LAINNYA` |
| 8   | note         | TEXT                | -   | Ya    | -                   | Catatan tambahan                                         |
| 9   | date         | DATE                | -   | Tidak | -                   | Tanggal kejadian reject                                  |
| 10  | createdById  | INTEGER             | FK  | Tidak | -                   | Referensi ke `User.id`                                   |
| 11  | createdAt    | TIMESTAMP           | -   | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                        |

**Foreign Key**

| Kolom        | Referensi      | ON DELETE | ON UPDATE |
| ------------ | -------------- | --------- | --------- |
| branchId     | Branch(id)     | RESTRICT  | CASCADE   |
| ingredientId | Ingredient(id) | RESTRICT  | CASCADE   |
| menuId       | Menu(id)       | RESTRICT  | CASCADE   |
| createdById  | User(id)       | RESTRICT  | CASCADE   |

---

## 17. Tabel `StockMovement`

Menyimpan riwayat mutasi stok bahan baku per cabang: stok awal, stok masuk, penjualan, reject, dan penyesuaian opname.

| No  | Nama Kolom    | Tipe Data           | Key                         | Null  | Default             | Keterangan                                             |
| --- | ------------- | ------------------- | --------------------------- | ----- | ------------------- | ------------------------------------------------------ |
| 1   | id            | SERIAL (INTEGER)    | PK                          | Tidak | Auto increment      | ID unik pergerakan stok                                |
| 2   | branchId      | INTEGER             | FK                          | Tidak | -                   | Referensi ke `Branch.id`                               |
| 3   | ingredientId  | INTEGER             | FK (komposit)               | Tidak | -                   | Referensi ke `Ingredient.id`                           |
| 4   | type          | MovementType (ENUM) | -                           | Tidak | -                   | Jenis mutasi stok                                      |
| 5   | qty           | NUMERIC(18,3)       | -                           | Tidak | -                   | Jumlah mutasi. Positif = masuk, negatif = keluar       |
| 6   | saleItemId    | INTEGER             | FK                          | Ya    | -                   | Referensi ke `SaleItem.id`, terisi untuk `SALE`        |
| 7   | stockInItemId | INTEGER             | FK, UNIQUE                  | Ya    | -                   | Referensi ke `StockInItem.id`, terisi untuk `STOCK_IN` |
| 8   | stockRejectId | INTEGER             | FK, UNIQUE                  | Ya    | -                   | Referensi ke `StockReject.id`, terisi untuk `REJECT`   |
| 9   | sourceKey     | TEXT                | UNIQUE (bersama `branchId`) | Ya    | -                   | Kunci sumber mutasi untuk mencegah duplikasi           |
| 10  | note          | TEXT                | -                           | Ya    | -                   | Catatan pergerakan stok                                |
| 11  | createdById   | INTEGER             | FK                          | Ya    | -                   | Referensi ke `User.id`, pengguna yang mencatat         |
| 12  | occurredAt    | TIMESTAMP           | -                           | Tidak | -                   | Waktu pergerakan stok terjadi                          |
| 13  | createdAt     | TIMESTAMP           | -                           | Tidak | `CURRENT_TIMESTAMP` | Waktu data dibuat                                      |

**Foreign Key**

| Kolom                  | Referensi                | ON DELETE | ON UPDATE |
| ---------------------- | ------------------------ | --------- | --------- |
| branchId               | Branch(id)               | RESTRICT  | CASCADE   |
| branchId, ingredientId | Ingredient(branchId, id) | RESTRICT  | CASCADE   |
| saleItemId             | SaleItem(id)             | RESTRICT  | CASCADE   |
| stockInItemId          | StockInItem(id)          | RESTRICT  | CASCADE   |
| stockRejectId          | StockReject(id)          | RESTRICT  | CASCADE   |
| createdById            | User(id)                 | SET NULL  | CASCADE   |

**Jenis mutasi**

| type         | Arah qty          | Format `sourceKey`                                  |
| ------------ | ----------------- | --------------------------------------------------- |
| `INITIAL`    | Masuk             | `opname-init:<branchId>:<ingredientId>`             |
| `STOCK_IN`   | Masuk             | `SEED:STOCKIN:<branchId>:<stockInItemId>`           |
| `SALE`       | Keluar            | `SALE:<saleItemId>:<ingredientId>`                  |
| `REJECT`     | Keluar            | `REJECT:<stockRejectId>`                            |
| `ADJUSTMENT` | Masuk atau keluar | `opname-adj:<branchId>:<opnameDate>:<ingredientId>` |

---

## Daftar ENUM

| ENUM          | Nilai yang didefinisikan                                     | Muncul di CSV          |
| ------------- | ------------------------------------------------------------ | ---------------------- |
| Role          | `KASIR`, `OWNER`                                             | Semua                  |
| BaseUnit      | `GRAM`, `ML`, `PCS`                                          | `GRAM`, `PCS`          |
| MovementType  | `INITIAL`, `STOCK_IN`, `SALE`, `REJECT`, `ADJUSTMENT`        | Semua                  |
| SaleSource    | `KASIR`, `WHATSAPP`                                          | `KASIR`                |
| SaleStatus    | `LUNAS`, `BELUM_LUNAS`, `BON_PEGAWAI`, `FREE_OWNER`, `FREE`  | `LUNAS`, `BON_PEGAWAI` |
| PaymentMethod | `CASH`, `QRIS`                                               | Semua                  |
| Room          | `REG`, `REG PS5`, `VIP`, `VVIP`, `VVIP+`, `LOBBY`, `PEGAWAI` | Semua                  |
| DraftStatus   | `PENDING`, `CONFIRMED`, `REJECTED`                           | `PENDING`              |
| MessageIntent | `ORDER`, `QUESTION`, `COMPLAINT`, `OTHER`                    | Semua                  |
| RejectReason  | `RUSAK`, `BUSUK`, `KADALUARSA`, `LAINNYA`                    | Semua                  |

---

## Catatan

- Kolom `updatedAt` diisi oleh aplikasi, bukan oleh database.
