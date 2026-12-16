/**
 * SEED STOCK OPNAME
 *
 * Jalankan setelah seluruh transaksi dari Excel selesai di-import.
 *
 * Alur perhitungan untuk setiap cabang dan periode (urut kronologis):
 *
 *   opening     = saldo ledger sebelum periodStart
 *                 + carry selisih dari opname sebelumnya
 *   grossQty    = opening + seluruh mutasi masuk (qty > 0) selama periode
 *   usedQty     = total mutasi keluar (qty < 0: SALE, REJECT, dll.)
 *   systemQty   = grossQty - usedQty
 *   physicalQty = stok aktual dari laporan
 *   diff        = physicalQty - systemQty
 *
 * Flag anomali tidak dihitung dalam proses ini (isAnomaly = null).
 * Penentuan anomali dilakukan secara manual atau melalui analisis lanjutan
 * setelah kualitas data diperiksa.
 *
 * PENYESUAIAN STOK (ADJUSTMENT)
 *
 * Qty adjustment dihitung dari:
 *   stok aktual - saldo ledger saat adjustment dibuat
 *
 * Dengan demikian, saldo ledger pada akhir periode akan sama dengan stok aktual.
 * Perhitungan menggunakan data langsung dari database, bukan hanya hasil
 * perhitungan di memori.
 *
 * Jika hasil adjustment berbeda dari diff pada dry run, seluruh transaksi
 * dalam database akan dibatalkan.
 *
 * PEMAKAIAN (dari folder ETL)
 *
 * Dry run:
 *   npx tsx seed-stock-opname.ts --branch-map="1:CBG1,2:CBG2"
 *
 * Apply:
 *   npx tsx seed-stock-opname.ts --branch-map="1:CBG1,2:CBG2" --apply
 *
 * Data yang ditulis saat apply:
 *   1. StockMovement INITIAL dari blok "STOK AWAL CAB n TGL...".
 *   2. StockOpname dan StockOpnameItem.
 *   3. StockMovement ADJUSTMENT setelah setiap opname.
 *   4. Ingredient.currentStock dihitung ulang berdasarkan saldo ledger.
 *
 * Opsi:
 *   --no-adjust
 *       Simpan data opname tanpa membuat ADJUSTMENT.
 *       Stok tidak disesuaikan ke stok aktual.
 *
 *   --file=stok-opname.txt
 *       Menentukan file laporan mentah (tab-separated, satu kolom STOK AKTUAL).
 *
 *   --branch-map=1:CODE1,2:CODE2
 *       Memetakan nomor "CABANG n" ke Branch.code.
 *       Jika tidak ditentukan, cabang akan dicocokkan berdasarkan code atau name.
 *
 *   --user=username
 *       Menentukan user pembuat.
 *       Default: OWNER aktif pertama.
 *
 *   --replace
 *       Menghapus opname SEED lama beserta adjustment seed, lalu membuat ulang.
 *
 *   --force
 *       Melewati blocker "item tidak cocok".
 *       Tidak melewati masalah import PARTIAL, FAILED, atau PROCESSING.
 *
 *   --no-carry
 *       Tidak menggunakan selisih fisik opname sebelumnya sebagai opening
 *       pada periode berikutnya.
 */

import { PrismaClient, Prisma } from "@prisma/client";
import { readFileSync, writeFileSync } from "node:fs";

const prisma = new PrismaClient();

// ============================================================================
// KONFIGURASI
// ============================================================================

const TZ = "+08:00"; // Zona waktu WITA.
const SEED_SOURCE = "SEED";
const ADJ_PREFIX = "opname-adj:";
const INIT_PREFIX = "opname-init:";

// Pemetaan nama bahan pada laporan ke nama Ingredient di database.
// Tambahkan alias di sini jika penamaan pada laporan berbeda dari master data.
const ALIAS_OVERRIDES: Record<string, string> = {
  PUCUK: "TEH PUCUK",
  "DRINK BENG BENG": "BENG DRINK",
  "CHOCO RICH": "CHOCOLATOS RICH",
  GOODTIME: "GOOD TIME",
  MIGOR: "MI GORENG",
};

// Pemetaan nama bulan Indonesia ke format angka.
const MONTHS: Record<string, string> = {
  JANUARI: "01",
  FEBRUARI: "02",
  MARET: "03",
  APRIL: "04",
  MEI: "05",
  JUNI: "06",
  JULI: "07",
  AGUSTUS: "08",
  SEPTEMBER: "09",
  OKTOBER: "10",
  NOVEMBER: "11",
  DESEMBER: "12",
};

