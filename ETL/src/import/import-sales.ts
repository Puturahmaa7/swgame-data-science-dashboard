// Mengimpor data penjualan harian dari Excel ke database.
//
// Data yang diproses:
// - User            : pegawai yang tercatat dalam transaksi
// - Sale            : transaksi penjualan
// - SaleItem        : detail menu yang terjual
// - StockReject     : data barang atau menu yang ditolak
// - StockMovement   : mutasi stok dari penjualan dan reject
//
// Parser Excel menggunakan sales-excel-parser.ts.
// Pembayaran disimpan menggunakan paymentMethod dan paidAmount.
// Nama ruangan disesuaikan dengan enum Room di Prisma.
//
// Cara menjalankan (dari folder ETL):
//   npx tsx import-sales.ts "../Cleaning/Output/SW_1_AGUSTUS_CLEAN.xlsx" --dry-run
//   npx tsx import-sales.ts "../Cleaning/Output/SW_1_AGUSTUS_CLEAN.xlsx"
//   npx tsx import-sales.ts "../Cleaning/Output/SW_1_AGUSTUS_CLEAN.xlsx" --force
//
// Kode cabang dibaca dari nama file.
// Contoh: SW_1_AGUSTUS_CLEAN.xlsx akan menggunakan CBG1.
// Gunakan --branch=CBG2 jika ingin menentukan cabang secara manual.
//
// Opsi --force digunakan untuk memproses ulang file yang sudah COMPLETED.
// Transaksi yang sudah tersimpan tidak dibuat ulang.
// Mutasi stok yang belum tercatat akan dilengkapi.

import {
  PrismaClient,
  Prisma,
  Role,
  RejectReason,
  ImportEntity,
  ImportStatus,
  MovementType,
  Room,
} from "@prisma/client";
import ExcelJS from "exceljs";
import bcrypt from "bcryptjs";
import crypto from "crypto";
import fs from "fs";
import path from "path";
import {
  parseSheet,
  normText,
  SheetReader,
  ParsedSheet,
  ParsedReject,
  YMD,
} from "D:/ASSETS ADSI/Cleaning/ETL/src/import/sales-excel-parser.ts";

const prisma = new PrismaClient();

// =====================================================
// KONFIGURASI
// =====================================================

// Waktu pada Excel menggunakan WITA (UTC+8).
// Sebelum disimpan ke database, waktu dikonversi ke UTC.
const TZ_OFFSET_HOURS = 8;

// Pegawai baru dibuat dalam kondisi nonaktif dan menggunakan password acak.
const NEW_STAFF_ACTIVE = false;

// Menyatukan variasi penulisan nama pegawai yang sudah diketahui.
// Semua nama menggunakan huruf besar.
const STAFF_ALIASES: Record<string, string> = {
  "0TS": "OTS", // Angka nol digunakan sebagai pengganti huruf O.
};

// Menyesuaikan nama menu di Excel dengan nama menu di database.
// Pemetaan ini masih berupa asumsi dan perlu diperiksa kembali.
const MENU_OVERRIDES: Record<string, string> = {
  TICTIC: "TICTIC",
  "AIR ES": "AIR ES",
};

// Daftar menu yang belum tersedia di database.
// Menu akan dibuat otomatis untuk cabang yang sedang diproses.
const MISSING_MENUS = [
  {
    name: "CHOCOLATOS",
    price: 1000,
    category: "Snack",
    aliases: [] as string[],
  },
  { name: "CHITATO", price: 3000, category: "Snack", aliases: [] as string[] },
  { name: "SIIP", price: 1000, category: "Snack", aliases: ["SIP"] },
  {
    name: "TEH HANGAT",
    price: 5000,
    category: "Minuman",
    aliases: [] as string[],
  },
  { name: "GULA", price: 1000, category: "Makanan", aliases: [] as string[] },
];

// Menghubungkan nama ruangan di Excel dengan enum Room pada Prisma.
// Prisma menggunakan nama enum, bukan nilai @map yang ditampilkan di database.
// Nama ruangan yang sesuai dengan enum akan dikenali secara otomatis.
// Tambahkan pemetaan di sini jika nama ruangan di Excel berbeda.
const ROOM_MAP: Record<string, Room> = {
  "REG PS5": Room.REG_PS5,
  "VVIP+": Room.VVIP_PLUS,
};

// =====================================================
// ARGUMEN PERINTAH
// =====================================================

