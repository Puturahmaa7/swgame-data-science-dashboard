# SW Transform

Script untuk membersihkan dan memformat file RAW transaksi harian **SW 1** dan **SW 2** menjadi file **CLEAN** (1 sheet per hari) yang siap diimpor ke database, beserta **file LOG** berisi hal-hal yang perlu dicek manual.

## Isi folder

```
Cleaning/
├── sw_transform.py              # script utama
├── prices.json                  # harga satuan per menu (wajib)
├── SW_1_AGUSTUS.xlsx            # file RAW (input)
├── SW_1_SEPTEMBER.xlsx
├── SW_1_OKTOBER.xlsx
├── SW_2_AGUSTUS.xlsx
├── SW_2_SEPTEMBER.xlsx
├── SW_2_OKTOBER.xlsx
└── Output/                      # dibuat otomatis
    ├── SW_1_AGUSTUS_CLEAN.xlsx      # hasil CLEAN
    └── SW_1_AGUSTUS_CLEAN_LOG.xlsx  # log koreksi
```

## Persiapan

1. Python 3.8 atau lebih baru.
2. Install dependensi:

   ```bash
   pip install openpyxl
   ```

3. Pastikan `prices.json` berada **satu folder** dengan `sw_transform.py`. Isinya pasangan nama menu dan harga satuan, contoh:

   ```json
   { "AQUA": 4000, "CHITATO": 3000, "SIIP": 1000 }
   ```

## Cara menjalankan

```bash
python sw_transform.py NAMA_FILE_RAW.xlsx NAMA_FILE_HASIL.xlsx
```

Contoh:

```bash
python sw_transform.py SW_1_AGUSTUS.xlsx SW_1_AGUSTUS_CLEAN.xlsx
python sw_transform.py SW_2_AGUSTUS.xlsx SW_2_AGUSTUS_CLEAN.xlsx
```

Catatan penting:

- **Nama file RAW harus mengandung `SW_1` atau `SW_2`.** Dari situ script menentukan shift/cabang dan kode ID transaksi. Jika tidak mengandung `SW_1`, dianggap shift 2.
- Hasil **selalu disimpan di folder `Output/`** (dibuat otomatis), apa pun path yang ditulis di argumen kedua. Hanya nama file-nya yang dipakai.
- Beri nama hasil berawalan `SW_1_...` / `SW_2_...` agar bisa dipakai langsung oleh `import-sales.ts` (kode cabang dibaca dari nama file).

Jalankan semua file sekaligus (PowerShell):

```powershell
foreach ($f in Get-ChildItem SW_*.xlsx) {
  python sw_transform.py $f.Name ($f.BaseName + "_CLEAN.xlsx")
}
```

Atau bash:

```bash
for f in SW_*.xlsx; do python sw_transform.py "$f" "${f%.xlsx}_CLEAN.xlsx"; done
```

Setelah selesai, terminal menampilkan lokasi hasil, jumlah catatan log, dan jumlah transaksi yang perlu dicek. Menu yang tidak dikenali ditampilkan sebagai peringatan di stderr.

## Format file RAW yang dibaca

- 1 sheet = 1 hari. Nama sheet adalah nomor hari (`1`, `2`, ...), tanggal di `A1`. Nomor hari dari nama sheet dipakai karena tanggal di A1 kadang tidak sesuai.
- Data transaksi mulai baris 4, kolom A sampai J:

| Kolom | Isi                                                                          |
| ----- | ---------------------------------------------------------------------------- |
| A     | Nama pegawai                                                                 |
| B     | No billing                                                                   |
| C     | Header ruangan (`VIP`, `VVIP`, `VVIP+`, `REG`, `REG PS5`) atau nama menu     |
| D     | Jumlah                                                                       |
| E     | Jam datang (sheet yang E3-nya berisi `HARGA` dianggap tidak punya kolom ini) |
| H     | Pembayaran QR                                                                |
| I     | Pembayaran Cash                                                              |
| J     | Info/keterangan                                                              |

- Reject ada di kolom K sampai M (nama menu, jumlah, catatan).
- BON PEGAWAI ada di kolom L sampai Q. Nama pegawai di header kolom (baris 2 untuk SW 2, baris 3 untuk SW 1), menu di baris bawahnya.