// ============================================================================
// ARGUMEN CLI DAN UTILITAS DASAR
// ============================================================================

const args = process.argv.slice(2);

const has = (f: string) => args.includes(f);

const val = (f: string) =>
  args.find((a) => a.startsWith(f + "="))?.slice(f.length + 1);

const APPLY = has("--apply");
const ADJUST = !has("--no-adjust");
const REPLACE = has("--replace");
const FORCE = has("--force");
const CARRY = !has("--no-carry");
const FILE = val("--file") ?? "src/seed/stok-opname.txt";

const D = (v: Prisma.Decimal.Value) => new Prisma.Decimal(v);
const ZERO = D(0);

const norm = (s: string) => s.toUpperCase().replace(/\s+/g, " ").trim();

const fmt = (d: Prisma.Decimal) => d.toDecimalPlaces(3).toString();

// Menambahkan sejumlah hari pada tanggal dengan format YYYY-MM-DD.
function addDays(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

// Mengubah tanggal menjadi Date dengan zona waktu WITA.
const wita = (iso: string) => new Date(`${iso}T00:00:00${TZ}`);

// Mengubah tanggal menjadi Date untuk kolom database bertipe @db.Date.
const dateOnly = (iso: string) => new Date(`${iso}T00:00:00.000Z`);

// Mengambil seluruh tanggal dari teks dengan format tanggal Indonesia.
function parseDates(line: string): string[] {
  return [
    ...line.toUpperCase().matchAll(/(\d{1,2})\s+([A-Z]+)\s+(\d{4})/g),
  ].map((m) => {
    const mm = MONTHS[m[2]];

    if (!mm) {
      throw new Error(`Bulan tidak dikenal: "${m[2]}" pada baris: ${line}`);
    }

    return `${m[3]}-${mm}-${m[1].padStart(2, "0")}`;
  });
}

// ============================================================================
// PARSER LAPORAN STOK OPNAME
// ============================================================================

interface Block {
  branchNo: string;
  periodStart: string;
  periodEnd: string;
  opnameDate: string;
  staff: string;
  items: { raw: string; qty: Prisma.Decimal }[];
}

// Membaca blok laporan opname untuk setiap cabang dan periode.
function parseReport(text: string): Block[] {
  const blocks: Block[] = [];

  let cur: Block | null = null;
  let inItems = false;

  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.replace(/\s+$/g, "").trim();

    if (!line) continue;

    const up = line.toUpperCase();

    // Mulai membaca blok laporan untuk cabang baru.
    const head = up.match(/^LAPORAN STOK OPNAME CABANG\s*(\d+)/);

    if (head) {
      cur = {
        branchNo: head[1],
        periodStart: "",
        periodEnd: "",
        opnameDate: "",
        staff: "",
        items: [],
      };

      blocks.push(cur);
      inItems = false;
      continue;
    }

    // Blok stok awal diproses terpisah oleh parseInitials().
    if (up.startsWith("STOK AWAL")) {
      cur = null;
      inItems = false;
      continue;
    }

    if (!cur) continue;

    if (up.startsWith("PERIODE STOK OPNAME")) {
      const [s, e] = parseDates(line);

      cur.periodStart = s;
      cur.periodEnd = e;
    } else if (up.startsWith("TANGGAL STOK OPNAME")) {
      cur.opnameDate = parseDates(line)[0];
    } else if (up.startsWith("NAMA PEGAWAI")) {
      cur.staff = line.replace(/^NAMA PEGAWAI/i, "").trim();
    } else if (up.startsWith("NAMA STOK")) {
      inItems = true;
    } else if (inItems) {
      const m = line.match(/^(.*?)[\t ]+(-?\d+(?:[.,]\d+)?)$/);

      if (m) {
        cur.items.push({
          raw: norm(m[1]),
          qty: D(m[2].replace(",", ".")),
        });
      }
    }
  }

  // Pastikan setiap blok laporan memiliki informasi periode dan tanggal opname.
  for (const b of blocks) {
    if (!b.periodStart || !b.periodEnd || !b.opnameDate) {
      throw new Error(
        `Header CABANG ${b.branchNo} tidak lengkap (periode/tanggal opname).`,
      );
    }
  }

  return blocks;
}

// ============================================================================
// PARSER STOK AWAL
// ============================================================================

interface Initial {
  branchNo: string;
  date: string;
  items: { raw: string; qty: Prisma.Decimal }[];
}