const args = process.argv.slice(2);
const filePath = args.find((a) => !a.startsWith("--"));
const DRY_RUN = args.includes("--dry-run");
const FORCE = args.includes("--force");
const branchArg = args.find((a) => a.startsWith("--branch="))?.split("=")[1];

// =====================================================
// TIPE DATA DAN HELPER
// =====================================================

type ParsedSale = ParsedSheet["sales"][number];
type MenuRef = { id: number; name: string };
type Ing = { id: number; name: string; baseUnit: string; aliases: string[] };
type ItemRow = { id: number; menuId: number; qty: { toString(): string } };

const ROOM_VALUES = new Set<string>(Object.values(Room));

// Membulatkan angka hingga tiga angka di belakang koma.
const round3 = (n: number) => Math.round(n * 1000) / 1000;

// Menambahkan angka nol di depan jika nilainya kurang dari 10.
const pad = (n: number) => String(n).padStart(2, "0");

// Membuat identitas tanggal dalam format YYYYMMDD.
const dateKey = (d: YMD) => `${d.y}${pad(d.m)}${pad(d.d)}`;

// Mengubah tanggal menjadi objek Date pada pukul 00.00 UTC.
const dateUtc = (d: YMD) => new Date(Date.UTC(d.y, d.m - 1, d.d));

// Mengubah angka menjadi format mata uang Rupiah.
const rupiah = (n: number) => "Rp " + n.toLocaleString("id-ID");

// Mengonversi tanggal dan waktu WITA dari Excel menjadi UTC.
function orderedAt(d: YMD, hour: number, minute: number): Date {
  return new Date(Date.UTC(d.y, d.m - 1, d.d, hour - TZ_OFFSET_HOURS, minute));
}

// Mencocokkan nama ruangan dari Excel dengan enum Room.
// Pencocokan dilakukan menggunakan ROOM_MAP terlebih dahulu,
// kemudian dilanjutkan dengan nama enum yang tanda "_" diganti spasi.
function resolveRoom(raw: string | null | undefined): Room | null {
  if (!raw) return null;

  const k = normText(raw);

  if (ROOM_MAP[k]) return ROOM_MAP[k];

  for (const v of ROOM_VALUES) {
    if (normText(v.replace(/_/g, " ")) === k) return v as Room;
  }

  return null;
}

// Mengubah worksheet ExcelJS menjadi format SheetReader
// agar dapat dibaca oleh fungsi parseSheet().
function toReader(ws: ExcelJS.Worksheet): SheetReader {
  return {
    name: ws.name,
    rowCount: ws.rowCount,

    get(row, col) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const v = ws.getCell(row, col).value as any;

      if (v == null) return null;
      if (v instanceof Date) return v;

      if (typeof v === "object") {
        if ("formula" in v || "sharedFormula" in v)
          return { formula: v.formula ?? null, result: v.result ?? null };

        if (Array.isArray(v.richText))
          return v.richText.map((t: { text: string }) => t.text).join("");

        if (typeof v.text === "string") return v.text;

        return null;
      }

      return v;
    },
  };
}

// Menentukan kategori reject berdasarkan catatan yang tercatat di Excel.
function mapRejectReason(note: string | null): RejectReason {
  const n = (note ?? "").toUpperCase();

  if (/EXPIRED|KADALUARSA|\bEXP\b/.test(n)) return RejectReason.KADALUARSA;

  if (/BUSUK|BASI/.test(n)) return RejectReason.BUSUK;

  if (
    /TIKUS|SEMUT|KECOAK|LALAT|RUSAK|SOBEK|PECAH|BOCOR|LEMPEM|PENYOK|JATUH|TUMPAH/.test(
      n,
    )
  )
    return RejectReason.RUSAK;

  return RejectReason.LAINNYA;
}

// Mengambil jumlah gram dari catatan reject.
// Contoh: "80 GRAM; BASI" akan menghasilkan 80.
function parseGram(note: string | null): number | null {
  const m = (note ?? "")
    .toUpperCase()
    .match(/(\d+(?:[.,]\d+)?)\s*(?:GRAM|GRM|GR|G)\b/);

  return m ? Number(m[1].replace(",", ".")) : null;
}

// Membuat username yang unik berdasarkan nama pegawai.
// Jika username sudah digunakan, nomor urut akan ditambahkan.
function makeUsernameFactory(existing: Set<string>) {
  return (name: string) => {
    const base =
      name
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_+|_+$/g, "") || "pegawai";

    let u = base;
    let i = 2;

    while (existing.has(u)) u = `${base}_${i++}`;

    existing.add(u);
    return u;
  };
}