## Cara kerja cleaning

### 1. Satu transaksi = satu pegawai + satu billing + satu ruangan

Baris kosong memutus blok. Jika pegawai, billing, atau ruangan berubah di tengah blok, item berikutnya otomatis menjadi **transaksi baru** (dicatat di log sebagai `TRANSAKSI_DIPISAH`). Setelah semua transaksi terbentuk, script memvalidasi bahwa tidak ada transaksi yang tercampur. Jika ada, proses **dihentikan** dengan error supaya data salah tidak lolos.

### 2. Penentuan billing dan ruangan

- Ruangan `LOBBY` selalu memakai billing **-1**.
- Nama pegawai tanpa billing dan ruangan dianggap `LOBBY`. Kolom billing yang berisi nama (bukan angka) juga dianggap `LOBBY`. Keduanya dicatat sebagai `LOBBY_DITEBAK`.
- Billing yang ditulis teks (misal `12 > 13`) diambil angka pertamanya (`BILLING_TEKS`).
- BON PEGAWAI memakai billing **-2** dan ruangan `PEGAWAI`.

### 3. Penyeragaman nama

- **Pegawai:** huruf besar, tanda baca dibuang, spasi dirapikan, lalu diterapkan `NAME_ALIAS`. Nama kosong menjadi `ANONIM`.
- **Menu:** dicocokkan ke `prices.json` lewat `MENU_ALIAS`, lalu pencocokan tanpa spasi. Teks yang bukan menu dikenal **dibuang** dan dicatat sebagai `MENU_DIBUANG`. Jika itu sebenarnya menu baru, tambahkan ke `prices.json` atau `MENU_ALIAS`.
- Baris `PLUS` dibuang dari hasil, tetapi **tetap memakai satu nomor ID** (`BARIS_PLUS_DIBUANG`).

### 4. Harga dan pembayaran

- Harga baris = harga satuan di `prices.json` x jumlah. Harga di RAW tidak dipakai.
- Pembayaran dibaca dari kolom H (QR) dan I (Cash) pada baris item. Isi salah satunya menutup transaksi.
  - Hanya H terisi: **QR**.
  - Hanya I terisi: **Cash**.
  - Keduanya terisi atau tidak ada pembayaran sama sekali: **Cash**, lunas sebesar total item.
- Total transaksi ditulis di **baris item terakhir**, di kolom `QR` atau `Cash`, dengan keterangan `LUNAS`.
- Satu pembayaran yang menutup beberapa transaksi hasil pecahan dibagi ke semuanya (`PAY_DIBAGI_TRANSAKSI`).
- Jika pembayaran berupa rumus Excel, script memeriksa apakah baris yang dirujuk sama dengan baris item transaksi (`RUMUS_TIDAK_SESUAI`).

### 5. Jam pesanan

- Jam dibaca dari header ruangan (kolom E). Format yang diterima: `15.25`, `15:25`, `1525`. Excel sering salah membaca `12.10` sebagai tanggal 12 Oktober, jadi untuk nilai tanggal dipakai hari = jam, bulan = menit.
- Jam kosong diisi dari item berikutnya. Jika masih kosong, dipakai jam default: **10:00** untuk shift 1 dan **23:00** untuk shift 2 (`JAM_DITEBAK`).

### 6. ID transaksi

Format `SWG{shift}-{YYYYMMDD}-{urut 4 digit}`, contoh `SWG1-20260801-0001`. Nomor urut terus naik per hari, dan nomor yang dipakai baris `PLUS` dilewati.

### 7. Reject

Diambil dari kolom K sampai M. Baris rekap (`TOTAL CASH`, `PATTY CASH`, `CLOSING`, dst.) dilewati. Nama menu dicocokkan dari kata awal yang terpanjang, sisa teks menjadi catatan. Jumlah diambil dari kolom M lalu L, default 1. Hasilnya ditulis di tabel `REJECT` pada kolom O sampai Q di sheet yang sama.

## Format file CLEAN

Kolom A sampai M:

| Kolom | Isi                                     |
| ----- | --------------------------------------- |
| A     | ID Transaksi                            |
| B     | Nama Pegawai                            |
| C     | No Billing                              |
| D     | Ruangan                                 |
| E     | Pesanan                                 |
| F     | Jumlah                                  |
| G     | Waktu Pemesanan                         |
| H     | Harga (satuan x jumlah)                 |
| I     | Pay                                     |
| J     | QR                                      |
| K     | Cash                                    |
| L     | Catatan                                 |
| M     | Keterangan (`LUNAS` atau `BON_PEGAWAI`) |

Transaksi dipisahkan satu baris kosong. Tabel REJECT ada di kolom O sampai Q.

## File LOG

`*_CLEAN_LOG.xlsx` berisi dua sheet:

- **Log koreksi:** daftar temuan, diurutkan berdasarkan prioritas lalu sheet. Kolom terakhir (`Koreksi manual`) dipakai untuk mencatat hasil pengecekan.
- **Ringkasan:** jumlah temuan per kode.

| Prioritas | Kode                                                                                                                                                                                                               |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| TINGGI    | `PAY_TIDAK_ADA`, `PAY_QR_CASH_KEDUANYA`, `PAY_ANGKA_DI_TENGAH_BLOK`, `LANJUTAN_SETELAH_PAY_TENGAH`, `RUMUS_TIDAK_SESUAI`, `PAY_TEKS`, `PAY_DIBAGI_TRANSAKSI`, `MENU_DIBUANG`, `KETERANGAN_RAW`, `KOLOM_PAY_TERISI` |
| SEDANG    | `LOBBY_DITEBAK`, `BILLING_TEKS`, `JAM_DITEBAK`, `JAM_TIDAK_TERBACA`, `KUNJUNGAN_BARU_DI_BLOK`, `HEADER_DI_TENGAH_BLOK`, `TRANSAKSI_DIPISAH`, `BARIS_PLUS_DIBUANG`                                                  |
| RENDAH    | `REJECT_DIPARSE`, `NAMA_MIRIP`                                                                                                                                                                                     |

`NAMA_MIRIP` menandai dua nama pegawai yang penulisannya mirip (kemiripan 90% ke atas) tetapi belum disatukan. Jika memang orang yang sama, tambahkan ke `NAME_ALIAS`.

## Alur kerja yang disarankan

1. Jalankan script untuk setiap file RAW.
2. Buka file `_LOG.xlsx`, mulai dari prioritas **TINGGI**. Cocokkan dengan baris di file CLEAN (kolom `Baris di HASIL`) dan RAW, lalu perbaiki manual di file CLEAN.
3. Jika ada menu atau nama yang salah ketik, tambahkan ke `MENU_ALIAS` / `NAME_ALIAS` / `prices.json` di script, lalu jalankan ulang agar perbaikannya berlaku untuk semua file.
4. Setelah file CLEAN bersih, impor ke database:

   ```bash
   npx tsx import-sales.ts "./SW_1_AGUSTUS_CLEAN.xlsx" --dry-run
   npx tsx import-sales.ts "./SW_1_AGUSTUS_CLEAN.xlsx"
   ```

> Menjalankan ulang script akan **menimpa** file hasil dengan nama yang sama di `Output/`, termasuk koreksi manual yang sudah dibuat di file CLEAN. Simpan salinan atau ganti nama file jika sudah mengedit.

## Pengaturan di dalam script

| Konstanta                | Fungsi                                                                           |
| ------------------------ | -------------------------------------------------------------------------------- |
| `PRICES` (`prices.json`) | Harga satuan tiap menu                                                           |
| `MENU_ALIAS`             | Variasi penulisan menu di RAW ke nama baku                                       |
| `NAME_ALIAS`             | Variasi penulisan nama pegawai ke nama baku (kunci huruf besar tanpa tanda baca) |
| `ROOMS`                  | Isi kolom C yang dianggap header ruangan                                         |
| `LOBBY_BILL`             | Nomor billing untuk LOBBY (`-1`)                                                 |
| `RECAP`                  | Label rekap di kolom K sampai M yang tidak dihitung sebagai reject               |