// Membaca blok "STOK AWAL CAB n TGL..." beserta daftar bahan dan jumlahnya.
function parseInitials(text: string): Initial[] {
  const out: Initial[] = [];

  let cur: Initial | null = null;
  let inItems = false;

  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim();

    if (!line) continue;

    const up = line.toUpperCase();

    // Mulai membaca blok stok awal untuk cabang tertentu.
    if (up.startsWith("STOK AWAL")) {
      const b = up.match(/CAB(?:ANG)?\s*(\d+)/);
      const d = up.match(/TGL\s*(\d{1,2})\s*([A-Z]+?)\s*(\d{4})/);

      if (!b || !d) {
        throw new Error(`Header STOK AWAL tidak terbaca: ${line}`);
      }

      const mm = MONTHS[d[2]];

      if (!mm) {
        throw new Error(`Bulan tidak dikenal di STOK AWAL: "${d[2]}"`);
      }

      cur = {
        branchNo: b[1],
        date: `${d[3]}-${mm}-${d[1].padStart(2, "0")}`,
        items: [],
      };

      out.push(cur);
      inItems = false;
      continue;
    }

    // Akhiri pembacaan stok awal ketika blok laporan opname dimulai.
    if (up.startsWith("LAPORAN STOK OPNAME")) {
      cur = null;
      inItems = false;
      continue;
    }

    if (!cur) continue;

    if (up.startsWith("NAMA STOK")) {
      inItems = true;
      continue;
    }

    if (inItems) {
      const m = line.match(/^(.*?)[\t ]+(-?\d+(?:[.,]\d+)?)$/);

      if (m) {
        cur.items.push({
          raw: norm(m[1]),
          qty: D(m[2].replace(",", ".")),
        });
      }
    }
  }

  return out;
}

// ============================================================================
// RESOLUSI CABANG DAN VALIDASI IMPORT
// ============================================================================

// Mencocokkan nomor cabang pada laporan dengan data Branch di database.
async function resolveBranches(nos: string[]) {
  const branches = await prisma.branch.findMany();

  const manual = new Map<string, string>(
    (val("--branch-map") ?? "")
      .split(",")
      .filter(Boolean)
      .map((p) => p.split(":") as [string, string]),
  );

  const strip = (s: string) => s.toUpperCase().replace(/[^A-Z0-9]/g, "");

  const out = new Map<string, (typeof branches)[number]>();

  for (const no of nos) {
    // Gunakan pemetaan manual jika tersedia.
    let found = manual.has(no)
      ? branches.find((b) => b.code === manual.get(no))
      : undefined;

    // Jika tidak ada pemetaan manual, cocokkan berdasarkan code atau name.
    if (!found) {
      const cands = [`CABANG${no}`, `CB${no}`, `C${no}`, no];

      found = branches.find(
        (b) => cands.includes(strip(b.code)) || cands.includes(strip(b.name)),
      );
    }

    if (!found) {
      throw new Error(
        `Cabang ${no} tidak ketemu. Pakai --branch-map=${no}:KODE. Cabang di DB: ` +
          branches.map((b) => `${b.code} (${b.name})`).join(", "),
      );
    }

    out.set(no, found);
  }

  return out;
}

// Memastikan proses import transaksi sudah selesai sebelum opname dijalankan.
async function guardImports(
  branchId: number,
  lastOpnameDate: string,
): Promise<string[]> {
  const problems: string[] = [];

  // Untuk setiap file, hanya percobaan import terbaru yang diperiksa.
  // Status PARTIAL atau FAILED dari percobaan lama tidak menjadi blocker
  // jika sudah digantikan oleh percobaan COMPLETED.
  const all = await prisma.importBatch.findMany({
    where: { branchId },
    orderBy: { id: "desc" },
    select: { id: true, fileName: true, status: true },
  });

  const latestByFile = new Map<string, string>();

  for (const b of all) {
    if (!latestByFile.has(b.fileName)) {
      latestByFile.set(b.fileName, b.status);
    }
  }

  const statuses = [...latestByFile.values()];
  const cnt = (s: string) => statuses.filter((x) => x === s).length;

  if (cnt("COMPLETED") === 0) {
    problems.push("Belum ada ImportBatch COMPLETED.");
  }

  for (const s of ["PROCESSING", "FAILED", "PARTIAL"]) {
    if (cnt(s) > 0) {
      problems.push(
        `Ada ${cnt(s)} file dengan percobaan terbaru berstatus ${s}.`,
      );
    }
  }

  // Pastikan tanggal transaksi terakhir tidak lebih awal dari tanggal opname terakhir.
  const lastSale = await prisma.sale.aggregate({
    where: { branchId },
    _max: { businessDate: true },
  });

  const max = lastSale._max.businessDate?.toISOString().slice(0, 10);

  if (!max) {
    problems.push("Belum ada Sale sama sekali.");
  } else if (max < lastOpnameDate) {
    problems.push(
      `Sale terakhir ${max} < tanggal opname terakhir ${lastOpnameDate} (data Excel belum lengkap?).`,
    );
  }

  return problems;
}