// Menghitung ulang currentStock berdasarkan seluruh StockMovement.
// Nilai stok lama diatur menjadi nol, kemudian diisi dari hasil penjumlahan ledger.
async function rebuildCurrentStock(branchId: number) {
  const sums = await prisma.stockMovement.groupBy({
    by: ["ingredientId"],
    where: { branchId },
    _sum: { qty: true },
  });

  await prisma.$transaction([
    prisma.ingredient.updateMany({
      where: { branchId },
      data: { currentStock: 0 },
    }),
    ...sums.map((s) =>
      prisma.ingredient.update({
        where: { id: s.ingredientId },
        data: { currentStock: s._sum.qty ?? 0 },
      }),
    ),
  ]);

  console.log("  ✓ currentStock dihitung ulang dari ledger");
}

// =====================================================
// PROSES UTAMA
// =====================================================

async function main() {
  if (!filePath)
    throw new Error(
      'Pemakaian: npx tsx import-sales.ts "<file.xlsx>" [--dry-run] [--force] [--branch=CBG1]',
    );

  const fileName = path.basename(filePath);

  // ---- Menentukan cabang ----

  // Kode cabang dapat diambil dari nama file atau ditentukan melalui argumen.
  const fm = fileName.match(/^SW[\s_-]*(\d+)/i);
  const branchCode = branchArg ?? (fm ? `CBG${fm[1]}` : null);

  if (!branchCode)
    throw new Error(
      `Kode cabang tidak terbaca dari nama file "${fileName}". Pakai --branch=CBG1`,
    );

  const branch = await prisma.branch.findUnique({
    where: { code: branchCode },
  });

  if (!branch)
    throw new Error(`Cabang dengan code "${branchCode}" tidak ada di database`);

  console.log(
    `📄 ${fileName}  →  ${branch.name} (${branch.code})${DRY_RUN ? "  [DRY RUN]" : ""}`,
  );

  // ---- Membaca dan memproses Excel ----

  const buf = fs.readFileSync(filePath);
  const fileHash = crypto.createHash("sha256").update(buf).digest("hex");

  const wb = new ExcelJS.Workbook();

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  await wb.xlsx.load(buf as any);

  const days: ParsedSheet[] = [];
  const errors: string[] = [];
  const warnings: string[] = [];

  for (const ws of wb.worksheets) {
    let p: ParsedSheet;

    try {
      p = parseSheet(toReader(ws));
    } catch (e) {
      errors.push(`Sheet "${ws.name}": ${(e as Error).message}`);
      continue;
    }

    if (!p.date) {
      warnings.push(`Sheet "${ws.name}" dilewati: A1 bukan tanggal`);
      continue;
    }

    errors.push(...p.errors);
    warnings.push(...p.warnings);
    days.push(p);
  }

  // Jika ditemukan kesalahan pada Excel, proses dihentikan sebelum menulis data.
  if (errors.length) {
    console.error(
      `\n❌ ${errors.length} masalah di Excel, tidak ada yang ditulis:`,
    );

    errors.forEach((e) => console.error("  - " + e));
    process.exit(1);
  }

  const allSales = days.flatMap((d) => d.sales);
  const allRejects = days.flatMap((d) => d.rejects);

  // ---- Mencocokkan menu ----

  const menus = await prisma.menu.findMany({
    where: { branchId: branch.id },
  });

  const menuKey = new Map<string, MenuRef>();
  const menuById = new Map<number, MenuRef>();

  for (const m of menus) {
    const ref = { id: m.id, name: m.name };

    menuById.set(m.id, ref);

    for (const a of m.aliases) menuKey.set(normText(a), ref);
  }

  for (const m of menus)
    menuKey.set(normText(m.name), { id: m.id, name: m.name });

  // Membuat menu yang belum tersedia di database.
  // Saat dry-run, menu hanya diberi ID sementara dan tidak disimpan.
  for (const [i, mm] of MISSING_MENUS.entries()) {
    if (menuKey.has(normText(mm.name))) continue;

    let ref: MenuRef;

    if (DRY_RUN) {
      ref = { id: -(i + 1), name: mm.name };
    } else {
      const created = await prisma.menu.create({
        data: {
          branchId: branch.id,
          name: mm.name,
          price: mm.price,
          category: mm.category,
          aliases: mm.aliases,
        },
      });

      ref = { id: created.id, name: created.name };
    }

    menuById.set(ref.id, ref);
    menuKey.set(normText(mm.name), ref);

    for (const a of mm.aliases)
      if (!menuKey.has(normText(a))) menuKey.set(normText(a), ref);
  }

  // Mencari menu berdasarkan nama asli atau nama penggantinya.
  const resolveMenu = (raw: string): MenuRef | undefined =>
    menuKey.get(MENU_OVERRIDES[normText(raw)] ?? normText(raw));

  // Memeriksa apakah seluruh menu dalam transaksi dan reject sudah terdaftar.
  const unresolved = new Map<string, number>();

  for (const s of allSales)
    for (const i of s.items)
      if (!resolveMenu(i.menuName))
        unresolved.set(i.menuName, (unresolved.get(i.menuName) ?? 0) + 1);

  for (const r of allRejects)
    if (!resolveMenu(r.menuName))
      unresolved.set(r.menuName, (unresolved.get(r.menuName) ?? 0) + 1);

  if (unresolved.size) {
    console.error("\n❌ Nama menu berikut tidak ditemukan di database:");

    for (const [n, c] of unresolved) console.error(`  - ${n} (${c}x)`);

    process.exit(1);
  }

  // ---- Memeriksa ruangan ----

  const unknownRooms = new Map<string, number>();

  for (const s of allSales) {
    const raw = s.room as string | null;

    if (raw && !resolveRoom(raw))
      unknownRooms.set(raw, (unknownRooms.get(raw) ?? 0) + 1);
  }

  if (unknownRooms.size) {
    console.error(
      "\n❌ Ruangan berikut tidak dikenali (tambahkan ke ROOM_MAP):",
    );

    for (const [n, c] of unknownRooms) console.error(`  - ${n} (${c}x)`);

    process.exit(1);
  }

  // ---- Mencocokkan bahan dan resep ----

  const ingredients: Ing[] = await prisma.ingredient.findMany({
    where: { branchId: branch.id },
  });

  const ingKey = new Map<string, Ing>();

  for (const i of ingredients)
    for (const a of i.aliases) ingKey.set(normText(a), i);

  for (const i of ingredients) ingKey.set(normText(i.name), i);

  const ingById = new Map(ingredients.map((i) => [i.id, i]));

  const recipeRows = await prisma.recipeItem.findMany({
    where: { branchId: branch.id },
  });

  const recipeByMenu = new Map<
    number,
    { ingredientId: number; qty: number }[]
  >();

  for (const r of recipeRows) {
    const list = recipeByMenu.get(r.menuId) ?? [];

    list.push({
      ingredientId: r.ingredientId,
      qty: Number(r.qty),
    });

    recipeByMenu.set(r.menuId, list);
  }

  // Menentukan bahan yang digunakan oleh satu porsi menu.
  // Jika resep tersedia, bahan diambil dari RecipeItem.
  // Jika tidak, nama menu dicocokkan dengan nama atau alias bahan.
  function partsFor(menuId: number): { ing: Ing; perPortion: number }[] {
    const recipe = recipeByMenu.get(menuId);

    if (recipe?.length)
      return recipe.map((x) => ({
        ing: ingById.get(x.ingredientId)!,
        perPortion: x.qty,
      }));

    const menu = menuById.get(menuId);
    const ing = menu ? ingKey.get(normText(menu.name)) : undefined;

    return ing ? [{ ing, perPortion: 1 }] : [];
  }

  // Memeriksa menu penjualan yang memiliki bahan untuk dikurangi dari stok.
  // Menu tanpa resep atau bahan yang cocok tidak menghasilkan mutasi SALE.
  const noStock = new Set<string>();
  let plannedSaleMov = 0;

  for (const s of allSales)
    for (const it of s.items) {
      const menu = resolveMenu(it.menuName)!;
      const n = partsFor(menu.id).length;

      if (!n) noStock.add(menu.name);

      plannedSaleMov += n;
    }

  if (noStock.size)
    warnings.push(
      `Menu tanpa resep / bahan (stok tidak dikurangi): ${[...noStock].sort().join(", ")}`,
    );

  // ---- Mengubah data reject menjadi bahan yang berkurang ----

  type RejectRow = {
    sheetName: string;
    rowNumber: number;
    contentHash: string;
    occurrence: number;
    ingredientId: number;
    qty: number;
    menuId: number;
    menuQty: number;
    reason: RejectReason;
    note: string | null;
  };

  // Satu baris reject dapat menghasilkan beberapa baris bahan,
  // tergantung jumlah bahan yang digunakan dalam resep menu.
  function expandReject(r: ParsedReject): RejectRow[] {
    const menu = resolveMenu(r.menuName)!;
    const parts = partsFor(menu.id);

    if (!parts.length)
      throw new Error(
        `Reject "${r.menuName}" (sheet ${r.sheetName} baris ${r.rowNumber}): tidak ada resep / bahan dengan nama sama`,
      );

    let qtys = parts.map((p) => round3(r.qty * p.perPortion));

    // Jika bahan menggunakan satuan gram dan catatan mencantumkan
    // berat aktual, gunakan angka gram dari catatan tersebut.
    if (parts.length === 1 && parts[0].ing.baseUnit === "GRAM") {
      const g = parseGram(r.note);

      if (g != null) qtys = [g];
    }

    const reason = mapRejectReason(r.note);

    return parts.map((p, idx) => ({
      sheetName: r.sheetName,
      rowNumber: r.rowNumber,
      contentHash: r.contentHash,
      occurrence: r.occurrence,
      ingredientId: p.ing.id,
      qty: qtys[idx],
      menuId: menu.id,
      menuQty: r.qty,
      reason,
      note: r.note,
    }));
  }

  // Menyimpan hasil konversi reject berdasarkan sheet atau tanggal.
  const rejectRowsByDay = new Map<string, RejectRow[]>();

  for (const d of days) {
    try {
      rejectRowsByDay.set(d.sheetName, d.rejects.flatMap(expandReject));
    } catch (e) {
      console.error("\n❌ " + (e as Error).message);
      process.exit(1);
    }
  }

  const rejectRowCount = [...rejectRowsByDay.values()].reduce(
    (a, b) => a + b.length,
    0,
  );

  // ---- Mencocokkan pegawai ----

  // Menggunakan nama standar jika nama pegawai memiliki alias.
  const staffOf = (raw: string) =>
    STAFF_ALIASES[normText(raw)] ?? normText(raw);

  const staffNames = [
    ...new Set(allSales.map((s) => staffOf(s.staffName))),
  ].sort();

  const users = await prisma.user.findMany();

  const userByName = new Map(users.map((u) => [normText(u.name), u]));

  const newStaff = staffNames.filter((n) => !userByName.has(n));
  const existingStaff = staffNames.filter((n) => userByName.has(n));

  const staffId = new Map<string, number>();

  for (const n of existingStaff) staffId.set(n, userByName.get(n)!.id);

  // Membuat akun untuk pegawai yang belum terdaftar.
  // Pada dry-run, akun hanya diberi ID sementara dan tidak disimpan.
  if (!DRY_RUN) {
    const nextUsername = makeUsernameFactory(
      new Set(users.map((u) => u.username)),
    );

    const unusableHash = bcrypt.hashSync(
      crypto.randomBytes(24).toString("hex"),
      10,
    );

    for (const n of newStaff) {
      const u = await prisma.user.create({
        data: {
          username: nextUsername(n),
          name: n,
          passwordHash: unusableHash,
          role: Role.KASIR,
          isActive: NEW_STAFF_ACTIVE,
        },
      });

      staffId.set(n, u.id);
    }

    await prisma.userBranch.createMany({
      data: [...staffId.values()].map((userId) => ({
        userId,
        branchId: branch.id,
      })),
      skipDuplicates: true,
    });
  } else {
    for (const n of newStaff) staffId.set(n, -1);
  }

  // Menentukan user pembuat data reject.
  // Jika kasir default cabang tidak ditemukan, gunakan OWNER atau user pertama.
  const defaultKasirName = normText(
    `Karyawan Cabang ${branchCode.replace(/\D/g, "")}`,
  );

  const rejectUser =
    userByName.get(defaultKasirName) ??
    users.find((u) => u.role === Role.OWNER) ??
    users[0];

  if (!rejectUser && allRejects.length && !DRY_RUN)
    throw new Error("Tidak ada user untuk dijadikan pembuat reject");

  // ---- Menampilkan ringkasan hasil pembacaan Excel ----

  const sumOf = (f: (s: ParsedSale) => number) =>
    allSales.reduce((a, s) => a + f(s), 0);

  const sumPay = (m: "QRIS" | "CASH") =>
    allSales
      .filter((s) => s.paymentMethod === m)
      .reduce((a, s) => a + s.paidAmount, 0);

  const statusCount: Record<string, number> = {};

  for (const s of allSales)
    statusCount[String(s.status)] = (statusCount[String(s.status)] ?? 0) + 1;

  console.log("\n===== RINGKASAN =====");
  console.log(`Sheet (hari)      : ${days.length}`);
  console.log(`Transaksi (Sale)  : ${allSales.length}`);
  console.log(`Item (SaleItem)   : ${sumOf((s) => s.items.length)}`);
  console.log(`Total penjualan   : ${rupiah(sumOf((s) => s.total))}`);
  console.log(
    `QRIS / Cash       : ${rupiah(sumPay("QRIS"))} / ${rupiah(sumPay("CASH"))}`,
  );
  console.log(`Status            : ${JSON.stringify(statusCount)}`);
  console.log(
    `Reject            : ${allRejects.length} baris Excel -> ${rejectRowCount} baris StockReject`,
  );
  console.log(
    `Mutasi stok       : ${plannedSaleMov} SALE, ${rejectRowCount} REJECT (sebelum cek duplikat)`,
  );
  console.log(
    `Pegawai           : ${staffNames.length} (${existingStaff.length} sudah ada, ${newStaff.length} baru)`,
  );

  if (warnings.length) {
    console.log(`\n⚠️  ${warnings.length} peringatan:`);
    warnings.forEach((w) => console.log("  - " + w));
  }

  // Dry-run hanya menampilkan hasil pemeriksaan tanpa menyimpan data.
  if (DRY_RUN) {
    console.log("\n(dry run: tidak ada data yang ditulis)");
    return;
  }

  // ---- Mencatat proses import ----

  // File dikenali berdasarkan cabang dan hash isinya.
  // Dengan begitu, file yang sama dapat dideteksi meskipun namanya berubah.
  let batch = await prisma.importBatch.findUnique({
    where: { branchId_fileHash: { branchId: branch.id, fileHash } },
  });

  // File yang sudah selesai tidak diproses ulang kecuali menggunakan --force.
  if (batch?.status === ImportStatus.COMPLETED && !FORCE) {
    console.log(
      "\n↷ File ini sudah pernah diimpor (COMPLETED). Pakai --force untuk melengkapi mutasi stok.",
    );

    return;
  }

  // Jika batch sudah ada, ubah statusnya menjadi PROCESSING.
  // Jika belum ada, buat catatan import baru.
  if (batch) {
    batch = await prisma.importBatch.update({
      where: { id: batch.id },
      data: {
        status: ImportStatus.PROCESSING,
        completedAt: null,
        errorMessage: null,
      },
    });
  } else {
    batch = await prisma.importBatch.create({
      data: {
        branchId: branch.id,
        fileName,
        fileHash,
        status: ImportStatus.PROCESSING,
      },
    });
  }

  const batchId = batch.id;

  // Mengambil catatan entitas yang sudah pernah diimpor.
  // sourceKey digunakan untuk mengenali Sale dan StockReject yang sama.
  const existing = new Map<string, number>(
    (
      await prisma.importRecord.findMany({
        where: {
          branchId: branch.id,
          entityType: { in: [ImportEntity.SALE, ImportEntity.STOCK_REJECT] },
        },
        select: { sourceKey: true, entityId: true },
      })
    ).map((r) => [r.sourceKey, r.entityId] as [string, number]),
  );

  // Membuat mutasi stok keluar berdasarkan item penjualan.
  // sourceKey menggunakan ID SaleItem agar mutasi yang sama tidak dibuat dua kali.
  function buildSaleMoves(
    items: ItemRow[],
    createdById: number,
    occurredAt: Date,
  ): Prisma.StockMovementCreateManyInput[] {
    const out: Prisma.StockMovementCreateManyInput[] = [];

    for (const it of items) {
      for (const p of partsFor(it.menuId)) {
        const consumed = round3(Number(it.qty.toString()) * p.perPortion);

        if (consumed <= 0) continue;

        out.push({
          branchId: branch.id,
          ingredientId: p.ing.id,
          type: MovementType.SALE,
          qty: -consumed, // Nilai negatif menunjukkan stok keluar.
          saleItemId: it.id,
          sourceKey: `SALE:${it.id}:${p.ing.id}`,
          createdById,
          occurredAt,
        });
      }
    }

    return out;
  }

  // ---- Menyimpan data per hari ----

  // Setiap sheet diproses dalam satu transaksi database.
  // Jika terjadi kesalahan, perubahan pada sheet tersebut akan di-rollback.
  let nSale = 0,
    nSaleSkip = 0,
    nReject = 0,
    nRejectSkip = 0,
    nMov = 0,
    nMovSkip = 0;

  const failed: string[] = [];
  let okSheets = 0;

  for (const day of days) {
    const date = day.date!;
    const dk = dateKey(date);
    const dayTs = dateUtc(date);

    try {
      const res = await prisma.$transaction(
        async (tx) => {
          const r = {
            sale: 0,
            saleSkip: 0,
            rej: 0,
            rejSkip: 0,
            mov: 0,
            movSkip: 0,
            keys: [] as { key: string; id: number }[],
          };

          // 1. Menyimpan transaksi penjualan.

          for (const s of day.sales) {
            const key = `SALE:${branch.code}:${dk}:${s.contentHash}:${s.occurrence}`;
            const knownId = existing.get(key);

            let saleItems: ItemRow[];
            let saleAt: Date;
            let cashierId: number;

            if (knownId != null) {
              // Transaksi sudah ada, jadi tidak dibuat ulang.
              // Data transaksi lama digunakan untuk melengkapi mutasi stok.
              const sale = await tx.sale.findUnique({
                where: { id: knownId },
                select: {
                  orderedAt: true,
                  createdById: true,
                  items: {
                    select: { id: true, menuId: true, qty: true },
                    orderBy: { id: "asc" },
                  },
                },
              });

              if (!sale)
                throw new Error(`Sale ${key} (id ${knownId}) tidak ditemukan`);

              if (sale.items.length !== s.items.length)
                throw new Error(
                  `Sale ${key}: jumlah item di DB (${sale.items.length}) tidak sama dengan Excel (${s.items.length})`,
                );

              saleItems = sale.items;
              saleAt = sale.orderedAt;
              cashierId = sale.createdById;

              r.saleSkip++;
            } else {
              // Transaksi baru dibuat berdasarkan hasil parsing Excel.
              cashierId = staffId.get(staffOf(s.staffName))!;
              saleAt = orderedAt(date, s.hour, s.minute);

              const created = await tx.sale.create({
                data: {
                  branchId: branch.id,
                  source: "KASIR",
                  status: s.status,
                  paidAmount: s.paidAmount,
                  paymentMethod: s.paymentMethod,
                  room: resolveRoom(s.room as string | null),
                  billingNo: s.billingNo,
                  note: s.note,
                  businessDate: dayTs,
                  orderedAt: saleAt,
                  total: s.total,
                  createdById: cashierId,
                  items: {
                    create: s.items.map((i) => ({
                      menuId: resolveMenu(i.menuName)!.id,
                      qty: i.qty,
                      unitPrice: i.unitPrice,
                      lineTotal: i.lineTotal,
                    })),
                  },
                },
                select: {
                  id: true,
                  items: {
                    select: { id: true, menuId: true, qty: true },
                    orderBy: { id: "asc" },
                  },
                },
              });

              saleItems = created.items;

              // Menyimpan hubungan antara baris Excel dan transaksi di database.
              await tx.importRecord.create({
                data: {
                  branchId: branch.id,
                  batchId,
                  entityType: ImportEntity.SALE,
                  sourceKey: key,
                  sheetName: day.sheetName,
                  rowNumber: s.firstRow,
                  rowHash: s.contentHash,
                  entityId: created.id,
                },
              });

              r.sale++;
              r.keys.push({ key, id: created.id });
            }

            // Membuat mutasi stok berdasarkan resep setiap item penjualan.
            const moves = buildSaleMoves(saleItems, cashierId, saleAt);

            if (moves.length) {
              const ins = await tx.stockMovement.createMany({
                data: moves,
                skipDuplicates: true,
              });

              r.mov += ins.count;
              r.movSkip += moves.length - ins.count;
            }
          }

          // 2. Menyimpan data reject.

          for (const j of rejectRowsByDay.get(day.sheetName) ?? []) {
            const key = `REJECT:${branch.code}:${dk}:${j.contentHash}:${j.occurrence}:${j.ingredientId}`;
            const knownId = existing.get(key);

            let rejectId: number;

            if (knownId != null) {
              // Data reject sudah ada, gunakan ID yang tersimpan.
              rejectId = knownId;
              r.rejSkip++;
            } else {
              // Membuat data reject baru.
              const created = await tx.stockReject.create({
                data: {
                  branchId: branch.id,
                  ingredientId: j.ingredientId,
                  qty: j.qty,
                  menuId: j.menuId,
                  menuQty: j.menuQty,
                  reason: j.reason,
                  note: j.note,
                  date: dayTs,
                  createdById: rejectUser.id,
                },
                select: { id: true },
              });

              rejectId = created.id;

              // Menyimpan identitas baris reject agar tidak dibuat ulang.
              await tx.importRecord.create({
                data: {
                  branchId: branch.id,
                  batchId,
                  entityType: ImportEntity.STOCK_REJECT,
                  sourceKey: key,
                  sheetName: day.sheetName,
                  rowNumber: j.rowNumber,
                  rowHash: j.contentHash,
                  entityId: rejectId,
                },
              });

              r.rej++;
              r.keys.push({ key, id: rejectId });
            }

            // Reject mengurangi stok, sehingga jumlah mutasinya bernilai negatif.
            // stockRejectId dan sourceKey membantu mencegah mutasi ganda.
            const ins = await tx.stockMovement.createMany({
              data: [
                {
                  branchId: branch.id,
                  ingredientId: j.ingredientId,
                  type: MovementType.REJECT,
                  qty: -j.qty,
                  stockRejectId: rejectId,
                  sourceKey: `REJECT:${rejectId}`,
                  note: j.note,
                  createdById: rejectUser.id,
                  occurredAt: dayTs,
                },
              ],
              skipDuplicates: true,
            });

            r.mov += ins.count;
            r.movSkip += 1 - ins.count;
          }

          return r;
        },
        { timeout: 520_000, maxWait: 300_000 },
      );

      // Memperbarui daftar ID yang sudah tersimpan selama proses import.
      for (const k of res.keys) existing.set(k.key, k.id);

      nSale += res.sale;
      nSaleSkip += res.saleSkip;
      nReject += res.rej;
      nRejectSkip += res.rejSkip;
      nMov += res.mov;
      nMovSkip += res.movSkip;
      okSheets++;

      console.log(
        `  ✓ sheet ${day.sheetName}: ${res.sale} transaksi, ${res.rej} reject, ${res.mov} mutasi baru` +
          (res.saleSkip + res.rejSkip
            ? ` (${res.saleSkip + res.rejSkip} entitas sudah ada)`
            : "") +
          (res.movSkip ? ` (${res.movSkip} mutasi sudah ada)` : ""),
      );
    } catch (e) {
      // Kegagalan pada satu sheet dicatat agar sheet berikutnya tetap diproses.
      const msg = `sheet ${day.sheetName}: ${(e as Error).message}`;

      failed.push(msg);
      console.error("  ✗ " + msg);
    }
  }

  // ---- Memperbarui status batch import ----

  // Status akhir ditentukan berdasarkan jumlah sheet yang berhasil diproses.
  await prisma.importBatch.update({
    where: { id: batchId },
    data: {
      status:
        failed.length === 0
          ? ImportStatus.COMPLETED
          : okSheets > 0
            ? ImportStatus.PARTIAL
            : ImportStatus.FAILED,
      completedAt: new Date(),
      errorMessage: failed.length ? failed.join("\n").slice(0, 5000) : null,
    },
  });

  // Memastikan currentStock sesuai dengan seluruh mutasi stok yang tercatat.
  await rebuildCurrentStock(branch.id);

  // ---- Ringkasan akhir ----

  console.log(
    `\n✅ Selesai: ${nSale} transaksi baru (${nSaleSkip} sudah ada), ${nReject} reject baru (${nRejectSkip} sudah ada), ` +
      `${nMov} mutasi baru (${nMovSkip} sudah ada)`,
  );

  if (failed.length) {
    console.error(
      `⚠️  ${failed.length} sheet gagal (sudah di-rollback). Jalankan ulang: data yang sudah masuk tidak akan dobel.`,
    );

    process.exitCode = 1;
  }
}

// Menjalankan proses import dan menutup koneksi database setelah selesai.
main()
  .catch((e) => {
    console.error(e);
    process.exit(1);
  })
  .finally(() => prisma.$disconnect());