// ============================================================================
// PERHITUNGAN STOK
// ============================================================================

interface Row {
  ingredientId: number;
  name: string;
  grossQty: Prisma.Decimal;
  usedQty: Prisma.Decimal;
  systemQty: Prisma.Decimal;
  physicalQty: Prisma.Decimal;
  diff: Prisma.Decimal;
  isAnomaly: boolean | false; // Nilai anomali belum ditentukan pada proses seed.
  explanation: string | null;
  warn: string; // Penanda kualitas data: GROSS<0 atau NO_HISTORY.
}

interface Computed {
  block: Block;
  branchId: number;
  effStart: string;
  rows: Row[];
  unmatched: string[];
  notInReport: string[];
}

// Menggunakan ledger tanpa movement INITIAL dan ADJUSTMENT dari proses seed ini.
// Tujuannya agar perhitungan ulang tidak menghitung hasil seed sebelumnya.
const notSeedAdj: Prisma.StockMovementWhereInput = {
  OR: [
    { sourceKey: null },
    {
      AND: [
        { NOT: { sourceKey: { startsWith: ADJ_PREFIX } } },
        { NOT: { sourceKey: { startsWith: INIT_PREFIX } } },
      ],
    },
  ],
};

// Menjumlahkan mutasi stok per bahan berdasarkan cabang, waktu, dan kondisi qty.
async function sumBy(
  branchId: number,
  occurredAt: Prisma.DateTimeFilter,
  qty?: Prisma.DecimalFilter,
): Promise<Map<number, Prisma.Decimal>> {
  const g = await prisma.stockMovement.groupBy({
    by: ["ingredientId"],
    where: { branchId, occurredAt, ...(qty ? { qty } : {}), ...notSeedAdj },
    _sum: { qty: true },
  });

  return new Map(g.map((x) => [x.ingredientId, x._sum.qty ?? ZERO]));
}

// Menghitung stok sistem dan selisih terhadap stok aktual untuk seluruh periode
// pada satu cabang.
async function computeBranch(
  branchId: number,
  blocks: Block[],
  initial?: Initial,
) {
  const ingredients = await prisma.ingredient.findMany({ where: { branchId } });

  // Siapkan indeks nama bahan dan alias untuk mempercepat pencocokan.
  const idx = new Map<string, (typeof ingredients)[number]>();

  for (const ing of ingredients) {
    idx.set(norm(ing.name), ing);

    for (const a of ing.aliases) {
      idx.set(norm(a), ing);
    }
  }

  // Cocokkan nama laporan dengan nama atau alias pada master Ingredient.
  const resolve = (raw: string) =>
    idx.get(raw) ??
    (ALIAS_OVERRIDES[raw] ? idx.get(norm(ALIAS_OVERRIDES[raw])) : undefined);

  // --------------------------------------------------------------------------
  // Pemetaan stok awal
  // --------------------------------------------------------------------------

  // Stok awal dari file dihitung di memori agar dry run tetap akurat
  // sebelum movement INITIAL ditulis ke database.
  const initDate = initial?.date;
  const initMap = new Map<number, Prisma.Decimal>();
  const initUnmatched: string[] = [];

  for (const it of initial?.items ?? []) {
    const ing = resolve(it.raw);

    if (!ing) {
      initUnmatched.push(it.raw);
      continue;
    }

    if (initMap.has(ing.id)) {
      throw new Error(
        `Duplikat "${ing.name}" pada STOK AWAL cabang ${initial!.branchNo}`,
      );
    }

    initMap.set(ing.id, it.qty);
  }

  // --------------------------------------------------------------------------
  // Perhitungan setiap periode
  // --------------------------------------------------------------------------

  const sorted = [...blocks].sort((a, b) =>
    a.periodEnd.localeCompare(b.periodEnd),
  );

  // Menyimpan akumulasi selisih fisik dan sistem untuk periode berikutnya.
  const cumAdj = new Map<number, Prisma.Decimal>();

  const result: Computed[] = [];
  let prevEnd: string | null = null;

  for (const block of sorted) {
    // Jika periode baru tumpang tindih dengan hari terakhir periode sebelumnya,
    // perhitungan dimulai dari hari berikutnya agar mutasi tidak dihitung dua kali.
    let effStart = block.periodStart;

    if (prevEnd && effStart <= prevEnd) {
      effStart = addDays(prevEnd, 1);
    }

    const from = wita(effStart);
    const to = wita(addDays(block.periodEnd, 1)); // Batas akhir tidak termasuk.

    // Ambil saldo sebelum periode, mutasi masuk, dan mutasi keluar.
    const [opening, ins, outs] = await Promise.all([
      sumBy(branchId, { lt: from }),
      sumBy(branchId, { gte: from, lt: to }, { gt: 0 }),
      sumBy(branchId, { gte: from, lt: to }, { lt: 0 }),
    ]);

    const rows: Row[] = [];
    const unmatched: string[] = [];
    const seen = new Set<number>();

    for (const it of block.items) {
      const ing = resolve(it.raw);

      if (!ing) {
        unmatched.push(it.raw);
        continue;
      }

      if (seen.has(ing.id)) {
        throw new Error(
          `Duplikat "${ing.name}" pada opname ${block.opnameDate} cabang ${block.branchNo}`,
        );
      }

      seen.add(ing.id);

      // Tentukan apakah stok awal masuk ke saldo opening atau mutasi periode ini.
      const init = initMap.get(ing.id) ?? ZERO;
      const initBefore = initDate && initDate < effStart ? init : ZERO;

      const initIn =
        initDate && initDate >= effStart && initDate <= block.periodEnd
          ? init
          : ZERO;

      // Saldo awal periode mencakup saldo ledger, stok awal, dan carry selisih.
      const open = (opening.get(ing.id) ?? ZERO)
        .plus(initBefore)
        .plus(CARRY ? (cumAdj.get(ing.id) ?? ZERO) : ZERO);

      // Hitung jumlah stok masuk, terpakai, saldo sistem, dan selisih aktual.
      const grossQty = open.plus(ins.get(ing.id) ?? ZERO).plus(initIn);
      const usedQty = (outs.get(ing.id) ?? ZERO).abs();
      const systemQty = grossQty.minus(usedQty);
      const physicalQty = it.qty;
      const diff = physicalQty.minus(systemQty);

      // Berikan penanda jika terdapat kondisi yang perlu diperiksa.
      const warn: string[] = [];

      if (grossQty.isNegative()) {
        warn.push("GROSS<0");
      }

      if (grossQty.isZero() && !physicalQty.isZero()) {
        warn.push("NO_HISTORY");
      }

      rows.push({
        ingredientId: ing.id,
        name: ing.name,
        grossQty,
        usedQty,
        systemQty,
        physicalQty,
        diff,
        isAnomaly: false,
        explanation: null,
        warn: warn.join(","),
      });

      // Akumulasikan selisih untuk digunakan sebagai carry periode berikutnya.
      if (CARRY) {
        cumAdj.set(ing.id, (cumAdj.get(ing.id) ?? ZERO).plus(diff));
      }
    }

    result.push({
      block,
      branchId,
      effStart,
      rows,
      unmatched,
      notInReport: ingredients
        .filter((i) => i.isActive && !seen.has(i.id))
        .map((i) => i.name),
    });

    prevEnd = block.periodEnd;
  }

  return { computed: result, initMap, initDate, initUnmatched };
}

// ============================================================================
// OUTPUT DRY RUN
// ============================================================================

// Menampilkan hasil perhitungan stok untuk satu periode.
function printComputed(c: Computed, branchLabel: string) {
  const b = c.block;

  console.log("\n" + "=".repeat(104));

  console.log(
    `${branchLabel} | opname ${b.opnameDate} | periode ${b.periodStart} s/d ${b.periodEnd}` +
      (c.effStart !== b.periodStart
        ? ` (dihitung mulai ${c.effStart}, tumpang tindih)`
        : "") +
      ` | pegawai ${b.staff}`,
  );

  console.log("=".repeat(104));

  const w = Math.max(18, ...c.rows.map((r) => r.name.length));
  const h = (s: string, n = 12) => s.padStart(n);

  console.log(
    "BAHAN".padEnd(w),
    h("GROSS"),
    h("TERPAKAI"),
    h("SISTEM"),
    h("AKTUAL"),
    h("SELISIH"),
    " FLAG",
  );

  for (const r of c.rows) {
    console.log(
      r.name.padEnd(w),
      h(fmt(r.grossQty)),
      h(fmt(r.usedQty)),
      h(fmt(r.systemQty)),
      h(fmt(r.physicalQty)),
      h(fmt(r.diff)),
      " " + r.warn,
    );
  }

  console.log(`-> ${c.rows.length} item`);

  if (c.unmatched.length) {
    console.log(
      `!! TIDAK COCOK dengan master Ingredient: ${c.unmatched.join(", ")}`,
    );
  }

  if (c.notInReport.length) {
    console.log(
      `.. Ingredient aktif tidak ada di laporan: ${c.notInReport.join(", ")}`,
    );
  }
}

// Mengubah seluruh hasil perhitungan menjadi CSV untuk pemeriksaan lebih lanjut.
function toCsv(all: { label: string; c: Computed }[]): string {
  const lines = [
    "cabang,tanggal_opname,periode_mulai,periode_akhir,bahan,gross,terpakai,sistem,aktual,selisih,warn",
  ];

  for (const { label, c } of all) {
    for (const r of c.rows) {
      lines.push(
        [
          label,
          c.block.opnameDate,
          c.block.periodStart,
          c.block.periodEnd,
          `"${r.name}"`,
          fmt(r.grossQty),
          fmt(r.usedQty),
          fmt(r.systemQty),
          fmt(r.physicalQty),
          fmt(r.diff),
          r.warn,
        ].join(","),
      );
    }
  }

  return lines.join("\n");
}

// ============================================================================
// PROSES UTAMA
// ============================================================================

async function main() {
  console.log(
    APPLY ? ">>> MODE APPLY" : ">>> MODE DRY RUN (tidak ada yang ditulis)",
  );

  console.log(`File: ${FILE} | carry: ${CARRY} | adjust: ${ADJUST}`);

  // --------------------------------------------------------------------------
  // Baca dan validasi file laporan
  // --------------------------------------------------------------------------

  const text = readFileSync(FILE, "utf8");
  const blocks = parseReport(text);
  const initials = parseInitials(text);

  if (!blocks.length) {
    throw new Error("Tidak ada blok laporan ditemukan di file.");
  }

  const branchNos = [...new Set(blocks.map((b) => b.branchNo))].sort();
  const branchMap = await resolveBranches(branchNos);

  // Tentukan user yang akan dicatat sebagai pembuat data.
  const user = val("--user")
    ? await prisma.user.findUnique({ where: { username: val("--user")! } })
    : await prisma.user.findFirst({
        where: { role: "OWNER", isActive: true },
        orderBy: { id: "asc" },
      });

  if (!user) {
    throw new Error("User pembuat tidak ketemu. Pakai --user=username.");
  }

  const all: { label: string; c: Computed }[] = [];
  const blockers: string[] = [];

  const initByBranch = new Map<
    number,
    { date: string; map: Map<number, Prisma.Decimal> }
  >();

  // --------------------------------------------------------------------------
  // Proses setiap cabang
  // --------------------------------------------------------------------------

  for (const no of branchNos) {
    const branch = branchMap.get(no)!;
    const bBlocks = blocks.filter((b) => b.branchNo === no);
    const label = `CABANG ${no} [${branch.code}]`;

    // Pastikan seluruh transaksi sudah selesai di-import sebelum tanggal opname terakhir.
    const problems = await guardImports(
      branch.id,
      bBlocks
        .map((b) => b.opnameDate)
        .sort()
        .at(-1)!,
    );

    for (const p of problems) {
      console.log(`!! ${label}: ${p}`);
      blockers.push(`${label}: ${p}`);
    }

    // Periksa apakah cabang sudah memiliki data opname hasil seed sebelumnya.
    const existing = await prisma.stockOpname.count({
      where: { branchId: branch.id, analysisSource: SEED_SOURCE },
    });

    if (existing) {
      console.log(
        `!! ${label}: sudah ada ${existing} opname SEED (pakai --replace untuk timpa).`,
      );
    }

    if (existing && !REPLACE) {
      blockers.push(`${label}: opname SEED sudah ada.`);
    }

    // Hitung stok untuk seluruh periode, termasuk periode yang sudah ada di DB.
    // Perhitungan historis tetap diperlukan untuk menentukan carry selisih.
    const initial = initials.find((i) => i.branchNo === no);

    const { computed, initMap, initDate, initUnmatched } = await computeBranch(
      branch.id,
      bBlocks,
      initial,
    );

    if (!initial) {
      console.log(
        `!! ${label}: blok STOK AWAL tidak ada di file (gross periode pertama bisa salah).`,
      );
    } else {
      console.log(
        `${label}: stok awal ${initDate}, ${initMap.size} item cocok.`,
      );

      initByBranch.set(branch.id, { date: initial.date, map: initMap });
    }

    // Catat bahan stok awal yang tidak berhasil dicocokkan dengan master Ingredient.
    if (initUnmatched.length) {
      console.log(
        `!! ${label} STOK AWAL: TIDAK COCOK dengan master: ${initUnmatched.join(", ")}`,
      );

      blockers.push(
        `${label} STOK AWAL: item tidak cocok (${initUnmatched.join(", ")})`,
      );
    }

    for (const c of computed) {
      printComputed(c, label);

      if (c.unmatched.length) {
        blockers.push(
          `${label} ${c.block.opnameDate}: item tidak cocok (${c.unmatched.join(", ")})`,
        );
      }

      all.push({ label, c });
    }
  }

  // --------------------------------------------------------------------------
  // Simpan hasil dry run
  // --------------------------------------------------------------------------

  writeFileSync("src/output/stock-opname-dryrun.csv", toCsv(all));

  console.log("\nCSV lengkap: stock-opname-dryrun.csv");

  if (!APPLY) {
    console.log(
      blockers.length
        ? `\n${blockers.length} masalah harus beres sebelum --apply.`
        : "\nSiap --apply.",
    );

    return;
  }

  // --------------------------------------------------------------------------
  // Validasi sebelum apply
  // --------------------------------------------------------------------------

  // --force hanya melewati blocker yang berkaitan dengan nama bahan tidak cocok.
  // Masalah import dan blocker lainnya tetap menghentikan proses.
  const blocking = FORCE
    ? blockers.filter((b) => b.includes("item tidak cocok"))
    : blockers;

  if (blocking.length) {
    console.log("\nAPPLY DIBATALKAN:\n- " + blocking.join("\n- "));
    process.exitCode = 1;
    return;
  }

  // Urutkan periode secara kronologis.
  // Adjustment periode berikutnya bergantung pada saldo ledger periode sebelumnya.
  all.sort((a, b) => a.c.block.periodEnd.localeCompare(b.c.block.periodEnd));

  const now = new Date();

  // --------------------------------------------------------------------------
  // Tulis data ke database dalam satu transaksi
  // --------------------------------------------------------------------------

  await prisma.$transaction(
    async (tx) => {
      // Hapus data seed lama jika opsi --replace digunakan.
      if (REPLACE) {
        for (const no of branchNos) {
          const branchId = branchMap.get(no)!.id;

          // Hapus item terlebih dahulu, kemudian header opname.
          // Penghapusan tidak bergantung pada cascade database.
          const old = await tx.stockOpname.findMany({
            where: { branchId, analysisSource: SEED_SOURCE },
            select: { id: true },
          });

          const oldIds = old.map((o) => o.id);

          if (oldIds.length) {
            await tx.stockOpnameItem.deleteMany({
              where: { opnameId: { in: oldIds } },
            });

            await tx.stockOpname.deleteMany({
              where: { id: { in: oldIds } },
            });
          }

          // Hapus adjustment seed pada cabang tersebut.
          await tx.stockMovement.deleteMany({
            where: { branchId, sourceKey: { startsWith: ADJ_PREFIX } },
          });
        }
      }

      const touched = new Map<number, Set<number>>();

      // ----------------------------------------------------------------------
      // Tulis stok awal sebagai movement INITIAL
      // ----------------------------------------------------------------------

      // Movement INITIAL dicatat pada pukul 00:00 WITA di tanggal stok awal.
      for (const [branchId, init] of initByBranch) {
        await tx.stockMovement.deleteMany({
          where: { branchId, sourceKey: { startsWith: INIT_PREFIX } },
        });

        const set = touched.get(branchId) ?? new Set<number>();

        for (const [ingredientId, qty] of init.map) {
          set.add(ingredientId);

          if (qty.isZero()) continue;

          await tx.stockMovement.create({
            data: {
              branchId,
              ingredientId,
              type: "INITIAL",
              qty,
              sourceKey: `${INIT_PREFIX}${branchId}:${ingredientId}`,
              note: `Stok awal ${init.date}`,
              createdById: user.id,
              occurredAt: wita(init.date),
            },
          });
        }

        touched.set(branchId, set);
      }

      // ----------------------------------------------------------------------
      // Tulis opname dan adjustment untuk setiap periode
      // ----------------------------------------------------------------------

      for (const { c } of all) {
        const { block, branchId, rows } = c;

        // Buat header opname terlebih dahulu.
        const opname = await tx.stockOpname.create({
          data: {
            branchId,
            opnameDate: dateOnly(block.opnameDate),
            periodStart: dateOnly(block.periodStart),
            periodEnd: dateOnly(block.periodEnd),
            staffName: block.staff || null,
            note: "Seed dari laporan stok opname historis",
            analysisSource: SEED_SOURCE,
            createdById: user.id,
          },
          select: { id: true },
        });

        // Simpan detail bahan untuk opname tersebut.
        await tx.stockOpnameItem.createMany({
          data: rows.map((r) => ({
            opnameId: opname.id,
            ingredientId: r.ingredientId,
            grossQty: r.grossQty,
            usedQty: r.usedQty,
            systemQty: r.systemQty,
            physicalQty: r.physicalQty,
            diff: r.diff,
            isAnomaly: false,
            explanation: null,
            adjustedAt: ADJUST ? now : null,
          })),
        });

        if (ADJUST) {
          // Catat adjustment pada akhir hari terakhir periode opname.
          const occurredAt = new Date(
            wita(addDays(block.periodEnd, 1)).getTime() - 1,
          ); // 23:59:59.999 WITA

          const set = touched.get(branchId) ?? new Set<number>();

          for (const r of rows) {
            set.add(r.ingredientId);

            // Ambil saldo ledger sebenarnya sampai akhir periode.
            // Hasilnya sudah mencakup INITIAL dan ADJUSTMENT periode sebelumnya.
            const agg = await tx.stockMovement.aggregate({
              where: {
                branchId,
                ingredientId: r.ingredientId,
                occurredAt: { lte: occurredAt },
              },
              _sum: { qty: true },
            });

            const ledgerQty = agg._sum.qty ?? ZERO;

            // Selisih antara stok aktual dan saldo ledger menjadi qty adjustment.
            const adjQty = r.physicalQty.minus(ledgerQty);

            // Pastikan hasil adjustment sesuai dengan diff pada dry run.
            // Jika berbeda, transaksi database dibatalkan.
            if (!adjQty.equals(r.diff)) {
              throw new Error(
                `ADJ ≠ DIFF: ${r.name} ${block.opnameDate} diff=${fmt(r.diff)} adj=${fmt(adjQty)} ledger=${fmt(ledgerQty)}`,
              );
            }

            // Tidak perlu membuat movement jika tidak ada selisih.
            if (adjQty.isZero()) continue;

            await tx.stockMovement.create({
              data: {
                branchId,
                ingredientId: r.ingredientId,
                type: "ADJUSTMENT",
                qty: adjQty,
                sourceKey: `${ADJ_PREFIX}${branchId}:${block.opnameDate}:${r.ingredientId}`,
                note: `Penyesuaian ke stok aktual opname ${block.opnameDate}`,
                createdById: user.id,
                occurredAt,
              },
            });
          }

          touched.set(branchId, set);
        }
      }

      // ----------------------------------------------------------------------
      // Sinkronisasi Ingredient.currentStock dengan saldo ledger
      // ----------------------------------------------------------------------

      // currentStock merupakan cache saldo stok.
      // Hitung ulang berdasarkan seluruh movement untuk bahan yang tersentuh.
      for (const [branchId, ids] of touched) {
        const sums = await tx.stockMovement.groupBy({
          by: ["ingredientId"],
          where: { branchId, ingredientId: { in: [...ids] } },
          _sum: { qty: true },
        });

        const m = new Map(
          sums.map((s) => [s.ingredientId, s._sum.qty ?? ZERO]),
        );

        for (const id of ids) {
          await tx.ingredient.update({
            where: { id },
            data: { currentStock: m.get(id) ?? ZERO },
          });
        }
      }
    },
    { timeout: 600_000, maxWait: 30_000 },
  );

  // --------------------------------------------------------------------------
  // Konfirmasi proses selesai
  // --------------------------------------------------------------------------

  console.log(
    `\nSELESAI: stok awal + ${all.length} opname ditulis` +
      (ADJUST
        ? ", stok disesuaikan ke stok aktual (ADJUSTMENT), currentStock dihitung ulang."
        : "."),
  );
}

// ============================================================================
// EKSEKUSI
// ============================================================================

main()
  .catch((e) => {
    console.error(e);
    process.exitCode = 1;
  })
  .finally(() => prisma.$disconnect());
